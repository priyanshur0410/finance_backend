# Finance Data Processing & Access Control Backend

A clean, well-structured REST API built with **FastAPI + SQLAlchemy + SQLite**
for managing financial records with role-based access control.

---

## Tech Stack

| Layer       | Choice                              |
|-------------|-------------------------------------|
| Framework   | FastAPI 0.110                       |
| ORM         | SQLAlchemy 2.0                      |
| Database    | SQLite (file: `finance.db`)         |
| Auth        | JWT (python-jose) + bcrypt          |
| Validation  | Pydantic v2                         |
| Tests       | pytest + FastAPI TestClient         |

---

## Project Structure

```
finance_backend/
├── main.py                  ← FastAPI app, startup, CORS
├── database.py              ← SQLAlchemy models + DB init
├── auth.py                  ← JWT auth + role guards
├── schemas.py               ← Pydantic request/response models
├── seed_data.py             ← Demo data seeder (90 days)
├── requirements.txt
├── routers/
│   ├── auth_router.py       ← POST /auth/register, /auth/login
│   ├── users_router.py      ← GET/POST/PATCH/DELETE /users
│   ├── records_router.py    ← CRUD /records
│   └── dashboard_router.py  ← GET /dashboard/*
└── tests/
    └── test_api.py          ← Integration tests (pytest)
```

---

## Setup & Run

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Run the server
```bash
uvicorn main:app --reload
```

Server starts at **http://localhost:8000**
Interactive docs at **http://localhost:8000/docs**

### 3. Seed demo data (optional)
```bash
python seed_data.py
```

### 4. Run tests
```bash
pytest tests/ -v
```

---

## Default Users (auto-created on first run)

| Username  | Password   | Role     |
|-----------|------------|----------|
| `admin`   | `Admin@123`| admin    |
| `analyst1`| `Demo@123` | analyst  |
| `viewer1` | `Demo@123` | viewer   |

---

## Role & Permission Matrix

| Action                | Viewer | Analyst | Admin |
|-----------------------|:------:|:-------:|:-----:|
| View records list     |   ✅   |   ✅    |  ✅   |
| View single record    |   ✅   |   ✅    |  ✅   |
| Recent activity       |   ✅   |   ✅    |  ✅   |
| Dashboard summary     |   ❌   |   ✅    |  ✅   |
| Category breakdown    |   ❌   |   ✅    |  ✅   |
| Monthly trends        |   ❌   |   ✅    |  ✅   |
| Create records        |   ❌   |   ❌    |  ✅   |
| Update records        |   ❌   |   ❌    |  ✅   |
| Delete records        |   ❌   |   ❌    |  ✅   |
| List all users        |   ❌   |   ❌    |  ✅   |
| Create/update users   |   ❌   |   ❌    |  ✅   |

---

## API Reference

### Authentication

```
POST /auth/register    Create account
POST /auth/login       Get JWT token
```

All protected endpoints require:
```
Authorization: Bearer <your_jwt_token>
```

---

### Financial Records

```
GET    /records                  List records (filter: type, category, date_from, date_to, search)
GET    /records/{id}             Get single record
POST   /records                  Create record [admin]
PATCH  /records/{id}             Update record [admin]
DELETE /records/{id}             Soft-delete record [admin]
```

**Filter examples:**
```
GET /records?type=expense&category=Rent&date_from=2024-01-01&date_to=2024-03-31
GET /records?search=salary&page=2&page_size=10
```

**Create record body:**
```json
{
  "amount": 5000.00,
  "type": "income",
  "category": "Salary",
  "date": "2024-03-15",
  "description": "March salary payment"
}
```

---

### Dashboard Analytics

```
GET /dashboard/summary         Full summary (totals, categories, trends, recent)
GET /dashboard/categories      Category-wise totals (filter: type)
GET /dashboard/trends          Monthly income vs expense trend (?months=12)
GET /dashboard/recent          Last N records (?limit=10) [viewer+]
```

**Summary response includes:**
- `total_income`, `total_expense`, `net_balance`
- `category_totals` — ranked by amount
- `monthly_trends` — month-by-month income/expense/net
- `recent_activity` — last 10 records
- `top_expense_category`, `top_income_category`

---

### User Management (Admin only)

```
GET    /users               List users (filter: role, is_active, pagination)
GET    /users/me            My profile (all roles)
GET    /users/{id}          Get user by ID
POST   /users               Create user with any role
PATCH  /users/{id}          Update email, role, or active status
DELETE /users/{id}          Delete user (cannot delete self)
```

---

## Data Models

### User
```
id, username, email, hashed_password, role, is_active, created_at, updated_at
```

### FinancialRecord
```
id, amount, type (income|expense), category, date, description,
created_by (user_id), is_deleted (soft delete), created_at, updated_at
```

---

## Key Design Decisions

**1. Soft Delete**
Records are never permanently deleted. `is_deleted=True` hides them from
all list/detail endpoints. This preserves audit history and analytics accuracy.

**2. Role Guards as Reusable Dependencies**
```python
require_admin   = require_role(UserRole.admin)
require_analyst = require_role(UserRole.analyst, UserRole.admin)
require_viewer  = require_role(UserRole.viewer, UserRole.analyst, UserRole.admin)
```
Adding a new role requires changing only `auth.py` — not every endpoint.

**3. SQLite for Simplicity**
SQLite was chosen to eliminate setup overhead. The SQLAlchemy ORM means
switching to PostgreSQL/MySQL requires only changing `DATABASE_URL` in
`database.py` — zero code changes elsewhere.

**4. Pagination on all list endpoints**
All list responses include `meta.total`, `meta.page`, `meta.total_pages`
so frontends can implement pagination without extra API calls.

**5. Analytics computed in Python (not raw SQL)**
Dashboard aggregations use Python `defaultdict` instead of SQL GROUP BY.
Rationale: easier to read, test, and modify. For large datasets (10k+ records),
these would be refactored to SQL aggregations with indexes.

---

## Assumptions

- Amounts are always positive floats. The `type` field (income/expense) indicates direction.
- Dates are stored as `YYYY-MM-DD` strings for simplicity and SQLite compatibility.
- JWT tokens expire after 24 hours. No refresh token mechanism (out of scope).
- The first user registered via `POST /auth/register` gets `viewer` role by default.
  Admins are created by the auto-seed or by another admin via `POST /users`.

---

## Potential Improvements

- PostgreSQL for production (connection pooling, better concurrency)
- Redis-based rate limiting per user/IP
- Refresh token support
- Audit log table (track all mutations with who/when/what)
- Background job for monthly report generation
- File upload support for bulk CSV import of records
- Email notifications for budget threshold alerts

---

## Error Responses

All errors follow a consistent format:

```json
{
  "detail": "Human readable error message"
}
```

Validation errors:
```json
{
  "detail": "Validation failed",
  "errors": [
    { "field": "body → amount", "message": "Input should be greater than 0", "type": "greater_than" }
  ]
}
```

| Status | Meaning                              |
|--------|--------------------------------------|
| 400    | Bad request / business logic error   |
| 401    | Not authenticated / invalid token    |
| 403    | Authenticated but insufficient role  |
| 404    | Resource not found                   |
| 422    | Validation error (schema mismatch)   |
| 500    | Unexpected server error              |
