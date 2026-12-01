from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session, selectinload

from server.auth import require_session
from server.database import get_session
from server.models import AuthSession, Project
from server.project_access import save_project, visible_projects
from server.schemas import ProjectCreate, ProjectRead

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
