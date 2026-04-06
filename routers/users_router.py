# ============================================================
# routers/users_router.py — User management (Admin only)
# ============================================================

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import Optional
import math

from database import get_db, User, UserRole
from auth import get_current_user, require_admin, hash_password
from schemas import (UserCreate, UserUpdate, UserResponse,
                     UsersListResponse, PaginationMeta, MessageResponse)

router = APIRouter(prefix="/users", tags=["User Management"])


@router.get("", response_model=UsersListResponse)
def list_users(
    page:      int            = Query(1, ge=1),
    page_size: int            = Query(20, ge=1, le=100),
    role:      Optional[str]  = Query(None),
    is_active: Optional[bool] = Query(None),
    _admin:    User           = Depends(require_admin),
    db:        Session        = Depends(get_db),
):
    """List all users with optional filters. Admin only."""
    q = db.query(User)
    if role:
        q = q.filter(User.role == role)
    if is_active is not None:
        q = q.filter(User.is_active == is_active)

    total   = q.count()
    offset  = (page - 1) * page_size
    users   = q.order_by(User.created_at.desc()).offset(offset).limit(page_size).all()

    return UsersListResponse(
        users=users,
        meta=PaginationMeta(
            total=total, page=page,
            page_size=page_size,
            total_pages=math.ceil(total / page_size) or 1
        )
    )


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    """Get currently authenticated user's profile."""
    return current_user


@router.get("/{user_id}", response_model=UserResponse)
def get_user(
    user_id: str,
    _admin:  User    = Depends(require_admin),
    db:      Session = Depends(get_db),
):
    """Get a specific user by ID. Admin only."""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.post("", response_model=UserResponse, status_code=201)
def create_user(
    payload: UserCreate,
    _admin:  User    = Depends(require_admin),
    db:      Session = Depends(get_db),
):
    """Create a user with a specific role. Admin only."""
    if db.query(User).filter(User.username == payload.username).first():
        raise HTTPException(status_code=400, detail="Username already taken")
    if db.query(User).filter(User.email == payload.email).first():
        raise HTTPException(status_code=400, detail="Email already registered")

    user = User(
        username  = payload.username,
        email     = payload.email,
        hashed_pw = hash_password(payload.password),
        role      = payload.role.value,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.patch("/{user_id}", response_model=UserResponse)
def update_user(
    user_id: str,
    payload: UserUpdate,
    _admin:  User    = Depends(require_admin),
    db:      Session = Depends(get_db),
):
    """Update user role or status. Admin only."""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if payload.email is not None:
        existing = db.query(User).filter(User.email == payload.email, User.id != user_id).first()
        if existing:
            raise HTTPException(status_code=400, detail="Email already in use")
        user.email = payload.email

    if payload.role is not None:
        user.role = payload.role.value

    if payload.is_active is not None:
        user.is_active = payload.is_active

    db.commit()
    db.refresh(user)
    return user


@router.delete("/{user_id}", response_model=MessageResponse)
def delete_user(
    user_id:      str,
    current_admin: User    = Depends(require_admin),
    db:            Session = Depends(get_db),
):
    """Delete a user. Admin only. Cannot delete yourself."""
    if user_id == current_admin.id:
        raise HTTPException(status_code=400, detail="Cannot delete your own account")

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    db.delete(user)
    db.commit()
    return {"message": f"User '{user.username}' deleted successfully"}
