import enum
import uuid

from sqlalchemy import Boolean, Column, Enum, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.database import Base
from app.models.base import TimestampMixin


class ProjectStatus(str, enum.Enum):
    pending = "pending"
    downloading = "downloading"
    transcribing = "transcribing"
    analyzing = "analyzing"
    cutting = "cutting"
    completed = "completed"
    failed = "failed"


class Project(Base, TimestampMixin):
    __tablename__ = "projects"

    id = Column(Integer, primary_key=True, index=True)
    public_id = Column(
        String(36), unique=True, index=True, nullable=False, default=lambda: str(uuid.uuid4())
    )
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    youtube_url = Column(String(500), nullable=False)
    video_title = Column(String(300), nullable=True)
    source_duration_seconds = Column(Integer, nullable=True)
    status = Column(Enum(ProjectStatus), default=ProjectStatus.pending, nullable=False, index=True)
    progress_percent = Column(Integer, default=0)
    status_message = Column(String(200), nullable=True)
    error_message = Column(Text, nullable=True)
    rights_confirmed = Column(Boolean, default=False, nullable=False)

    user = relationship("User", back_populates="projects")
    clips = relationship(
        "Clip",
        back_populates="project",
        cascade="all, delete-orphan",
        order_by="Clip.order_index",
    )
