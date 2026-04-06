# ============================================================
# routers/auth_router.py — Login + Register endpoints
# ============================================================

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from database import get_db, User
from auth import hash_password, verify_password, create_token
from schemas import LoginRequest, TokenResponse, UserCreate, UserResponse, MessageResponse

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=UserResponse, status_code=201)
def register(payload: UserCreate, db: Session = Depends(get_db)):
    """
    Register a new user.
    - Default role: viewer
    - Admins can register users with elevated roles via /users endpoint
    """
    # Check duplicate username
    if db.query(User).filter(User.username == payload.username).first():
        raise HTTPException(status_code=400, detail="Username already taken")

    # Check duplicate email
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


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    """
    Login with username + password.
    Returns a JWT Bearer token valid for 24 hours.
    """
    user = db.query(User).filter(
        User.username == payload.username.lower(),
        User.is_active == True
    ).first()

    if not user or not verify_password(payload.password, user.hashed_pw):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials"
        )

    token = create_token({"sub": user.id, "role": user.role})

    return TokenResponse(
        access_token = token,
        user_id      = user.id,
        username     = user.username,
        role         = user.role,
    )
