
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from server.database import get_session
from server.models import Project, ProjectMembership, Task, User
from server.schemas import TaskCreate, TaskRead, TaskUpdate


router = APIRouter(
    prefix="/projects/{project_id}/tasks",
    tags=["Tasks"]
)


def task_response(task: Task, db: Session) -> dict:
    assignee = db.get(User, task.assignee_id) if task.assignee_id is not None else None
    return {
        "id": task.id,
        "project_id": task.project_id,
        "title": task.title,
        "is_complete": task.is_complete,
        "due_date": task.due_date,
        "assignee_id": task.assignee_id,
        "assignee_name": assignee.name if assignee is not None else None,
    }


def validate_assignee(project_id: int, assignee_id: int | None, db: Session) -> None:
    if assignee_id is None:
        return

    statement = (
        select(User.id)
        .join(ProjectMembership, ProjectMembership.user_id == User.id)
        .where(
            ProjectMembership.project_id == project_id,
            User.id == assignee_id,
            User.account_role == "Student",
        )
    )
    if db.scalar(statement) is None:
        raise HTTPException(
            status_code=422,
            detail="Assignee must be a student who belongs to the project.",
        )


@router.get("", response_model=list[TaskRead])
def get_tasks(
    project_id: int,
    db: Session = Depends(get_session)
):
    project = db.get(Project, project_id)

    if project is None:
        raise HTTPException(404, "Project not found")

    statement = (
        select(Task)
        .where(Task.project_id == project_id)
        .order_by(Task.id)
    )

    return [task_response(task, db) for task in db.scalars(statement).all()]


@router.post(
    "",
    response_model=TaskRead,
    status_code=status.HTTP_201_CREATED
)
def create_task(
    project_id: int,
    data: TaskCreate,
    db: Session = Depends(get_session)
):
    project = db.get(Project, project_id)

    if project is None:
        raise HTTPException(404, "Project not found")

    validate_assignee(project_id, data.assignee_id, db)
    task = Task(
        project_id=project_id,
        title=data.title,
        due_date=data.due_date,
        assignee_id=data.assignee_id,
        is_complete=False
    )

    db.add(task)
    db.commit()
    db.refresh(task)

    return task_response(task, db)


@router.patch("/{task_id}", response_model=TaskRead)
def update_task(
    project_id: int,
    task_id: int,
    data: TaskUpdate,
    db: Session = Depends(get_session)
):
    task = db.get(Task, task_id)

    if task is None or task.project_id != project_id:
        raise HTTPException(404, "Task not found")

    changes = data.model_dump(exclude_unset=True)
    if "assignee_id" in changes:
        validate_assignee(project_id, changes["assignee_id"], db)

    for field, value in changes.items():
        setattr(task, field, value)

    db.commit()
    db.refresh(task)

    return task_response(task, db)
