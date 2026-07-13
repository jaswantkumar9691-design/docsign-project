from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.audit import AuditLog
from app.models.document import Document
from app.schemas.audit import AuditLogOut
from app.auth.dependencies import get_owned_document

router = APIRouter(prefix="/api/audit", tags=["Audit trail"])


@router.get("/{doc_id}", response_model=list[AuditLogOut])
def get_audit_trail(document: Document = Depends(get_owned_document), db: Session = Depends(get_db)):
    return (
        db.query(AuditLog)
        .filter(AuditLog.document_id == document.id)
        .order_by(AuditLog.created_at.asc())
        .all()
    )
