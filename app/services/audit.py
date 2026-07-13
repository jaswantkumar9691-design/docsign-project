from sqlalchemy.orm import Session

from app.models.audit import AuditLog


def log_action(
    db: Session,
    document_id: int,
    actor: str,
    action: str,
    detail: str | None = None,
    ip_address: str | None = None,
    commit: bool = True,
) -> AuditLog:
    entry = AuditLog(
        document_id=document_id,
        actor=actor,
        action=action,
        detail=detail,
        ip_address=ip_address,
    )
    db.add(entry)
    if commit:
        db.commit()
        db.refresh(entry)
    return entry
