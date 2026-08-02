from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..dependencies import get_current_user, get_db, invalidate_caches
from ..models.schemas import SettingsUpdate
from ..services.settings_service import apply_update, get_or_create_settings, settings_payload

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("")
def get_settings(
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    us = get_or_create_settings(db, user.id)
    return settings_payload(us)


@router.put("")
def update_settings(
    update: SettingsUpdate,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    us = get_or_create_settings(db, user.id)
    apply_update(db, us, update)
    invalidate_caches(user.id)
    return settings_payload(us)
