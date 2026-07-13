from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.document import Document, DocumentStatus
from app.models.signature import SignatureField
from app.schemas.signature import SignatureFieldCreate, SignatureFieldOut
from app.auth.dependencies import get_current_user, get_owned_document
from app.services.audit import log_action

router = APIRouter(prefix="/api/signatures", tags=["Signatures"])


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.post("", response_model=SignatureFieldOut, status_code=201)
def add_signature(
    request: Request,
    payload: SignatureFieldCreate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    document = (
        db.query(Document)
        .filter(Document.id == payload.document_id, Document.owner_id == current_user.id)
        .first()
    )
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    if document.status == DocumentStatus.SIGNED:
        raise HTTPException(status_code=400, detail="Document is already finalized and cannot be changed.")

    field = SignatureField(
        document_id=document.id,
        page_number=payload.page_number,
        x=payload.x, y=payload.y, width=payload.width, height=payload.height,
        field_type=payload.field_type,
        value=payload.value,
        signer_name=payload.signer_name or current_user.full_name or current_user.email,
        signer_email=current_user.email,
    )
    db.add(field)
    db.commit()
    db.refresh(field)

    log_action(db, document.id, actor=f"user:{current_user.email}", action="SIGNATURE_ADDED",
               detail=f"page={field.page_number} type={field.field_type.value}", ip_address=_client_ip(request))

    return field


@router.get("/{doc_id}", response_model=list[SignatureFieldOut])
def list_signatures(document: Document = Depends(get_owned_document)):
    return document.signature_fields


@router.delete("/field/{field_id}", status_code=204)
def delete_signature(
    field_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    field = (
        db.query(SignatureField)
        .join(Document)
        .filter(SignatureField.id == field_id, Document.owner_id == current_user.id)
        .first()
    )
    if not field:
        raise HTTPException(status_code=404, detail="Signature field not found")
    if field.document.status == DocumentStatus.SIGNED:
        raise HTTPException(status_code=400, detail="Document is already finalized and cannot be changed.")

    db.delete(field)
    db.commit()
    return None
