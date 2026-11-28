import re
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

USERNAME_RE = re.compile(r"[a-z0-9_.-]{3,32}")


def _normalize(value: Any) -> Any:
    return value.strip().lower() if isinstance(value, str) else value


class SignupIn(BaseModel):
    username: str
    password: str = Field(min_length=8)

    @field_validator("username", mode="before")
    @classmethod
    def _lower(cls, value: Any) -> Any:
        return _normalize(value)

    @field_validator("username")
    @classmethod
    def _check_username(cls, value: str) -> str:
        if not USERNAME_RE.fullmatch(value):
            raise ValueError("username must be 3-32 chars of a-z, 0-9, _ . -")
        return value


class LoginIn(BaseModel):
    username: str
    password: str

    @field_validator("username", mode="before")
    @classmethod
    def _lower(cls, value: Any) -> Any:
        return _normalize(value)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
