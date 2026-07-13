import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Enum, Text
from sqlalchemy.orm import relationship

from app.database import Base


class DocumentStatus(str, enum.Enum):
    PENDING = "PENDING"    # uploaded, awaiting signatures
    SIGNED = "SIGNED"      # finalized: signatures embedded, immutable


class Document(Base):
    """
    An uploaded PDF and its lifecycle. share_token is a random, unguessable
    string that lets an external signer open /api/public/sign/{token}
    without needing an account — this is the "shareable signing link".
    """
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)

    original_filename = Column(String(255), nullable=False)
    storage_path = Column(String(500), nullable=False)       # original, uploaded PDF
    signed_path = Column(String(500), nullable=True)         # final PDF with signatures embedded
    signed_sha256 = Column(String(64), nullable=True)        # tamper-evidence hash of the final file

    page_count = Column(Integer, nullable=True)
    status = Column(Enum(DocumentStatus), default=DocumentStatus.PENDING, nullable=False, index=True)
    share_token = Column(String(64), unique=True, default=lambda: uuid.uuid4().hex, index=True)

    notes = Column(Text, nullable=True)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    finalized_at = Column(DateTime, nullable=True)

    owner = relationship("User", back_populates="documents")
    signature_fields = relationship("SignatureField", back_populates="document", cascade="all, delete-orphan")
    audit_logs = relationship("AuditLog", back_populates="document", cascade="all, delete-orphan")
