from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy import delete, select

from server.database import get_session
from server.schemas import (
    ClassCreate, ClassJoin, ClassRead, ClassUpdate, ClassWithEnrollmentCode,
    ProjectCreate, ProjectRead, RosterStudentRead,
)
from server.auth import require_session, authentication_required
from server.models import CourseClass, User, AuthSession, ClassRoster, Project
from server.project_access import save_project



router = APIRouter(prefix="/classes", tags=["Classes"])


# Create a new class
@router.post("", response_model=ClassWithEnrollmentCode, status_code=status.HTTP_201_CREATED)
def create_class(
    data: ClassCreate,
    response: Response,
    db: Session = Depends(get_session),
    auth_session: AuthSession = Depends(require_session),
):
    # Retrieve the authenticated user
    current_user = db.get(User, auth_session.user_id)

    if current_user is None:
        raise authentication_required()

    if current_user.account_role != "Professor":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only professors can create classes."
        )

    # Create the class
    course = CourseClass(
        **data.model_dump(),
        professor_id=current_user.id
    )

    db.add(course)

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()

        error_code = getattr(
            exc.orig, "sqlstate",
            getattr(exc.orig, "pgcode", None)
        )

        if error_code == "23505" and exc.orig.diag.constraint_name == "classes_crn_semester_key":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A class with this CRN already exists for this semester."
            ) from exc

        raise

    db.refresh(course)

    response.headers["Cache-Control"] = "no-store"
    return course

# Retrieve classes taught by or enrolled in by the current user
@router.get("", response_model=list[ClassWithEnrollmentCode | ClassRead])
def list_classes(
    response: Response,
    db: Session = Depends(get_session),
    auth_session: AuthSession = Depends(require_session),
):
    current_user = db.get(User, auth_session.user_id)

    if current_user is None:
        raise authentication_required()

    if current_user.account_role == "Professor":

        statement = select(CourseClass).where(
            CourseClass.professor_id == current_user.id
        )

    elif current_user.account_role == "Student":

        statement = (
            select(CourseClass)
            .join(
                ClassRoster,
                CourseClass.id == ClassRoster.class_id
            )
            .where(ClassRoster.student_id == current_user.id)
        )

    else:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Unsupported account role."
        )

    statement = statement.order_by(CourseClass.id.desc())

    courses = db.scalars(statement).all()
    response_schema = ClassWithEnrollmentCode if current_user.account_role == "Professor" else ClassRead
    response.headers["Cache-Control"] = "no-store"
    return [response_schema.model_validate(course) for course in courses]

# Retrieve the student roster for a specific class
@router.get("/{class_id}/roster", response_model=list[RosterStudentRead])
def get_class_roster(
    class_id: int,
    response: Response,
    db: Session = Depends(get_session),
    auth_session: AuthSession = Depends(require_session),
):
    current_user = db.get(User, auth_session.user_id)

    if current_user is None:
        raise authentication_required()

    if current_user.account_role != "Professor":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only professors can access class rosters."
        )

    course = db.get(CourseClass, class_id)

    # Verify class ownership
    if course is None or course.professor_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Class not found."
        )

    # Retrieve enrolled students
    statement = (
        select(User)
        .join(ClassRoster, ClassRoster.student_id == User.id)
        .where(ClassRoster.class_id == class_id)
        .where(User.account_role == "Student")
        .order_by(User.name, User.id)
    )

    response.headers["Cache-Control"] = "no-store"
    return db.scalars(statement).all()

# Enroll a student in a class
@router.post( "/join", response_model=ClassRead, status_code=status.HTTP_201_CREATED )
def join_class( data: ClassJoin, db: Session = Depends(get_session), auth_session: AuthSession = Depends(require_session) ):
    # Retrieve authenticated user
    current_user = db.get(User, auth_session.user_id)

    if current_user is None:
        raise authentication_required()

    # Verify student authorization
    if current_user.account_role != "Student":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only students can join classes."
        )

    # Prevent class deletion between code lookup and the enrollment insert.
    statement = (
        select(CourseClass)
        .where(CourseClass.enrollment_code == data.enrollment_code)
        .with_for_update(read=True, key_share=True)
    )

    course = db.scalars(statement).one_or_none()

    if course is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No class found with this enrollment code."
        )

    joined_course = ClassRead.model_validate(course)
    enrollment = ClassRoster(
        class_id=course.id,
        student_id=current_user.id
    )

    db.add(enrollment)

    try:
        db.commit()

    except IntegrityError as exc:
        db.rollback()

        error_code = getattr(
            exc.orig, "sqlstate",
            getattr(exc.orig, "pgcode", None)
        )

        if error_code == "23505":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="You are already enrolled in this class."
            ) from exc

        raise

    return joined_course

