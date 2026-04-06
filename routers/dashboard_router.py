# ============================================================
# routers/dashboard_router.py — Analytics & Dashboard APIs
#
# Access Control:
#   /summary        → analyst, admin
#   /trends         → analyst, admin
#   /categories     → analyst, admin
#   /recent         → viewer, analyst, admin
# ============================================================

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import Optional
from collections import defaultdict

from database import get_db, FinancialRecord, User
from auth import require_analyst, require_viewer
from schemas import (DashboardSummary, CategoryTotal,
                     MonthlyTrend, RecentActivity)

router = APIRouter(prefix="/dashboard", tags=["Dashboard & Analytics"])


# ── Helper: base query (excludes soft-deleted) ───────────
def active_records(db: Session, date_from=None, date_to=None):
    q = db.query(FinancialRecord).filter(FinancialRecord.is_deleted == False)
    if date_from:
        q = q.filter(FinancialRecord.date >= date_from)
    if date_to:
        q = q.filter(FinancialRecord.date <= date_to)
    return q


@router.get("/summary", response_model=DashboardSummary)
def get_summary(
    date_from: Optional[str] = Query(None, description="YYYY-MM-DD"),
    date_to:   Optional[str] = Query(None, description="YYYY-MM-DD"),
    _user:     User          = Depends(require_analyst),
    db:        Session       = Depends(get_db),
):
    """
    Full dashboard summary.
    Returns totals, category breakdown, monthly trends, recent activity.
    Accessible by: analyst, admin
    """
    records = active_records(db, date_from, date_to).all()

    # ── Totals ────────────────────────────────────────────
    total_income  = sum(r.amount for r in records if r.type == "income")
    total_expense = sum(r.amount for r in records if r.type == "expense")
    net_balance   = total_income - total_expense

    income_records  = [r for r in records if r.type == "income"]
    expense_records = [r for r in records if r.type == "expense"]

    # ── Category totals ───────────────────────────────────
    cat_income  = defaultdict(lambda: {"total": 0.0, "count": 0})
    cat_expense = defaultdict(lambda: {"total": 0.0, "count": 0})

    for r in records:
        target = cat_income if r.type == "income" else cat_expense
        target[r.category]["total"] += r.amount
        target[r.category]["count"] += 1

    category_totals = []
    for cat, data in {**cat_income, **cat_expense}.items():
        category_totals.append(
            CategoryTotal(category=cat, total=round(data["total"], 2), count=data["count"])
        )
    category_totals.sort(key=lambda x: x.total, reverse=True)

    # ── Monthly trends ────────────────────────────────────
    monthly = defaultdict(lambda: {"income": 0.0, "expense": 0.0})
    for r in records:
        month = r.date[:7]   # YYYY-MM
        if r.type == "income":
            monthly[month]["income"]  += r.amount
        else:
            monthly[month]["expense"] += r.amount

    monthly_trends = [
        MonthlyTrend(
            month   = m,
            income  = round(v["income"],  2),
            expense = round(v["expense"], 2),
            net     = round(v["income"] - v["expense"], 2),
        )
        for m, v in sorted(monthly.items())
    ]

    # ── Recent activity (last 10) ─────────────────────────
    recent = sorted(records, key=lambda r: r.date, reverse=True)[:10]
    recent_activity = [
        RecentActivity(
            id=r.id, amount=r.amount, type=r.type,
            category=r.category, date=r.date, description=r.description
        )
        for r in recent
    ]

    # ── Top categories ─────────────────────────────────────
    top_expense_cat = None
    top_income_cat  = None

    if cat_expense:
        top_expense_cat = max(cat_expense, key=lambda c: cat_expense[c]["total"])
    if cat_income:
        top_income_cat  = max(cat_income, key=lambda c: cat_income[c]["total"])

    return DashboardSummary(
        total_income         = round(total_income, 2),
        total_expense        = round(total_expense, 2),
        net_balance          = round(net_balance, 2),
        total_records        = len(records),
        income_count         = len(income_records),
        expense_count        = len(expense_records),
        category_totals      = category_totals,
        monthly_trends       = monthly_trends,
        recent_activity      = recent_activity,
        top_expense_category = top_expense_cat,
        top_income_category  = top_income_cat,
    )


@router.get("/categories")
def get_category_breakdown(
    type:      Optional[str] = Query(None, description="income or expense"),
    date_from: Optional[str] = Query(None),
    date_to:   Optional[str] = Query(None),
    _user:     User          = Depends(require_analyst),
    db:        Session       = Depends(get_db),
):
    """Category-wise totals with optional type and date filters."""
    q = active_records(db, date_from, date_to)
    if type:
        q = q.filter(FinancialRecord.type == type)

    records = q.all()
    cats = defaultdict(lambda: {"total": 0.0, "count": 0, "type": ""})

    for r in records:
        cats[r.category]["total"] += r.amount
        cats[r.category]["count"] += 1
        cats[r.category]["type"]   = r.type

    result = [
        {"category": cat, "total": round(d["total"], 2), "count": d["count"], "type": d["type"]}
        for cat, d in cats.items()
    ]
    result.sort(key=lambda x: x["total"], reverse=True)
    return {"categories": result, "total_categories": len(result)}


@router.get("/trends")
def get_monthly_trends(
    months:    int           = Query(12, ge=1, le=60, description="How many months of history"),
    _user:     User          = Depends(require_analyst),
    db:        Session       = Depends(get_db),
):
    """Monthly income vs expense trend for the last N months."""
    from datetime import datetime, timedelta
    cutoff = (datetime.utcnow() - timedelta(days=months * 30)).strftime("%Y-%m-%d")

    records = active_records(db, date_from=cutoff).all()
    monthly = defaultdict(lambda: {"income": 0.0, "expense": 0.0})

    for r in records:
        month = r.date[:7]
        if r.type == "income":
            monthly[month]["income"]  += r.amount
        else:
            monthly[month]["expense"] += r.amount

    trends = [
        {
            "month":   m,
            "income":  round(v["income"],  2),
            "expense": round(v["expense"], 2),
            "net":     round(v["income"] - v["expense"], 2),
        }
        for m, v in sorted(monthly.items())
    ]
    return {"trends": trends, "months_covered": len(trends)}


@router.get("/recent")
def get_recent_activity(
    limit: int  = Query(10, ge=1, le=50),
    _user: User = Depends(require_viewer),
    db:    Session = Depends(get_db),
):
    """
    Get most recent financial records.
    Accessible by: viewer, analyst, admin
    """
    records = (
        db.query(FinancialRecord)
        .filter(FinancialRecord.is_deleted == False)
        .order_by(FinancialRecord.date.desc(), FinancialRecord.created_at.desc())
        .limit(limit)
        .all()
    )

    return {
        "recent": [
            {
                "id":          r.id,
                "amount":      r.amount,
                "type":        r.type,
                "category":    r.category,
                "date":        r.date,
                "description": r.description,
            }
            for r in records
        ],
        "count": len(records)
    }
