from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..domain.schemas import (
    MessageFeedbackCreate,
    MessageFeedbackRead,
    MessageReportCreate,
    MessageReportRead,
    MessageReportUpdate,
    MessageRead,
)
from ..infrastructure.database import get_db
from ..infrastructure.models import (
    Conversation,
    Message,
    MessageFeedback,
    MessageReport,
    User,
)
from ..security import get_current_user, require_roles
from ..services.audit import add_audit_event


report_router = APIRouter(tags=["user-feedback"])
moderation_router = APIRouter(prefix="/moderation", tags=["moderation"])
moderator = require_roles("moderator", "administrator")


@report_router.post(
    "/messages/{message_id}/reports",
    response_model=MessageReportRead,
    status_code=status.HTTP_201_CREATED,
)
def report_message(
    message_id: UUID,
    data: MessageReportCreate,
    actor: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> MessageReport:
    message = db.get(Message, message_id)
    if message is None:
        raise HTTPException(status_code=404, detail="Messaggio non trovato.")
    conversation = db.get(Conversation, message.conversation_id)
    if (
        conversation is None
        or conversation.owner_user_id != actor.id
        and actor.role != "administrator"
    ):
        raise HTTPException(status_code=404, detail="Messaggio non trovato.")

    report = MessageReport(
        message_id=message.id,
        conversation_id=conversation.id,
        reporter_user_id=actor.id,
        category=data.category.strip(),
        details=data.details.strip() if data.details else None,
    )
    db.add(report)
    try:
        db.flush()
        add_audit_event(
            db,
            actor=actor,
            action="message.reported",
            resource_type="message_report",
            resource_id=report.id,
            details={"message_id": str(message.id), "category": report.category},
        )
        db.commit()
        db.refresh(report)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Hai gia' segnalato questo messaggio.",
        ) from exc
    return report


@report_router.put(
    "/messages/{message_id}/feedback",
    response_model=MessageFeedbackRead,
)
def submit_feedback(
    message_id: UUID,
    data: MessageFeedbackCreate,
    actor: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> MessageFeedback:
    message = db.get(Message, message_id)
    if message is None or message.role != "assistant":
        raise HTTPException(status_code=404, detail="Risposta AI non trovata.")
    conversation = db.get(Conversation, message.conversation_id)
    if (
        conversation is None
        or conversation.owner_user_id != actor.id
        and actor.role != "administrator"
    ):
        raise HTTPException(status_code=404, detail="Risposta AI non trovata.")
    feedback = db.scalar(
        select(MessageFeedback).where(
            MessageFeedback.message_id == message.id,
            MessageFeedback.user_id == actor.id,
        )
    )
    if feedback is None:
        feedback = MessageFeedback(
            message_id=message.id,
            user_id=actor.id,
            rating=data.rating,
            comment=data.comment,
        )
        db.add(feedback)
    else:
        feedback.rating = data.rating
        feedback.comment = data.comment
    db.flush()
    add_audit_event(
        db,
        actor=actor,
        action="message.feedback_submitted",
        resource_type="message_feedback",
        resource_id=feedback.id,
        details={"message_id": str(message.id), "rating": data.rating},
    )
    db.commit()
    db.refresh(feedback)
    return feedback


@moderation_router.get("/reports", response_model=list[MessageReportRead])
def list_reports(
    actor: Annotated[User, Depends(moderator)],
    db: Annotated[Session, Depends(get_db)],
    status_filter: str | None = Query(
        default="open", alias="status", pattern="^(open|reviewing|resolved|dismissed)$"
    ),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
) -> list[MessageReport]:
    statement = select(MessageReport).order_by(MessageReport.created_at.desc())
    if status_filter is not None:
        statement = statement.where(MessageReport.status == status_filter)
    reports = list(db.scalars(statement.offset(offset).limit(limit)).all())
    add_audit_event(
        db,
        actor=actor,
        action="moderation.reports_listed",
        resource_type="message_report",
        details={"status": status_filter},
    )
    db.commit()
    return reports


@moderation_router.patch(
    "/reports/{report_id}",
    response_model=MessageReportRead,
)
def review_report(
    report_id: UUID,
    data: MessageReportUpdate,
    actor: Annotated[User, Depends(moderator)],
    db: Annotated[Session, Depends(get_db)],
) -> MessageReport:
    report = db.get(MessageReport, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Segnalazione non trovata.")
    report.status = data.status
    report.resolution = data.resolution.strip() if data.resolution else None
    report.reviewer_user_id = actor.id
    add_audit_event(
        db,
        actor=actor,
        action="moderation.report_reviewed",
        resource_type="message_report",
        resource_id=report.id,
        details={"status": report.status},
    )
    db.commit()
    db.refresh(report)
    return report


@moderation_router.get(
    "/reports/{report_id}/history",
    response_model=list[MessageRead],
)
def read_reported_history(
    report_id: UUID,
    actor: Annotated[User, Depends(moderator)],
    db: Annotated[Session, Depends(get_db)],
) -> list[Message]:
    report = db.get(MessageReport, report_id)
    if report is None or report.conversation_id is None:
        raise HTTPException(status_code=404, detail="Segnalazione non trovata.")
    messages = list(
        db.scalars(
            select(Message)
            .where(Message.conversation_id == report.conversation_id)
            .order_by(Message.created_at, Message.id)
        ).all()
    )
    add_audit_event(
        db,
        actor=actor,
        action="moderation.reported_history_read",
        resource_type="conversation",
        resource_id=report.conversation_id,
        details={"report_id": str(report.id)},
    )
    db.commit()
    return messages


@moderation_router.get("/feedback", response_model=list[MessageFeedbackRead])
def list_feedback(
    _: Annotated[User, Depends(moderator)],
    db: Annotated[Session, Depends(get_db)],
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
) -> list[MessageFeedback]:
    return list(
        db.scalars(
            select(MessageFeedback)
            .order_by(MessageFeedback.created_at.desc())
            .offset(offset)
            .limit(limit)
        ).all()
    )
