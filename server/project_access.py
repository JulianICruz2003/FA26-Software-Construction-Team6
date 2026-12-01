"""Project visibility and creator membership shared by workspace routes."""

from typing import Annotated

from fastapi import Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from server.auth import require_session
from server.database import get_session
from server.models import AuthSession, CourseClass, Project, ProjectMembership, User


OWNER_ROLE = "Owner"


def visible_projects(user_id):
    membership = (
        select(ProjectMembership.id)
        .where(ProjectMembership.project_id == Project.id, ProjectMembership.user_id == user_id)
        .exists()
    )
    teaches_class = (
        select(CourseClass.id)
        .join(User, User.id == CourseClass.professor_id)
        .where(
            CourseClass.id == Project.class_id,
            CourseClass.professor_id == user_id,
            User.account_role == "Professor",
        )
        .exists()
    )
    return select(Project).where(membership | teaches_class)


def require_project(
    project_id: int,
    db: Annotated[Session, Depends(get_session)],
    auth_session: Annotated[AuthSession, Depends(require_session)],
) -> Project:
    project = db.scalar(visible_projects(auth_session.user_id).where(Project.id == project_id))
    if project is None:
        raise HTTPException(404, "Project not found")
    return project


def require_project_write(
    project_id: int,
    db: Annotated[Session, Depends(get_session)],
    auth_session: Annotated[AuthSession, Depends(require_session)],
) -> Project:
    # Serialize project deletion, membership changes, and task mutations.
    project = db.scalar(
        visible_projects(auth_session.user_id).where(Project.id == project_id).with_for_update()
    )
    if project is None:
        raise HTTPException(404, "Project not found")
    # Recheck visibility after waiting for any concurrent membership change.
    if db.scalar(visible_projects(auth_session.user_id).where(Project.id == project_id)) is None:
        raise HTTPException(404, "Project not found")
    return project


def manages_project(db, project, user):
    if user.account_role == "Professor" and project.class_id is not None:
        course = db.get(CourseClass, project.class_id)
        if course is not None and course.professor_id == user.id:
            return True
    return db.scalar(
        select(ProjectMembership.id).where(
            ProjectMembership.project_id == project.id,
            ProjectMembership.user_id == user.id,
            ProjectMembership.project_role == OWNER_ROLE,
        )
    ) is not None


def require_project_manager(
    project: Annotated[Project, Depends(require_project_write)],
    db: Annotated[Session, Depends(get_session)],
    auth_session: Annotated[AuthSession, Depends(require_session)],
) -> Project:
    if not manages_project(db, project, db.get(User, auth_session.user_id)):
        raise HTTPException(403, "Only the project owner or teaching professor can manage this project.")
    return project


def save_project(db, project, creator_id):
    db.add(project)
    db.flush()
    db.add(ProjectMembership(project_id=project.id, user_id=creator_id, project_role=OWNER_ROLE))
    db.commit()
    db.refresh(project)
    return project
