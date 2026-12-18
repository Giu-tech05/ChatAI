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
from ..services.document_categories import DEFAULT_CATEGORY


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
    if category.name == DEFAULT_CATEGORY:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="La categoria predefinita non puo' essere modificata.",
        )
    previous_name = category.name
    if data.name is not None:
        category.name = data.name
    if data.description is not None:
        category.description = data.description.strip() or None
    if data.name is not None and data.name != previous_name:
        for document in category.documents:
            if document.category == previous_name:
                document.category = category.name
                document.updated_by_user_id = actor.id
    category.updated_at = utc_now()
    add_audit_event(
        db,
        actor=actor,
        action="document_category.updated",
        resource_type="document_category",
        resource_id=category.id,
        details={"previous_name": previous_name, "name": category.name},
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
    if category.name == DEFAULT_CATEGORY:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="La categoria predefinita non puo' essere eliminata.",
        )

    documents = list(category.documents)
    remaining_by_document = {
        document.id: [
            assigned_category
            for assigned_category in document.categories
            if assigned_category.id != category.id
        ]
        for document in documents
    }
    needs_default_category = any(
        not remaining
        for remaining in remaining_by_document.values()
    )
    default_category = None
    if needs_default_category:
        default_category = db.scalar(
            select(DocumentCategory).where(
                DocumentCategory.name == DEFAULT_CATEGORY
            )
        )
        if default_category is None:
            default_category = DocumentCategory(name=DEFAULT_CATEGORY)
            db.add(default_category)
            db.flush()

    for document in documents:
        remaining = remaining_by_document[document.id]
        if not remaining:
            if default_category is None:
                raise RuntimeError(
                    "La categoria predefinita non e' stata inizializzata."
                )
            remaining = [default_category]
        document.categories = sorted(
            remaining,
            key=lambda assigned_category: assigned_category.name.casefold(),
        )
        document.category = document.categories[0].name
        document.updated_by_user_id = actor.id

    add_audit_event(
        db,
        actor=actor,
        action="document_category.deleted",
        resource_type="document_category",
        resource_id=category.id,
        details={"affected_documents": len(documents)},
    )
    db.delete(category)
    db.commit()
