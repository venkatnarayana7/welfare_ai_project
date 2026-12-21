"""Pydantic request/response shapes (DRD s12). The chat response already has the final shape the
papers describe - recommendations with eligibility state, reasons, citations and next step - so
the front end can be built against it now and the real pipeline can fill it in later."""

import uuid
from datetime import date
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

from app import vocab

Language = Literal["en", "te"]  # DRD s7: English + Telugu
EligibilityStateLiteral = Literal["eligible", "possibly_eligible", "not_eligible", "insufficient_information"]
PROFILE_FIELDS = ("age", "occupation", "income_band", "location", "social_category")


class ProfileIn(BaseModel):
    """The five eligibility factors, as controlled values (app/vocab.py) so rule matching is exact.
    `location` is the state / union territory; `area_type` (rural | urban) belongs with it."""

    age: int | None = Field(default=None, ge=0, le=120)
    occupation: str | None = Field(default=None, max_length=100)
    income_band: str | None = Field(default=None, max_length=50)
    location: str | None = Field(default=None, max_length=100)
    area_type: str | None = Field(default=None, max_length=10)
    social_category: str | None = Field(default=None, max_length=50)

    @field_validator("occupation", "income_band", "location", "area_type", "social_category", mode="before")
    @classmethod
    def _controlled(cls, value, info):
        if value in (None, ""):
            return None
        allowed = {"occupation": vocab.OCCUPATIONS, "income_band": vocab.INCOME_BANDS, "location": vocab.STATES,
                   "area_type": vocab.AREA_TYPES, "social_category": vocab.SOCIAL_CATEGORIES}[info.field_name]
        if value not in allowed:
            raise ValueError(f"'{value}' is not a valid {info.field_name}; choose one of: {', '.join(allowed)}")
        return value


class ProfileOut(ProfileIn):
    pass


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)


class TokenOut(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"


class UserOut(BaseModel):
    user_id: uuid.UUID
    email: EmailStr
    role: Literal["citizen", "admin"]
    language: Language
    consent: bool


class Citation(BaseModel):
    local_pdf: str | None = None
    document_title: str
    version: str | None = None
    page: int | None = None
    section: str | None = None
    excerpt: str | None = None  # the quoted passage from the official document
    source_url: str | None = None  # where the citizen can check it themselves
    last_verified: date | None = None


class SchemeRecommendation(BaseModel):
    scheme_id: uuid.UUID | None = None
    scheme_name: str
    summary: str | None = None  # what the scheme gives, in one plain sentence
    eligibility_state: EligibilityStateLiteral
    reasons: list[str] = []  # conditions met / not met, in plain language
    missing_fields: list[str] = []  # profile fields needed to decide (FR-12)
    to_verify: list[str] = []  # conditions the profile cannot answer: "please check"
    citations: list[Citation] = []  # the exact passages the decisive rules come from
    next_step: str | None = None


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    language: Language | None = None  # None = detect (Stack s7)
    category: str | None = Field(default=None, max_length=50)  # from the home-page category selector
    profile: ProfileIn | None = None  # optional, per-request (guests)
    conversation_id: uuid.UUID | None = None


class ChatResponse(BaseModel):
    request_id: str
    conversation_id: uuid.UUID
    message_id: uuid.UUID
    language: Language
    answer: str
    # "no_evidence": nothing could be verified from official sources (DRD s6.2 / s10 grounding guard)
    # "answered": grounded answer with citations;  "clarification": asking for missing fields
    status: Literal["answered", "clarification", "no_evidence"]
    grounded: bool
    recommendations: list[SchemeRecommendation] = []
    citations: list[Citation] = []
    clarification_fields: list[str] = []
    disclaimer: str
    pipeline: Literal["stub", "retrieval", "rag"] = "stub"
