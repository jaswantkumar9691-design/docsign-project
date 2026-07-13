from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.document import Document, DocumentStatus
from app.models.signature import SignatureField
from app.schemas.document import PublicDocumentOut
from app.schemas.signature import PublicSignatureFieldCreate, SignatureFieldOut
from app.services.audit import log_action

router = APIRouter(prefix="/api/public", tags=["Public signing links"])


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


def _get_doc_by_token(token: str, db: Session) -> Document:
    document = db.query(Document).filter(Document.share_token == token).first()
    if not document:
        raise HTTPException(status_code=404, detail="This signing link is invalid or has expired.")
    return document


@router.get("/sign/{token}", response_model=PublicDocumentOut)
def get_public_document(token: str, request: Request, db: Session = Depends(get_db)):
    document = _get_doc_by_token(token, db)
    log_action(db, document.id, actor="external:link", action="VIEWED", ip_address=_client_ip(request))
    return document


@router.get("/sign/{token}/file")
def get_public_document_file(token: str, db: Session = Depends(get_db)):
    document = _get_doc_by_token(token, db)
    return FileResponse(document.storage_path, media_type="application/pdf", filename=document.original_filename)


@router.post("/sign/{token}", response_model=SignatureFieldOut, status_code=201)
def add_public_signature(
    token: str,
    request: Request,
    payload: PublicSignatureFieldCreate,
    db: Session = Depends(get_db),
):
    document = _get_doc_by_token(token, db)
    if document.status == DocumentStatus.SIGNED:
        raise HTTPException(status_code=400, detail="This document has already been finalized and can no longer be signed.")

    field = SignatureField(
        document_id=document.id,
        page_number=payload.page_number,
        x=payload.x, y=payload.y, width=payload.width, height=payload.height,
        field_type=payload.field_type,
        value=payload.value,
        signer_name=payload.signer_name,
        signer_email=payload.signer_email,
    )
    db.add(field)
    db.commit()
    db.refresh(field)

    log_action(
        db, document.id,
        actor=f"external:{payload.signer_email}",
        action="SIGNATURE_ADDED",
        detail=f"page={field.page_number} type={field.field_type.value} signer={payload.signer_name}",
        ip_address=_client_ip(request),
    )

    return field
