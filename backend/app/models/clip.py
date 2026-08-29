import uuid

from sqlalchemy import Column, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.database import Base
from app.models.base import TimestampMixin


class Clip(Base, TimestampMixin):
    __tablename__ = "clips"

    id = Column(Integer, primary_key=True, index=True)
    public_id = Column(
        String(36), unique=True, index=True, nullable=False, default=lambda: str(uuid.uuid4())
    )
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    file_path = Column(String(500), nullable=False)
    start_seconds = Column(Float, nullable=False)
    end_seconds = Column(Float, nullable=False)
    suggested_title = Column(String(200), nullable=False)
    hook_text = Column(Text, nullable=False)
    order_index = Column(Integer, default=0)

    project = relationship("Project", back_populates="clips")
