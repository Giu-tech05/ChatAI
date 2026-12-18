from sqlalchemy import select
from sqlalchemy.orm import Session

from ..infrastructure.models import AppSetting
from ..infrastructure.settings import settings


def read_setting(db: Session, key: str, default: str) -> str:
    value = db.scalar(select(AppSetting.value).where(AppSetting.key == key))
    return value if value is not None else default


def write_setting(
    db: Session,
    *,
    key: str,
    value: str,
    updated_by_user_id,
) -> None:
    setting = db.get(AppSetting, key)
    if setting is None:
        setting = AppSetting(key=key, value=value)
        db.add(setting)
    else:
        setting.value = value
    setting.updated_by_user_id = updated_by_user_id


def effective_ai_settings(
    db: Session,
) -> tuple[str, str, float, float, int]:
    base_url = read_setting(db, "ai_base_url", settings.ai_base_url)
    model = read_setting(db, "ai_model", settings.ai_model)
    timeout = float(
        read_setting(db, "ai_timeout_seconds", str(settings.ai_timeout_seconds))
    )
    temperature = float(
        read_setting(db, "ai_temperature", str(settings.ai_temperature))
    )
    context_characters = int(
        read_setting(
            db,
            "ai_context_characters",
            str(settings.ai_context_characters),
        )
    )
    return base_url, model, timeout, temperature, context_characters
