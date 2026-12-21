"""Authentication: admin login, who-am-I (DRD s3 JWT + RBAC, Stack s8)."""

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import audit
from app.db import get_db
from app.deps import get_current_user
from app.models import Role, User
from app.ratelimit import rate_limit
from app.schemas import LoginIn, TokenOut, UserOut
from app.security import create_access_token, verify_password

router = APIRouter(prefix="/auth", tags=["auth"], dependencies=[Depends(rate_limit)])


def _user_out(u: User) -> UserOut:
    return UserOut(user_id=u.user_id, email=u.email, role=u.role, language=u.language, consent=u.consent)


@router.post("/login", response_model=TokenOut)
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)) -> TokenOut:
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if user is None or user.role != Role.admin.value or not verify_password(body.password, user.password_hash):
        audit.record(db, request, "auth.login_failed")
        raise HTTPException(status_code=401, detail="Incorrect email or password")
    audit.record(db, request, "auth.login", actor_id=user.user_id)
    return TokenOut(access_token=create_access_token(user.user_id, user.role))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)) -> UserOut:
    return _user_out(user)
