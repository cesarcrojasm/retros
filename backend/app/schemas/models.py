from datetime import date, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field, field_validator


class LoginRequest(BaseModel):
    password: str = Field(min_length=1)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class MachineCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)

    @field_validator("name")
    @classmethod
    def trim_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Machine name cannot be blank")
        return value


class MachineResponse(BaseModel):
    id: int
    name: str
    created_at: datetime


class UploadUrlRequest(BaseModel):
    machine_id: int = Field(gt=0)
    content_type: str


class UploadUrlResponse(BaseModel):
    image_path: str
    upload_url: str
    token: str


class ExtractRequest(BaseModel):
    machine_id: int = Field(gt=0)
    image_path: str = Field(min_length=1, max_length=512)


class ExtractResponse(BaseModel):
    image_path: str
    detected_hours: Decimal | None
    confidence_note: str


class ReadingSaveRequest(BaseModel):
    machine_id: int = Field(gt=0)
    reading_date: date
    real_hours: int = Field(ge=0, le=999999999)
    image_path: str = Field(min_length=1, max_length=512)
    detected_hours: Decimal | None = Field(default=None, ge=0, le=Decimal("999999999.9"), max_digits=10, decimal_places=1)


class ReadingUpdateRequest(BaseModel):
    machine_id: int | None = Field(default=None, gt=0)
    reading_date: date | None = None
    real_hours: int | None = Field(default=None, ge=0, le=999999999)


class ReadingResponse(BaseModel):
    id: int
    machine_id: int
    machine_name: str
    reading_date: date
    real_hours: int
    billed_hours: int
    detected_hours: Decimal | None
    extraction_source: str
    created_at: datetime
    updated_at: datetime
    warning: str | None = None


class ReadingSaveResponse(ReadingResponse):
    pass


class ReadingPage(BaseModel):
    items: list[ReadingResponse]
    total: int
    page: int
    page_size: int


class ImageUrlResponse(BaseModel):
    url: str
    expires_at: datetime


def json_ready(row: dict[str, Any]) -> dict[str, Any]:
    return dict(row)
