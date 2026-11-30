from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy import select

from server.database import get_session
from server.models import CourseClass, User
from server.schemas import ClassCreate, ClassRead, ClassJoin, RosterStudentRead, ProjectCreate, ProjectRead
from server.auth import require_session, authentication_required
from server.models import CourseClass, User, AuthSession, ClassRoster, Project



router = APIRouter(prefix="/classes", tags=["Classes"])


# Create a new class
@router.post( "", response_model=ClassRead, status_code=status.HTTP_201_CREATED )
def create_class( data: ClassCreate, db: Session = Depends(get_session), auth_session: AuthSession = Depends(require_session) ):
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

        if error_code == "23505":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A class with this CRN already exists for this semester."
            ) from exc

        raise

    db.refresh(course)

    return course

# Retrieve classes taught by the current professor
@router.get("", response_model=list[ClassRead])
def list_classes( db: Session = Depends(get_session), auth_session: AuthSession = Depends(require_session) ):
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

    return db.scalars(statement).all()

# Retrieve the student roster for a specific class
@router.get( "/{class_id}/roster", response_model=list[RosterStudentRead] )
def get_class_roster( class_id: int, db: Session = Depends(get_session), auth_session: AuthSession = Depends(require_session) ):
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
        .order_by(User.name)
    )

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

    # Find class by CRN and semester
    statement = select(CourseClass).where(
        CourseClass.crn == data.crn,
        CourseClass.semester == data.semester
    )

    course = db.scalars(statement).one_or_none()

    if course is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Class not found."
        )

    # Create enrollment record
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

    db.refresh(course)

    return course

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

    # Create the associated project
    project = Project(
        **data.model_dump(),
        class_id=class_id
    )

    db.add(project)
    db.commit()
    db.refresh(project)

    return project