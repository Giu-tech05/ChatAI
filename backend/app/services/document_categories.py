from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..infrastructure.models import DocumentCategory


DEFAULT_CATEGORY = "Senza categoria"


def resolve_document_categories(
    db: Session, category_ids: list[UUID] | None
) -> list[DocumentCategory]:
    if category_ids:
        unique_ids = list(dict.fromkeys(category_ids))
        categories = list(
            db.scalars(
                select(DocumentCategory).where(
                    DocumentCategory.id.in_(unique_ids)
                )
            ).all()
        )
        if len(categories) != len(unique_ids):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Una o più categorie indicate non esistono.",
            )
        return categories

    category = db.scalar(
        select(DocumentCategory).where(
            DocumentCategory.name == DEFAULT_CATEGORY
        )
    )
    if category is None:
        category = DocumentCategory(name=DEFAULT_CATEGORY)
        db.add(category)
        db.flush()
    return [category]
