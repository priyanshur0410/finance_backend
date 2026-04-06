# ============================================================
# main.py — Finance Data Processing & Access Control API
# FastAPI + SQLAlchemy + SQLite
# ============================================================

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
import time

from database import init_db
from routers import auth_router, users_router, records_router, dashboard_router


# ── App instance ──────────────────────────────────────────
app = FastAPI(
    title       = "Finance Data Processing API",
    description = """
## Finance Dashboard Backend

A RESTful API for managing financial records with role-based access control.

### Roles & Permissions

| Endpoint Group  | Viewer | Analyst | Admin |
|-----------------|:------:|:-------:|:-----:|
| View Records    |   ✅   |   ✅    |  ✅   |
| Recent Activity |   ✅   |   ✅    |  ✅   |
| Analytics/Summary |  ❌   |   ✅    |  ✅   |
| Create Records  |   ❌   |   ❌    |  ✅   |
| Update Records  |   ❌   |   ❌    |  ✅   |
| Delete Records  |   ❌   |   ❌    |  ✅   |
| Manage Users    |   ❌   |   ❌    |  ✅   |

### Quick Start
1. `POST /auth/register` — create a user
2. `POST /auth/login` — get JWT token
3. Add header: `Authorization: Bearer <token>`
4. Hit any endpoint!
    """,
    version     = "1.0.0",
    docs_url    = "/docs",
    redoc_url   = "/redoc",
)


# ── CORS ──────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins  = ["*"],
    allow_methods  = ["*"],
    allow_headers  = ["*"],
)


# ── Request timing middleware ─────────────────────────────
@app.middleware("http")
async def add_process_time(request: Request, call_next):
    start = time.time()
    response = await call_next(request)
    response.headers["X-Process-Time"] = f"{(time.time() - start):.4f}s"
    return response


# ── Custom validation error handler ───────────────────────
@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    errors = []
    for err in exc.errors():
        errors.append({
            "field":   " → ".join(str(x) for x in err["loc"]),
            "message": err["msg"],
            "type":    err["type"],
        })
    return JSONResponse(
        status_code=422,
        content={"detail": "Validation failed", "errors": errors}
    )


# ── Routers ───────────────────────────────────────────────
app.include_router(auth_router.router)
app.include_router(users_router.router)
app.include_router(records_router.router)
app.include_router(dashboard_router.router)


# ── Root ──────────────────────────────────────────────────
@app.get("/", tags=["Health"])
def root():
    return {
        "service": "Finance Data Processing API",
        "version": "1.0.0",
        "status":  "running",
        "docs":    "/docs",
    }

@app.get("/health", tags=["Health"])
def health():
    return {"status": "ok", "database": "sqlite"}


# ── Startup: create tables + seed admin ──────────────────
@app.on_event("startup")
def startup():
    init_db()
    _seed_admin()

def _seed_admin():
    """Create default admin on first run if no users exist."""
    from database import SessionLocal, User
    from auth import hash_password

    db = SessionLocal()
    try:
        if db.query(User).count() == 0:
            admin = User(
                username  = "admin",
                email     = "admin@finance.local",
                hashed_pw = hash_password("Admin@123"),
                role      = "admin",
            )
            db.add(admin)

            # Seed demo users
            for uname, role, email in [
                ("analyst1", "analyst", "analyst@finance.local"),
                ("viewer1",  "viewer",  "viewer@finance.local"),
            ]:
                db.add(User(
                    username  = uname,
                    email     = email,
                    hashed_pw = hash_password("Demo@123"),
                    role      = role,
                ))

            db.commit()
            print("✅ Seeded default users: admin / analyst1 / viewer1")
    finally:
        db.close()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
