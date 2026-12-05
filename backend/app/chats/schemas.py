from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.llm.providers import Provider

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
SystemPrompt = Annotated[str, StringConstraints(max_length=8000)]


class ChatCreate(BaseModel):
    system_prompt: SystemPrompt | None = None


class ChatPatch(BaseModel):
    title: Title | None = None
    system_prompt: SystemPrompt | None = None


class ChatSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str | None
    updated_at: datetime


class ChatOut(ChatSummary):
    system_prompt: str | None
    last_provider: str | None
    last_model: str | None


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role: Literal["user", "assistant"]
    content: str
    provider: str | None
    model: str | None
    citations: list
    status: Literal["complete", "partial", "error"]
    created_at: datetime


class ChatDetail(ChatOut):
    messages: list[MessageOut]
    documents: list = []


class MessageCreate(BaseModel):
    content: str = Field(min_length=1, max_length=100000)
    provider: Provider
    model: str = Field(min_length=1, max_length=200)
