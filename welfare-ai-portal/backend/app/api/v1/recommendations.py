"""GET /api/v1/recommendations - the ranked shortlist for guests or an existing saved profile (DRD s12, FR-06/07).

No question is involved, so every scheme is equally relevant and the order comes from eligibility state, profile fit and
source authority. Schemes the citizen is not eligible for are left out unless asked for."""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app import audit
from app.db import get_db
from app.deps import get_optional_user
from app.eligibility.engine import evaluate_all, rank
from app.eligibility.store import load_from_db
from app.localize import localize_recommendations, te
from app.ratelimit import rate_limit
from app.models import CitizenProfile, User
from app.pipeline import MAX_RECOMMENDATIONS, build_recommendations
from app.schemas import Language, ProfileIn, SchemeRecommendation

router = APIRouter(tags=["recommendations"], dependencies=[Depends(rate_limit)])


@router.get("/recommendations", response_model=list[SchemeRecommendation])
def recommendations(request: Request, sector: str | None = None, include_not_eligible: bool = False, limit: int = MAX_RECOMMENDATIONS,
                    language: Language = "en", user: User | None = Depends(get_optional_user), db: Session = Depends(get_db)) -> list[SchemeRecommendation]:
    saved = db.get(CitizenProfile, user.user_id) if user else None
    profile = ProfileIn.model_validate(saved, from_attributes=True).model_dump() if saved else {}
    schemes = [s for s in load_from_db(db) if sector is None or s.sector == sector]
    results = rank(evaluate_all(schemes, profile))
    if not include_not_eligible:
        results = [r for r in results if r.state != "not_eligible"]
    audit.record(db, request, "recommendations.fetch", actor_id=user.user_id if user else None, detail={"sector": sector, "count": len(results)})
    return localize_recommendations(build_recommendations(results, language, limit=max(1, min(limit, 20))), language)


@router.get("/schemes")
def catalog(language: Language = "en", db: Session = Depends(get_db)) -> list[dict[str, str]]:
    """Public directory restricted to schemes backed by current verified documents."""
    return [
        {"name": scheme.name, "sector": scheme.sector,
         "summary": te(scheme.summary) if language == "te" else scheme.summary}
        for scheme in load_from_db(db)
    ]
