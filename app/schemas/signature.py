from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field

from app.models.signature import FieldType


class SignatureFieldCreate(BaseModel):
    document_id: int
    page_number: int = Field(ge=0)
    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)
    width: float = Field(gt=0, le=1)
    height: float = Field(gt=0, le=1)
    field_type: FieldType
    value: str
    signer_name: str | None = None


class PublicSignatureFieldCreate(BaseModel):
    """Used on the public (token-based, no-login) signing endpoint."""
    page_number: int = Field(ge=0)
    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)
    width: float = Field(gt=0, le=1)
    height: float = Field(gt=0, le=1)
    field_type: FieldType
    value: str
    signer_name: str
    signer_email: str


class SignatureFieldOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    document_id: int
    page_number: int
    x: float
    y: float
    width: float
    height: float
    field_type: FieldType
    value: str
    signer_name: str | None
    signer_email: str | None
    created_at: datetime
