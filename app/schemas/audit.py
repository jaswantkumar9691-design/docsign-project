from datetime import datetime
from pydantic import BaseModel, ConfigDict


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    document_id: int
    actor: str
    action: str
    detail: str | None
    ip_address: str | None
    created_at: datetime
