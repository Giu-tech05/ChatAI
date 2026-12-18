from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..domain.schemas import LoginResponse, UserLogin, UserRead, UserRegister
from ..infrastructure.database import get_db
from ..infrastructure.models import User
from ..security import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from ..services.audit import add_audit_event


router = APIRouter(prefix="/auth", tags=["authentication"])


@router.post(
    "/register",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
)
def register(
    data: UserRegister,
    db: Annotated[Session, Depends(get_db)],
) -> User:
    user = User(
        email=data.email,
        display_name=data.display_name,
        password_hash=hash_password(data.password),
        role="user",
    )
    db.add(user)
    add_audit_event(
        db,
        actor=None,
        action="user.register",
        resource_type="user",
        details={"email": user.email},
        system_actor="public-registration",
    )
    try:
        db.commit()
        db.refresh(user)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Esiste gia' un account con questa email.",
        ) from exc
    return user


@router.post("/login", response_model=LoginResponse)
def login(
    data: UserLogin,
    db: Annotated[Session, Depends(get_db)],
) -> LoginResponse:
    user = db.scalar(select(User).where(User.email == data.email))
    if user is None or not verify_password(data.password, user.password_hash):
        add_audit_event(
            db,
            actor=user,
            action="auth.login_failed",
            resource_type="user",
            resource_id=user.id if user is not None else None,
            details={"email": data.email},
            system_actor="unauthenticated",
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email o password non corretti.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account disattivato.",
        )

    add_audit_event(
        db,
        actor=user,
        action="auth.login",
        resource_type="user",
        resource_id=user.id,
    )
    db.commit()
    return LoginResponse(access_token=create_access_token(user), user=user)


@router.get("/me", response_model=UserRead)
def current_user(
    user: Annotated[User, Depends(get_current_user)],
) -> User:
    return user
