from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Request
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.config import settings
from app.models.user import User
from app.models.document import Document, DocumentStatus
from app.schemas.document import DocumentOut, DocumentDetailOut
from app.auth.dependencies import get_current_user, get_owned_document
from app.services import storage, pdf_service
from app.services.audit import log_action

router = APIRouter(prefix="/api/docs", tags=["Documents"])


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.post("/upload", response_model=DocumentDetailOut, status_code=201)
def upload_document(
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        storage.validate_pdf_upload(file)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    # Create the row first so we have an id to build the storage path from.
    document = Document(owner_id=current_user.id, original_filename=file.filename, storage_path="")
    db.add(document)
    db.commit()
    db.refresh(document)

    try:
        path = storage.save_upload(file, document.id)
        document.page_count = pdf_service.get_page_count(path)
    except ValueError as e:
        db.delete(document)
        db.commit()
        raise HTTPException(status_code=400, detail=str(e))
    except Exception:
        db.delete(document)
        db.commit()
        raise HTTPException(status_code=400, detail="Could not read this file as a PDF.")

    document.storage_path = path
    db.commit()
    db.refresh(document)

    log_action(db, document.id, actor=f"user:{current_user.email}", action="UPLOADED",
               detail=file.filename, ip_address=_client_ip(request))

    return _to_detail(document)


def _to_detail(document: Document) -> DocumentDetailOut:
    return DocumentDetailOut(
        **DocumentOut.model_validate(document).model_dump(),
        signature_count=len(document.signature_fields),
        share_link=f"{settings.PUBLIC_BASE_URL}/api/public/sign/{document.share_token}",
    )


@router.get("", response_model=list[DocumentDetailOut])
def list_documents(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    docs = db.query(Document).filter(Document.owner_id == current_user.id).order_by(Document.id.desc()).all()
    return [_to_detail(d) for d in docs]


@router.get("/{doc_id}", response_model=DocumentDetailOut)
def get_document(request: Request, document: Document = Depends(get_owned_document), db: Session = Depends(get_db)):
    log_action(db, document.id, actor=f"user:{document.owner.email}", action="VIEWED", ip_address=_client_ip(request))
    return _to_detail(document)


@router.get("/{doc_id}/download")
def download_original(document: Document = Depends(get_owned_document)):
    return FileResponse(document.storage_path, media_type="application/pdf", filename=document.original_filename)


@router.get("/{doc_id}/download-signed")
def download_signed(document: Document = Depends(get_owned_document)):
    if document.status != DocumentStatus.SIGNED or not document.signed_path:
        raise HTTPException(status_code=400, detail="This document has not been finalized yet.")
    return FileResponse(document.signed_path, media_type="application/pdf",
                         filename=f"signed-{document.original_filename}")


@router.post("/{doc_id}/finalize", response_model=DocumentDetailOut)
def finalize_document(
    request: Request,
    document: Document = Depends(get_owned_document),
    db: Session = Depends(get_db),
):
    if document.status == DocumentStatus.SIGNED:
        raise HTTPException(status_code=400, detail="Document is already finalized.")
    if not document.signature_fields:
        raise HTTPException(status_code=400, detail="Add at least one signature before finalizing.")

    output_path = storage.signed_output_path(document.id)
    try:
        pdf_service.embed_signatures(document.storage_path, output_path, document.signature_fields)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate the signed PDF: {e}")

    document.signed_path = output_path
    document.signed_sha256 = pdf_service.compute_sha256(output_path)
    document.status = DocumentStatus.SIGNED
    document.finalized_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(document)

    log_action(db, document.id, actor=f"user:{document.owner.email}", action="FINALIZED",
               detail=f"sha256={document.signed_sha256}", ip_address=_client_ip(request))

    return _to_detail(document)


@router.delete("/{doc_id}", status_code=204)
def delete_document(document: Document = Depends(get_owned_document), db: Session = Depends(get_db)):
    storage.delete_document_files(document.id)
    db.delete(document)
    db.commit()
    return None
