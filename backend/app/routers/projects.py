import os

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.project import ClipResponse, ProjectCreate, ProjectResponse
from app.services import project_service
from app.worker.tasks import process_project

router = APIRouter(prefix="/api", tags=["projects"])


@router.post("/projects", response_model=ProjectResponse, status_code=201)
async def submit_project(payload: ProjectCreate, db: Session = Depends(get_db)):
    project = project_service.create_project(db, payload.youtube_url, payload.rights_confirmed)
    process_project.delay(project.id)
    return project


@router.get("/projects/{public_id}", response_model=ProjectResponse)
async def get_project(public_id: str, db: Session = Depends(get_db)):
    return project_service.get_project(db, public_id)


@router.delete("/projects/{public_id}", status_code=204)
async def remove_project(public_id: str, db: Session = Depends(get_db)):
    project_service.delete_project(db, public_id)


@router.get("/projects/{public_id}/clips", response_model=list[ClipResponse])
async def get_clips(public_id: str, db: Session = Depends(get_db)):
    return project_service.list_clips(db, public_id)


@router.get("/clips/{public_id}/download")
async def download_clip(public_id: str, db: Session = Depends(get_db)):
    clip = project_service.get_clip_for_download(db, public_id)
    return FileResponse(
        clip.file_path, media_type="video/mp4", filename=os.path.basename(clip.file_path)
    )
