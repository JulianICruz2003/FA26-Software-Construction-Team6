from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from server.database import get_session
from server.models import Project, ProjectMembership, Task, User
from server.project_access import require_project, require_project_write

from server.schemas import TaskCreate, TaskRead, TaskUpdate


router = APIRouter(
    prefix="/projects/{project_id}/tasks",
    tags=["Tasks"],
    dependencies=[Depends(require_project)]
)


def task_response(task: Task, db: Session) -> dict:
    assignee = db.get(User, task.assignee_id) if task.assignee_id is not None else None
    return {
        "id": task.id,
        "project_id": task.project_id,
        "title": task.title,
        "status": task.status,
        "is_complete": task.is_complete,
        "due_date": task.due_date,
        "assignee_id": task.assignee_id,
        "assignee_name": assignee.name if assignee is not None else None,
        "assigned_at": task.assigned_at,
        "completed_at": task.completed_at,
    }


def set_task_status(task: Task, new_status: str, now: datetime) -> None:
    """Move a task to a new status and keep completion fields in step."""
    if new_status == "Completed":
        if task.status != "Completed" or task.completed_at is None:
            task.completed_at = now
    else:
        task.completed_at = None
    task.status = new_status
    task.is_complete = new_status == "Completed"


def set_task_assignee(task: Task, assignee_id: int | None, now: datetime) -> None:
    """Record when a task is given to a student, or clear it when unassigned."""
    if assignee_id != task.assignee_id:
        task.assigned_at = now if assignee_id is not None else None
    task.assignee_id = assignee_id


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
    statement = (
        select(Task)
        .where(Task.project_id == project_id)
        .order_by(Task.id)
    )

    return [task_response(task, db) for task in db.scalars(statement).all()]


@router.post(
    "",
    response_model=TaskRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_project_write)],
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
    now = datetime.now(timezone.utc)
    task = Task(
        project_id=project_id,
        title=data.title,
        due_date=data.due_date,
        assignee_id=None,
        status="To Do",
        is_complete=False
    )
    set_task_assignee(task, data.assignee_id, now)
    set_task_status(task, data.status, now)

    db.add(task)
    db.commit()
    db.refresh(task)

    return task_response(task, db)


@router.patch("/{task_id}", response_model=TaskRead, dependencies=[Depends(require_project_write)])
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
    now = datetime.now(timezone.utc)

    if "assignee_id" in changes:
        assignee_id = changes.pop("assignee_id")
        validate_assignee(project_id, assignee_id, db)
        set_task_assignee(task, assignee_id, now)

    new_status = changes.pop("status", None)
    is_complete = changes.pop("is_complete", None)
    if new_status is None and is_complete is not None:
        # Older clients only send the completion flag.
        if is_complete:
            new_status = "Completed"
        elif task.status == "Completed":
            new_status = "To Do"
    if new_status is not None:
        set_task_status(task, new_status, now)

    for field, value in changes.items():
        setattr(task, field, value)

    db.commit()
    db.refresh(task)

    return task_response(task, db)
