from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy import select

from server.database import get_session
from server.models import CourseClass, User
from server.schemas import ClassCreate, ClassRead, RosterStudentRead
from server.auth import require_session, authentication_required
from server.models import CourseClass, User, AuthSession, ClassRoster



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

    if current_user.account_role != "Professor":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only professors can access taught classes."
        )

    statement = (
        select(CourseClass)
        .where(CourseClass.professor_id == current_user.id)
        .order_by(CourseClass.id.desc())
    )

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