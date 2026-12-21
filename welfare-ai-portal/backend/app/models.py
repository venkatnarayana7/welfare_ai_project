"""Data model - Tech Stack DRD s5 (11 entities).

Fields marked [ext] are small additions the DRD's list does not name but the rest
of the papers require (login, RBAC, ingestion status for the admin audit FR-13,
guest chat, the six sectors of Paper s1.1).
"""

import enum
import uuid
from datetime import date, datetime, timezone

from pgvector.sqlalchemy import Vector
from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from app.config import get_settings

EMBEDDING_DIM = get_settings().embedding_dim


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _uuid() -> uuid.UUID:
    return uuid.uuid4()


class Base(DeclarativeBase):
    pass


class Role(str, enum.Enum):  # DRD s8 RBAC: separate citizen and administrator privileges
    citizen = "citizen"
    admin = "admin"


class EligibilityState(str, enum.Enum):  # DRD s6.2
    eligible = "eligible"
    possibly_eligible = "possibly_eligible"
    not_eligible = "not_eligible"
    insufficient_information = "insufficient_information"


class User(Base):
    __tablename__ = "users"
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_uuid)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)  # [ext]
    password_hash: Mapped[str] = mapped_column(String(100))  # [ext]
    role: Mapped[str] = mapped_column(String(16), default=Role.citizen.value)  # [ext]
    language: Mapped[str] = mapped_column(String(8), default="en")
    consent: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    profile: Mapped["CitizenProfile | None"] = relationship(back_populates="user", cascade="all, delete-orphan")


class CitizenProfile(Base):
    """The five eligibility factors (Arch s1, DRD s5). All optional - data minimisation (DRD s8)."""

    __tablename__ = "citizen_profiles"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"), primary_key=True)
    age: Mapped[int | None] = mapped_column(Integer)
    occupation: Mapped[str | None] = mapped_column(String(100))
    income_band: Mapped[str | None] = mapped_column(String(50))
    location: Mapped[str | None] = mapped_column(String(100))  # state / union territory (vocab.STATES)
    area_type: Mapped[str | None] = mapped_column(String(10))  # [ext] rural | urban - several schemes are rural-only or urban-only
    social_category: Mapped[str | None] = mapped_column(String(50))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)  # [ext]

    user: Mapped[User] = relationship(back_populates="profile")


class Scheme(Base):
    __tablename__ = "schemes"
    scheme_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(300), index=True)
    ministry: Mapped[str | None] = mapped_column(String(200))
    state: Mapped[str | None] = mapped_column(String(100))
    level: Mapped[str | None] = mapped_column(String(30))  # central / state
    status: Mapped[str] = mapped_column(String(20), default="active")  # active / retired (DRD s14 retirement workflow)
    last_verified: Mapped[date | None] = mapped_column(Date)
    sector: Mapped[str | None] = mapped_column(String(50))  # [ext] Paper s1.1 six sectors
    summary: Mapped[str | None] = mapped_column(Text)  # [ext] one plain sentence on what the scheme gives
    source_titles: Mapped[list | None] = mapped_column(JSON)  # [ext] titles of the verified documents the rules rest on

    rules: Mapped[list["EligibilityRule"]] = relationship(back_populates="scheme", cascade="all, delete-orphan")


class Document(Base):
    """Official provenance of a source file (DRD s5, s6.1)."""

    __tablename__ = "documents"
    document_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_uuid)
    title: Mapped[str] = mapped_column(String(400))
    source_url: Mapped[str | None] = mapped_column(String(1000))
    publisher: Mapped[str | None] = mapped_column(String(200))
    version: Mapped[str | None] = mapped_column(String(200))  # e.g. "G.O.Ms.No.43 dated 13.06.2024"
    checksum: Mapped[str | None] = mapped_column(String(128), index=True)
    language: Mapped[str] = mapped_column(String(8), default="en")  # DRD s6.1: store language
    scheme_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("schemes.scheme_id", ondelete="SET NULL"))  # [ext]
    status: Mapped[str] = mapped_column(String(20), default="uploaded")  # [ext] FR-13 ingestion status
    storage_path: Mapped[str | None] = mapped_column(String(500))  # [ext] object storage key
    last_verified: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)  # [ext]

    chunks: Mapped[list["DocumentChunk"]] = relationship(back_populates="document", cascade="all, delete-orphan")


