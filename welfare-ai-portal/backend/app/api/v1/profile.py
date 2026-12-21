"""POST /api/v1/profile - create/update the citizen profile (DRD s12, FR-01)."""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app import audit
from app.db import get_db
from app.deps import get_current_user
from app.models import CitizenProfile, User
from app.schemas import ProfileIn, ProfileOut

router = APIRouter(tags=["profile"])


@router.post("/profile", response_model=ProfileOut)
def upsert_profile(body: ProfileIn, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> ProfileOut:
    profile = db.get(CitizenProfile, user.user_id) or CitizenProfile(user_id=user.user_id)
    for name, value in body.model_dump().items():
        setattr(profile, name, value)
    db.add(profile)
    db.commit()
    audit.record(db, request, "profile.upsert", actor_id=user.user_id)  # field values are not logged
    return ProfileOut.model_validate(profile, from_attributes=True)


@router.get("/profile", response_model=ProfileOut)
def read_profile(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> ProfileOut:
    profile = db.get(CitizenProfile, user.user_id)
    return ProfileOut.model_validate(profile, from_attributes=True) if profile else ProfileOut()
