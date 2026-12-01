from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from server.auth import require_session
from server.database import get_session
from server.models import AuthSession, Project, ProjectFile
from server.project_access import require_project_manager, save_project, visible_projects
from server.schemas import ProjectCreate, ProjectRead, ProjectUpdate

router = APIRouter(prefix="/projects", tags=["Projects"])


@router.get("", response_model=list[ProjectRead])
def list_projects(
    db: Session = Depends(get_session),
    auth_session: AuthSession = Depends(require_session),
):
    statement = (
        visible_projects(auth_session.user_id)
        .options(selectinload(Project.course))
        .order_by(Project.id.desc())
    )
    return db.scalars(statement).all()


@router.post("", response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
def create_project(
    data: ProjectCreate,
    db: Session = Depends(get_session),
    auth_session: AuthSession = Depends(require_session),
):
    return save_project(db, Project(**data.model_dump()), auth_session.user_id)

@router.patch("/{project_id}", response_model=ProjectRead)
def update_project(
    data: ProjectUpdate,
    project: Project = Depends(require_project_manager),
    db: Session = Depends(get_session),
):
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(project, field, value)
    db.commit()
    return project


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project: Project = Depends(require_project_manager),
    db: Session = Depends(get_session),
):
    if db.scalar(select(ProjectFile.id).where(ProjectFile.project_id == project.id).limit(1)) is not None:
        raise HTTPException(409, "Remove all shared files before deleting this project.")
    db.delete(project)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        if getattr(error.orig, "sqlstate", None) == "23503":
            raise HTTPException(409, "Project still has dependent records.") from error
        raise
