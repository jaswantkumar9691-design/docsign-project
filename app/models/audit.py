from datetime import datetime, timezone

from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship

from app.database import Base


class AuditLog(Base):
    """
    Immutable trail of everything that happens to a document — this is
    what makes the workflow "audit-ready" for compliance. Rows are only
    ever inserted, never updated or deleted.
    """
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(Integer, ForeignKey("documents.id"), nullable=False, index=True)

    # e.g. "user:42" for an authenticated owner, "external:jane@x.com" for
    # a link recipient who isn't a registered user, or "system".
    actor = Column(String(255), nullable=False)

    action = Column(String(50), nullable=False)   # UPLOADED, VIEWED, SIGNATURE_ADDED, FINALIZED, DELETED
    detail = Column(Text, nullable=True)
    ip_address = Column(String(64), nullable=True)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)

    document = relationship("Document", back_populates="audit_logs")