@router.delete("/{class_id}/enrollment", status_code=status.HTTP_204_NO_CONTENT)
def leave_class(
    class_id: int,
    db: Session = Depends(get_session),
    auth_session: AuthSession = Depends(require_session),
):
    current_user = db.get(User, auth_session.user_id)
    if current_user is None:
        raise authentication_required()
    if current_user.account_role != "Student":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only students can leave classes.")

    enrollment = db.scalar(
        delete(ClassRoster)
        .where(ClassRoster.class_id == class_id, ClassRoster.student_id == current_user.id)
        .returning(ClassRoster.class_id)
    )
    if enrollment is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "You are not enrolled in this class.")

    db.commit()


@router.post(
    "/{class_id}/projects",
    response_model=ProjectRead,
    status_code=status.HTTP_201_CREATED
)
def create_class_project(
    class_id: int,
    data: ProjectCreate,
    db: Session = Depends(get_session),
    auth_session: AuthSession = Depends(require_session)
):
    current_user = db.get(User, auth_session.user_id)

    if current_user is None:
        raise authentication_required()

    course = db.get(CourseClass, class_id)

    if course is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Class not found."
        )

    # Verify professor ownership
    if current_user.account_role == "Professor":
        authorized = course.professor_id == current_user.id

    # Verify student enrollment
    elif current_user.account_role == "Student":
        enrollment = db.get(
            ClassRoster,
            (class_id, current_user.id)
        )

        authorized = enrollment is not None

    else:
        authorized = False

    if not authorized:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You cannot create projects for this class."
        )

    project = Project(**data.model_dump(), class_id=class_id)
    return save_project(db, project, current_user.id)


@router.put("/{class_id}", response_model=ClassRead)
def update_class(
    class_id: int,
    data: ClassUpdate,
    db: Session = Depends(get_session),
    auth_session: AuthSession = Depends(require_session)
):
    current_user = db.get(User, auth_session.user_id)

    if current_user is None:
        raise authentication_required()

    if current_user.account_role != "Professor":
        raise HTTPException(
            status_code=403,
            detail="Only professors can edit classes."
        )

    course = db.get(CourseClass, class_id, with_for_update=True)

    if course is None or course.professor_id != current_user.id:
        raise HTTPException(
            status_code=404,
            detail="Class not found."
        )

    course.course_name = data.course_name
    course.crn = data.crn
    course.semester = data.semester

    try:
        db.commit()

    except IntegrityError as exc:
        db.rollback()

        if getattr(exc.orig, "sqlstate", getattr(exc.orig, "pgcode", None)) == "23505":
            raise HTTPException(
                status_code=409,
                detail="A class with this CRN already exists for this semester."
            ) from exc
        raise

    db.refresh(course)

    return course


@router.delete(
    "/{class_id}",
    status_code=status.HTTP_204_NO_CONTENT
)
def delete_class(
    class_id: int,
    db: Session = Depends(get_session),
    auth_session: AuthSession = Depends(require_session)
):
    current_user = db.get(User, auth_session.user_id)

    if current_user is None:
        raise authentication_required()

    if current_user.account_role != "Professor":
        raise HTTPException(
            status_code=403,
            detail="Only professors can delete classes."
        )

    course = db.get(CourseClass, class_id, with_for_update=True)

    if course is None or course.professor_id != current_user.id:
        raise HTTPException(
            status_code=404,
            detail="Class not found."
        )

    # The class row lock serializes deletion with inserts that reference it.
    project_id = db.scalar(
        select(Project.id).where(Project.class_id == class_id).limit(1)
    )
    if project_id is not None:
        raise HTTPException(
            status_code=409,
            detail="Cannot delete a class containing projects."
        )

    try:
        db.execute(delete(ClassRoster).where(ClassRoster.class_id == class_id))

        db.delete(course)
        db.commit()

    except IntegrityError as exc:
        db.rollback()

        if getattr(exc.orig, "sqlstate", getattr(exc.orig, "pgcode", None)) == "23503":
            raise HTTPException(
                status_code=409,
                detail="Cannot delete a class with dependent records."
            ) from exc
        raise
