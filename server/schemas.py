from datetime import date, datetime
from typing import Literal

from pydantic import UUID4, BaseModel, ConfigDict, EmailStr, Field, SecretStr, field_validator, model_validator

from shared.registration import normalize_university_email, validate_new_password


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=500)
    deadline: date | None = None
    team_name: str | None = Field(default=None, max_length=120)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value):
        value = value.strip()
        if not value:
            raise ValueError("Project name cannot be empty")
        return value


class ProjectUpdate(ProjectCreate):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str = Field(default="", max_length=500)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value):
        if value is None:
            raise ValueError("Project name cannot be empty")
        return ProjectCreate.validate_name(value)

    @model_validator(mode="after")
    def require_changes(self):
        if not self.model_fields_set:
            raise ValueError("Provide at least one project field")
        return self


class ProjectCourseRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    course_name: str
    crn: str
    semester: str


class ProjectRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str
    deadline: date | None
    team_name: str | None
    class_id: int | None
    course: ProjectCourseRead | None


class ProjectFileRead(BaseModel):
    id: int
    project_id: int
    uploaded_by_id: int
    uploaded_by_name: str
    original_filename: str
    size_bytes: int
    content_type: str
    uploaded_at: datetime
    can_delete: bool


TaskStatus = Literal["To Do", "In Progress", "Completed"]


class TaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    status: TaskStatus = "To Do"
    due_date: date | None = None
    assignee_id: int | None = Field(default=None, gt=0)

    @field_validator("title")
    @classmethod
    def validate_title(cls, value):
        value = value.strip()
        if not value:
            raise ValueError("Task title cannot be empty")
        return value


class TaskRead(BaseModel):
    id: int
    project_id: int
    title: str
    status: TaskStatus
    is_complete: bool
    due_date: date | None
    assignee_id: int | None
    assignee_name: str | None
    assigned_at: datetime | None
    completed_at: datetime | None


class TaskUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    status: TaskStatus | None = None
    is_complete: bool | None = None
    due_date: date | None = None
    assignee_id: int | None = Field(default=None, gt=0)

    @field_validator("is_complete")
    @classmethod
    def validate_completion(cls, value):
        if value is None:
            raise ValueError("Completion status cannot be empty")
        return value

    @field_validator("status")
    @classmethod
    def validate_status(cls, value):
        if value is None:
            raise ValueError("Task status cannot be empty")
        return value

    @field_validator("title")
    @classmethod
    def validate_title(cls, value):
        if value is None:
            raise ValueError("Task title cannot be empty")
        value = value.strip()
        if not value:
            raise ValueError("Task title cannot be empty")
        return value

    @model_validator(mode="after")
    def require_update_field(self):
        if not self.model_fields_set:
            raise ValueError("At least one task field must be provided")
        if (
            self.status is not None
            and self.is_complete is not None
            and self.is_complete != (self.status == "Completed")
        ):
            raise ValueError("Task status and completion flag disagree")
        return self


class TeamMemberCreate(BaseModel):
    user_id: int = Field(gt=0)
    project_role: Literal[
        "Member", "Team Lead", "Reviewer"
    ] = "Member"


class TeamMemberRead(BaseModel):
    id: int
    user_id: int
    name: str
    email: str
    account_role: str
    project_role: str

class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    account_role: str


class NewAccount(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    name: str = Field(min_length=1, max_length=120)
    email: str = Field(max_length=255)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        if not (name := value.strip()):
            raise ValueError("Name cannot be empty")
        return name

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return normalize_university_email(value)


class UserCreate(NewAccount):
    account_role: Literal["Student"] = "Student"


class AuthEmail(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr = Field(max_length=255)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.lower()


class StudentRegistration(NewAccount):
    password: SecretStr = Field(min_length=8, max_length=128)

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: SecretStr) -> SecretStr:
        validate_new_password(value.get_secret_value())
        return value

class ClassCreate(BaseModel):
    course_name: str = Field(min_length=1, max_length=150)
    crn: str = Field(pattern=r"^[0-9]{5}$")
    semester: str = Field(
        pattern=r"^(Spring|Summer|Fall) (20[0-9]{2}|2100)$"
    )


class ClassUpdate(ClassCreate):
    @field_validator("course_name")
    @classmethod
    def validate_course_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Course name cannot be blank")
        return value


class ClassRead(ClassCreate):
    id: int
    professor_id: int

    model_config = ConfigDict(from_attributes=True)

class ClassWithEnrollmentCode(ClassRead):
    enrollment_code: UUID4


class RosterStudentRead(BaseModel):
    id: int
    name: str
    email: str

    model_config = ConfigDict(from_attributes=True)

class ClassJoin(BaseModel):
    enrollment_code: UUID4


class Login(AuthEmail):
    password: SecretStr = Field(min_length=1, max_length=128)


class SessionRead(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_at: datetime
