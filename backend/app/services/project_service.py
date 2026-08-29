import os

from sqlalchemy.orm import Session

from app.exceptions import NotFoundError
from app.models.clip import Clip
from app.models.project import Project, ProjectStatus


def create_project(
    db: Session, youtube_url: str, rights_confirmed: bool, user_id: int | None = None
) -> Project:
    project = Project(
        user_id=user_id,
        youtube_url=youtube_url,
        rights_confirmed=rights_confirmed,
        status=ProjectStatus.pending,
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


def get_project(db: Session, public_id: str) -> Project:
    project = db.query(Project).filter(Project.public_id == public_id).first()
    if not project:
        raise NotFoundError("Project")
    return project


def delete_project(db: Session, public_id: str) -> None:
    project = get_project(db, public_id)
    for clip in project.clips:
        if os.path.exists(clip.file_path):
            os.remove(clip.file_path)
    db.delete(project)
    db.commit()


def list_clips(db: Session, public_id: str) -> list[Clip]:
    project = get_project(db, public_id)
    return project.clips


def get_clip_for_download(db: Session, clip_public_id: str) -> Clip:
    clip = db.query(Clip).filter(Clip.public_id == clip_public_id).first()
    if not clip:
        raise NotFoundError("Clip")
    return clip
