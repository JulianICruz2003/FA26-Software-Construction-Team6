"""Initial database model. Project APIs are not implemented yet."""
from datetime import date, datetime
from uuid import UUID

from sqlalchemy import BigInteger, Date, DateTime, String, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, text

TASK_STATUSES = ("To Do", "In Progress", "Completed")

class Base(DeclarativeBase):
    pass


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(primary_key=True)
    class_id: Mapped[int | None] = mapped_column( ForeignKey("classes.id", name="fk_projects_class_id"), nullable=True, index=True)
    course: Mapped["CourseClass | None"] = relationship()
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    deadline: Mapped[date | None] = mapped_column(Date)
    team_name: Mapped[str | None] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class ProjectFile(Base):
    __tablename__ = "project_files"
    __table_args__ = (
        CheckConstraint("size_bytes >= 0", name="ck_project_files_size_nonnegative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="RESTRICT"), index=True
    )
    uploaded_by_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    original_filename: Mapped[str] = mapped_column(String(255))
    storage_key: Mapped[str] = mapped_column(String(32), unique=True)
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    content_type: Mapped[str] = mapped_column(String(255))
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Task(Base):
    __tablename__ = "tasks"
    __table_args__ = (
        CheckConstraint(
            "status IN ('To Do', 'In Progress', 'Completed')",
            name="ck_tasks_status",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    title: Mapped[str] = mapped_column(
        String(200),
        nullable=False
    )

    due_date: Mapped[date | None] = mapped_column(Date)

    assignee_id: Mapped[int | None] = mapped_column(
        ForeignKey(
            "users.id",
            name="fk_tasks_assignee_id_users",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True
    )

    is_complete: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false")
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="To Do",
        server_default=text("'To Do'")
    )

    assigned_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)

    name: Mapped[str] = mapped_column(
        String(120),
        nullable=False
    )

    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        nullable=False
    )

    account_role: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    password_hash: Mapped[str | None] = mapped_column(String(255))


class AuthSession(Base):
    __tablename__ = "auth_sessions"

    token_digest: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class ProjectMembership(Base):
    __tablename__ = "project_memberships"

    __table_args__ = (
        UniqueConstraint(
            "project_id",
            "user_id",
            name="uq_project_memberships_project_user"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False
    )

    project_role: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="Member"
    )

class CourseClass(Base):
    __tablename__ = "classes"

    id: Mapped[int] = mapped_column(primary_key=True)

    professor_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False
    )

    crn: Mapped[str] = mapped_column(
        String(10),
        nullable=False
    )

    course_name: Mapped[str] = mapped_column(
        String(150),
        nullable=False
    )

    semester: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    enrollment_code: Mapped[UUID] = mapped_column(
        server_default=text("gen_random_uuid()"),
        nullable=False,
    )

    __table_args__ = (
        UniqueConstraint("crn", "semester"),
        UniqueConstraint("enrollment_code", name="uq_classes_enrollment_code"),
    )

class ClassRoster(Base):
    __tablename__ = "class_roster"

    class_id: Mapped[int] = mapped_column(
        ForeignKey("classes.id"),
        primary_key=True
    )

    student_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        primary_key=True
    )