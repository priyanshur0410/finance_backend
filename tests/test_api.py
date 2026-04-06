"""
tests/test_api.py — Integration Tests
Run: pytest tests/ -v
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from database import Base, get_db
from main import app

# ── In-memory SQLite for tests ─────────────────────────────
TEST_DB_URL = "sqlite:///./test_finance.db"

engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def override_get_db():
    db = TestingSession()
    try:
        yield db
    finally:
        db.close()

app.dependency_overrides[get_db] = override_get_db

@pytest.fixture(autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)

client = TestClient(app)


# ── Helper ─────────────────────────────────────────────────
def register_and_login(username, password, role="admin"):
    client.post("/auth/register", json={
        "username": username, "email": f"{username}@test.com",
        "password": password, "role": role
    })
    r = client.post("/auth/login", json={"username": username, "password": password})
    return r.json()["access_token"]

def auth_headers(token):
    return {"Authorization": f"Bearer {token}"}


# ══════════════════════════════════════════════════════════
# AUTH TESTS
# ══════════════════════════════════════════════════════════

class TestAuth:
    def test_register_success(self):
        r = client.post("/auth/register", json={
            "username": "testuser", "email": "test@test.com", "password": "Test@123"
        })
        assert r.status_code == 201
        assert r.json()["username"] == "testuser"
        assert r.json()["role"] == "viewer"

    def test_register_duplicate_username(self):
        client.post("/auth/register", json={
            "username": "dupuser", "email": "a@test.com", "password": "Test@123"
        })
        r = client.post("/auth/register", json={
            "username": "dupuser", "email": "b@test.com", "password": "Test@123"
        })
        assert r.status_code == 400
        assert "already taken" in r.json()["detail"]

    def test_login_success(self):
        client.post("/auth/register", json={
            "username": "logintest", "email": "login@test.com", "password": "Login@123"
        })
        r = client.post("/auth/login", json={"username": "logintest", "password": "Login@123"})
        assert r.status_code == 200
        assert "access_token" in r.json()

    def test_login_wrong_password(self):
        client.post("/auth/register", json={
            "username": "badpass", "email": "bad@test.com", "password": "Correct@123"
        })
        r = client.post("/auth/login", json={"username": "badpass", "password": "Wrong@123"})
        assert r.status_code == 401


# ══════════════════════════════════════════════════════════
# RECORDS TESTS
# ══════════════════════════════════════════════════════════

class TestRecords:
    def test_create_record_admin(self):
        token = register_and_login("adminuser", "Admin@123", "admin")
        r = client.post("/records", headers=auth_headers(token), json={
            "amount": 5000.00, "type": "income", "category": "Salary",
            "date": "2024-03-15", "description": "March salary"
        })
        assert r.status_code == 201
        assert r.json()["amount"] == 5000.00
        assert r.json()["type"] == "income"

    def test_create_record_viewer_forbidden(self):
        token = register_and_login("vieweruser", "View@123", "viewer")
        r = client.post("/records", headers=auth_headers(token), json={
            "amount": 100.0, "type": "expense", "category": "Food",
            "date": "2024-03-15"
        })
        assert r.status_code == 403

    def test_list_records_viewer(self):
        # Admin creates record
        admin_token = register_and_login("admin2", "Admin@123", "admin")
        client.post("/records", headers=auth_headers(admin_token), json={
            "amount": 200.0, "type": "expense", "category": "Food",
            "date": "2024-03-10"
        })
        # Viewer can read
        viewer_token = register_and_login("viewer2", "View@123", "viewer")
        r = client.get("/records", headers=auth_headers(viewer_token))
        assert r.status_code == 200
        assert "records" in r.json()

    def test_filter_by_type(self):
        token = register_and_login("admin3", "Admin@123", "admin")
        client.post("/records", headers=auth_headers(token), json={
            "amount": 1000.0, "type": "income", "category": "Salary", "date": "2024-03-01"
        })
        client.post("/records", headers=auth_headers(token), json={
            "amount": 500.0, "type": "expense", "category": "Rent", "date": "2024-03-02"
        })
        r = client.get("/records?type=income", headers=auth_headers(token))
        assert r.status_code == 200
        records = r.json()["records"]
        assert all(rec["type"] == "income" for rec in records)

    def test_soft_delete(self):
        token = register_and_login("admin4", "Admin@123", "admin")
        create_r = client.post("/records", headers=auth_headers(token), json={
            "amount": 300.0, "type": "expense", "category": "Misc", "date": "2024-03-05"
        })
        record_id = create_r.json()["id"]

        # Delete
        del_r = client.delete(f"/records/{record_id}", headers=auth_headers(token))
        assert del_r.status_code == 200

        # Should not appear in list
        list_r = client.get("/records", headers=auth_headers(token))
        ids = [r["id"] for r in list_r.json()["records"]]
        assert record_id not in ids

    def test_invalid_amount(self):
        token = register_and_login("admin5", "Admin@123", "admin")
        r = client.post("/records", headers=auth_headers(token), json={
            "amount": -100.0, "type": "expense", "category": "Food", "date": "2024-03-01"
        })
        assert r.status_code == 422

    def test_invalid_date_format(self):
        token = register_and_login("admin6", "Admin@123", "admin")
        r = client.post("/records", headers=auth_headers(token), json={
            "amount": 100.0, "type": "expense", "category": "Food", "date": "15-03-2024"
        })
        assert r.status_code == 422


# ══════════════════════════════════════════════════════════
# DASHBOARD TESTS
# ══════════════════════════════════════════════════════════

class TestDashboard:
    def test_summary_analyst(self):
        token = register_and_login("analyst9", "Analyst@123", "analyst")
        r = client.get("/dashboard/summary", headers=auth_headers(token))
        assert r.status_code == 200
        data = r.json()
        assert "total_income" in data
        assert "total_expense" in data
        assert "net_balance" in data
        assert "monthly_trends" in data

    def test_summary_viewer_forbidden(self):
        token = register_and_login("viewer9", "View@123", "viewer")
        r = client.get("/dashboard/summary", headers=auth_headers(token))
        assert r.status_code == 403

    def test_recent_viewer_allowed(self):
        token = register_and_login("viewer10", "View@123", "viewer")
        r = client.get("/dashboard/recent", headers=auth_headers(token))
        assert r.status_code == 200

    def test_no_auth_blocked(self):
        r = client.get("/dashboard/summary")
        assert r.status_code == 403  # No token = no access


# ══════════════════════════════════════════════════════════
# USER MANAGEMENT TESTS
# ══════════════════════════════════════════════════════════

class TestUsers:
    def test_list_users_admin_only(self):
        admin_token  = register_and_login("adminlist", "Admin@123", "admin")
        viewer_token = register_and_login("viewlist",  "View@123",  "viewer")

        admin_r  = client.get("/users", headers=auth_headers(admin_token))
        viewer_r = client.get("/users", headers=auth_headers(viewer_token))

        assert admin_r.status_code  == 200
        assert viewer_r.status_code == 403

    def test_get_me(self):
        token = register_and_login("meuser", "Me@123456", "viewer")
        r = client.get("/users/me", headers=auth_headers(token))
        assert r.status_code == 200
        assert r.json()["username"] == "meuser"
