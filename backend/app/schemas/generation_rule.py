from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enums import ContentLength, ContentType
from app.schemas.common import optional_text, required_text

Frequency = Literal["daily", "weekly"]


def _check_schedule(frequency: str | None, weekday: int | None) -> None:
    if frequency == "weekly" and weekday is None:
        raise ValueError("Informe o dia da semana (0 = segunda ... 6 = domingo) para regras semanais.")


class GenerationRuleCreate(BaseModel):
    name: required_text(150, min_length=2)
    content_type: ContentType
    product_or_service: required_text(200)
    target_audience: optional_text(300)
    objective: optional_text(300)
    tone: optional_text(100)
    length: ContentLength = ContentLength.medium
    additional_info: optional_text(1000)
    use_company_context: bool = True
    frequency: Frequency
    weekday: int | None = Field(default=None, ge=0, le=6)
    run_hour: int = Field(default=8, ge=0, le=23)

    @model_validator(mode="after")
    def _validate(self) -> "GenerationRuleCreate":
        _check_schedule(self.frequency, self.weekday)
        if self.frequency == "daily":
            self.weekday = None
        return self


class GenerationRuleUpdate(BaseModel):
    name: required_text(150, min_length=2) | None = None
    active: bool | None = None
    frequency: Frequency | None = None
    weekday: int | None = Field(default=None, ge=0, le=6)
    run_hour: int | None = Field(default=None, ge=0, le=23)


class GenerationRuleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    content_type: ContentType
    input_data: dict[str, Any]
    frequency: Frequency
    weekday: int | None
    run_hour: int
    active: bool
    next_run_at: datetime
    last_run_at: datetime | None
    last_status: str | None
    created_at: datetime
    updated_at: datetime


class SchedulerRunResult(BaseModel):
    due: int
    created: int
    skipped_limit: int
    failed: int
