import enum
from datetime import datetime, timezone

from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Enum, Float, Text
from sqlalchemy.orm import relationship

from app.database import Base


class FieldType(str, enum.Enum):
    TEXT = "TEXT"     # typed signature (rendered as text on the page)
    IMAGE = "IMAGE"    # drawn/uploaded signature image (base64 PNG)


class SignatureField(Base):
    """
    A single signature placed on a document page. Coordinates (x, y, width,
    height) are NORMALIZED FRACTIONS of the page size (0.0-1.0), not pixels
    — this keeps placement correct regardless of what zoom level the PDF
    was rendered at in the browser. The PDF service converts these to
    absolute points using the real page dimensions when embedding.
    """
    __tablename__ = "signature_fields"

    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(Integer, ForeignKey("documents.id"), nullable=False, index=True)

    page_number = Column(Integer, nullable=False)  # 0-indexed
    x = Column(Float, nullable=False)
    y = Column(Float, nullable=False)
    width = Column(Float, nullable=False)
    height = Column(Float, nullable=False)

    field_type = Column(Enum(FieldType), nullable=False)
    value = Column(Text, nullable=False)  # typed text, or base64-encoded PNG data

    signer_name = Column(String(255), nullable=True)
    signer_email = Column(String(255), nullable=True)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    document = relationship("Document", back_populates="signature_fields")