class DocumentChunk(Base):
    """Retrieval unit; page + section kept for citations (DRD s6.1)."""

    __tablename__ = "document_chunks"
    chunk_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_uuid)
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("documents.document_id", ondelete="CASCADE"), index=True)
    page: Mapped[int | None] = mapped_column(Integer)
    section: Mapped[str | None] = mapped_column(String(300))
    text: Mapped[str] = mapped_column(Text)
    # pgvector on PostgreSQL; plain JSON on SQLite so unit tests run without a database server.
    embedding: Mapped[list[float] | None] = mapped_column(Vector(EMBEDDING_DIM).with_variant(JSON(), "sqlite"))

    document: Mapped[Document] = relationship(back_populates="chunks")


class EligibilityRule(Base):
    """Machine-readable condition; the quoted source passage stays the authority (DRD s6.1).

    kind     require  the citizen must satisfy it            (checkable from the profile)
             exclude  if the citizen matches it, NOT eligible (checkable from the profile)
             support  a soft match that raises the fit score but never decides eligibility
             verify   a condition the profile cannot capture (e.g. poverty-line status): shown as "please check"
    attribute age | income | occupation | state | area_type | social_category   (none for kind=verify)
    operator  gte lte between in not_in eq
    """

    __tablename__ = "eligibility_rules"
    rule_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_uuid)
    scheme_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("schemes.scheme_id", ondelete="CASCADE"), index=True)
    attribute: Mapped[str] = mapped_column(String(50))
    operator: Mapped[str] = mapped_column(String(10))
    value: Mapped[dict | list | str | int | float | None] = mapped_column(JSON)
    source_chunk_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("document_chunks.chunk_id", ondelete="SET NULL"))
    rule_key: Mapped[str | None] = mapped_column(String(100))  # [ext] stable id inside the scheme (rules.yaml)
    kind: Mapped[str] = mapped_column(String(10), default="require")  # [ext]
    description: Mapped[str | None] = mapped_column(Text)  # [ext] the plain-language condition shown to the citizen
    evidence: Mapped[dict | None] = mapped_column(JSON)  # [ext] {document, page, quote}: survives re-indexing, unlike chunk ids
    sort: Mapped[int] = mapped_column(Integer, default=0)  # [ext]

    scheme: Mapped[Scheme] = relationship(back_populates="rules")


class Conversation(Base):
    __tablename__ = "conversations"
    conversation_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_uuid)
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.user_id", ondelete="SET NULL"), index=True)  # null = guest
    language: Mapped[str] = mapped_column(String(8), default="en")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)  # [ext]

    messages: Mapped[list["Message"]] = relationship(back_populates="conversation", cascade="all, delete-orphan", order_by="Message.timestamp")


class Message(Base):
    __tablename__ = "messages"
    message_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_uuid)
    conversation_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("conversations.conversation_id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(16))  # user / assistant
    text: Mapped[str] = mapped_column(Text)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    conversation: Mapped[Conversation] = relationship(back_populates="messages")


class Recommendation(Base):
    __tablename__ = "recommendations"
    recommendation_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_uuid)
    message_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("messages.message_id", ondelete="CASCADE"), index=True)  # [ext]
    scheme_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("schemes.scheme_id", ondelete="CASCADE"))
    score: Mapped[float] = mapped_column(Float)
    eligibility_state: Mapped[str] = mapped_column(String(30))
    evidence_ids: Mapped[list[str]] = mapped_column(JSON, default=list)  # chunk ids that back the recommendation


class Feedback(Base):
    __tablename__ = "feedback"
    feedback_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_uuid)
    message_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("messages.message_id", ondelete="CASCADE"), index=True)
    rating: Mapped[int] = mapped_column(Integer)  # 1-5
    comment: Mapped[str | None] = mapped_column(Text)


class AuditLog(Base):
    """Security/admin trace: request, evidence and model metadata, not raw sensitive content (DRD s8)."""

    __tablename__ = "audit_logs"
    event_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_uuid)
    actor_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)  # null = guest / system
    action: Mapped[str] = mapped_column(String(100), index=True)
    request_id: Mapped[str | None] = mapped_column(String(64), index=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    detail: Mapped[dict | None] = mapped_column(JSON)  # [ext]
