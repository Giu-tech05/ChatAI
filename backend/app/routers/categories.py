from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..domain.schemas import (
    DocumentCategoryCreate,
    DocumentCategoryRead,
    DocumentCategoryUpdate,
)
from ..infrastructure.database import get_db
from ..infrastructure.models import DocumentCategory, User, utc_now
from ..security import require_roles
from ..services.audit import add_audit_event


router = APIRouter(tags=["documents"])
document_manager = require_roles("content_manager", "administrator")
authenticated_user = require_roles(
    "user", "content_manager", "moderator", "administrator"
)


@router.get("/categories", response_model=list[DocumentCategoryRead])
def list_categories(
    _: Annotated[User, Depends(authenticated_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[DocumentCategory]:
    return list(
        db.scalars(
            select(DocumentCategory).order_by(DocumentCategory.name)
        ).all()
    )


@router.post(
    "/categories",
    response_model=DocumentCategoryRead,
    status_code=status.HTTP_201_CREATED,
)
def create_category(
    data: DocumentCategoryCreate,
    actor: Annotated[User, Depends(document_manager)],
    db: Annotated[Session, Depends(get_db)],
) -> DocumentCategory:
    category = DocumentCategory(
        name=data.name,
        description=data.description.strip() if data.description else None,
    )
    db.add(category)
    try:
        db.flush()
        add_audit_event(
            db,
            actor=actor,
            action="document_category.created",
            resource_type="document_category",
            resource_id=category.id,
        )
        db.commit()
        db.refresh(category)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Esiste già una categoria con questo nome.",
        ) from exc
    return category


@router.patch(
    "/categories/{category_id}",
    response_model=DocumentCategoryRead,
)
def update_category(
    category_id: UUID,
    data: DocumentCategoryUpdate,
    actor: Annotated[User, Depends(document_manager)],
    db: Annotated[Session, Depends(get_db)],
) -> DocumentCategory:
    category = db.get(DocumentCategory, category_id)
    if category is None:
        raise HTTPException(status_code=404, detail="Categoria non trovata.")
    if data.name is not None:
        category.name = data.name
    if data.description is not None:
        category.description = data.description.strip() or None
    category.updated_at = utc_now()
    add_audit_event(
        db,
        actor=actor,
        action="document_category.updated",
        resource_type="document_category",
        resource_id=category.id,
    )
    try:
        db.commit()
        db.refresh(category)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Esiste già una categoria con questo nome.",
        ) from exc
    return category


@router.delete(
    "/categories/{category_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_category(
    category_id: UUID,
    actor: Annotated[User, Depends(document_manager)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    category = db.get(DocumentCategory, category_id)
    if category is None:
        raise HTTPException(status_code=404, detail="Categoria non trovata.")
    category.documents.clear()
    add_audit_event(
        db,
        actor=actor,
        action="document_category.deleted",
        resource_type="document_category",
        resource_id=category.id,
    )
    db.delete(category)
    db.commit()
