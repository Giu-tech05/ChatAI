from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..domain.schemas import (
    LoginResponse,
    UserLogin,
    UserPasswordChange,
    UserProfileUpdate,
    UserRead,
    UserRegister,
)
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


@router.patch("/me", response_model=UserRead)
def update_current_user(
    data: UserProfileUpdate,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    user.display_name = data.display_name
    add_audit_event(
        db,
        actor=user,
        action="user.profile_updated",
        resource_type="user",
        resource_id=user.id,
        details={"fields": ["display_name"]},
    )
    db.commit()
    db.refresh(user)
    return user


@router.put(
    "/me/password",
    status_code=status.HTTP_204_NO_CONTENT,
)
def change_current_user_password(
    data: UserPasswordChange,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    if not verify_password(data.current_password, user.password_hash):
        add_audit_event(
            db,
            actor=user,
            action="auth.password_change_failed",
            resource_type="user",
            resource_id=user.id,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La password attuale non è corretta.",
        )
    if verify_password(data.new_password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La nuova password deve essere diversa da quella attuale.",
        )

    user.password_hash = hash_password(data.new_password)
    add_audit_event(
        db,
        actor=user,
        action="auth.password_changed",
        resource_type="user",
        resource_id=user.id,
    )
    db.commit()
