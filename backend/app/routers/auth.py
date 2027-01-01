import re

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import current_user
from app.models import Membership, User, Workspace
from app.schemas import AuthOut, LoginIn, RegisterIn, UserOut, WorkspaceOut
from app.security import create_access_token, hash_password, verify_password
from app.services.provisioning import provision_workspace

router = APIRouter(prefix="/auth", tags=["auth"])


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "workspace"


def _workspaces_for(db: Session, user: User) -> list[WorkspaceOut]:
    rows = db.execute(
        select(Workspace, Membership.role)
        .join(Membership, Membership.workspace_id == Workspace.id)
        .where(Membership.user_id == user.id)
        .order_by(Workspace.created_at)
    ).all()
    return [WorkspaceOut(id=w.id, name=w.name, slug=w.slug, role=role) for w, role in rows]


@router.post("/register", response_model=AuthOut, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterIn, db: Session = Depends(get_db)) -> AuthOut:
    if db.scalar(select(User).where(User.email == payload.email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Email is already registered")

    user = User(email=payload.email, full_name=payload.full_name, password_hash=hash_password(payload.password))
    base_slug = _slugify(payload.workspace_name)
    slug = base_slug
    suffix = 2
    while db.scalar(select(Workspace).where(Workspace.slug == slug)):
        slug = f"{base_slug}-{suffix}"
        suffix += 1
    workspace = Workspace(name=payload.workspace_name, slug=slug)
    db.add_all([user, workspace])
    db.flush()
    db.add(Membership(user_id=user.id, workspace_id=workspace.id, role="owner"))
    db.flush()
    # New workspace starts with the real public-source knowledge base.
    provision_workspace(db, workspace.id)
    db.commit()
    db.refresh(user)
    return AuthOut(
        access_token=create_access_token(user),
        user=UserOut.model_validate(user),
        workspaces=_workspaces_for(db, user),
    )


@router.post("/login", response_model=AuthOut)
def login(payload: LoginIn, db: Session = Depends(get_db)) -> AuthOut:
    user = db.scalar(select(User).where(User.email == payload.email.strip().lower()))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password")
    return AuthOut(
        access_token=create_access_token(user),
        user=UserOut.model_validate(user),
        workspaces=_workspaces_for(db, user),
    )


@router.get("/me", response_model=AuthOut)
def me(user: User = Depends(current_user), db: Session = Depends(get_db)) -> AuthOut:
    return AuthOut(
        access_token=create_access_token(user),
        user=UserOut.model_validate(user),
        workspaces=_workspaces_for(db, user),
    )
