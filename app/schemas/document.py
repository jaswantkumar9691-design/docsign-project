from datetime import datetime
from pydantic import BaseModel, ConfigDict

from app.models.document import DocumentStatus


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    owner_id: int
    original_filename: str
    page_count: int | None
    status: DocumentStatus
    share_token: str
    notes: str | None
    created_at: datetime
    finalized_at: datetime | None


class DocumentDetailOut(DocumentOut):
    signature_count: int
    share_link: str


class PublicDocumentOut(BaseModel):
    """What an unauthenticated link recipient is allowed to see."""
    id: int
    original_filename: str
    page_count: int | None
    status: DocumentStatus
