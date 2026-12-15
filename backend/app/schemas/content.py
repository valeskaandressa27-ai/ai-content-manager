from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, field_validator

from app.models.enums import DIRECT_CONTENT_STATUSES, ContentStatus, ContentType
from app.schemas.common import required_text, validate_input_data


def _direct_status_only(value: ContentStatus | None) -> ContentStatus | None:
    if value is not None and value not in DIRECT_CONTENT_STATUSES:
        raise ValueError("Use os endpoints de aprovação para este status.")
    return value


class ContentCreate(BaseModel):
    type: ContentType
    title: required_text(200)
    generated_content: required_text(20_000)
    input_data: dict[str, Any] | None = None
    status: ContentStatus = ContentStatus.saved
    generation_id: int | None = None

    _check_input = field_validator("input_data")(validate_input_data)
    _check_status = field_validator("status")(_direct_status_only)


class ContentUpdate(BaseModel):
    title: required_text(200) | None = None
    generated_content: required_text(20_000) | None = None
    status: ContentStatus | None = None

    _check_status = field_validator("status")(_direct_status_only)


class ContentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    type: ContentType
    title: str
    input_data: dict[str, Any] | None
    generated_content: str
    status: ContentStatus
    created_at: datetime
    updated_at: datetime
