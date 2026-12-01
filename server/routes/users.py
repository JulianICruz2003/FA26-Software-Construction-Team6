from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from server.auth import CredentialRoute, require_session
from server.database import get_session
from server.models import AuthSession, User
from server.schemas import UserCreate, UserRead


router = APIRouter(
    prefix="/users",
    tags=["Users"],
    route_class=CredentialRoute,
    dependencies=[Depends(require_session)],
)


@router.get("", response_model=list[UserRead])
def list_users(
    db: Session = Depends(get_session)
):
    statement = select(User).order_by(User.name, User.id)
    return db.scalars(statement).all()


@router.post(
    "",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED
)
def create_user(
    data: UserCreate,
    db: Session = Depends(get_session),
    auth_session: AuthSession = Depends(require_session),
):
    creator = db.get(User, auth_session.user_id)
    if creator.account_role != "Professor":
        raise HTTPException(403, "Only professors can create development user records.")
    user = User(
        name=data.name,
        email=data.email,
        account_role=data.account_role
    )

    db.add(user)

    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="A user with this email already exists"
        ) from error

    db.refresh(user)
    return user
