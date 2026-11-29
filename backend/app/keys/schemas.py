from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.llm.providers import Provider


class KeyIn(BaseModel):
    key: Annotated[str, StringConstraints(strip_whitespace=True, min_length=8, max_length=512)]


class KeyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    provider: Provider
    last4: str
    updated_at: datetime


class KeyTestOut(BaseModel):
    ok: bool
    error: str | None = None
