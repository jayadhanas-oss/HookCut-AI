import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

YOUTUBE_URL_RE = re.compile(
    r"^https?://(www\.)?(youtube\.com/watch\?v=|youtu\.be/|youtube\.com/shorts/)[\w-]{6,}"
)


class ProjectCreate(BaseModel):
    youtube_url: str
    rights_confirmed: bool

    @field_validator("youtube_url")
    @classmethod
    def must_be_youtube_url(cls, v: str) -> str:
        if not YOUTUBE_URL_RE.match(v.strip()):
            raise ValueError("Enter a valid YouTube video URL")
        return v.strip()

    @field_validator("rights_confirmed")
    @classmethod
    def must_confirm_rights(cls, v: bool) -> bool:
        if not v:
            raise ValueError("You must confirm you own or have permission to process this video")
        return v


class ClipResponse(BaseModel):
    id: str = Field(validation_alias="public_id")
    start_seconds: float
    end_seconds: float
    suggested_title: str
    hook_text: str
    order_index: int

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class ProjectResponse(BaseModel):
    id: str = Field(validation_alias="public_id")
    youtube_url: str
    video_title: str | None
    source_duration_seconds: int | None
    status: str
    progress_percent: int
    status_message: str | None
    error_message: str | None
    rights_confirmed: bool
    created_at: datetime
    updated_at: datetime | None

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)
