# ============================================================
# routers/records_router.py — Financial Records CRUD
#
# Access Control:
#   GET (list/detail) → viewer, analyst, admin
#   POST / PATCH      → admin only
#   DELETE            → admin only (soft delete)
# ============================================================

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import Optional
import math

from database import get_db, FinancialRecord, User
from auth import get_current_user, require_admin, require_viewer
from schemas import (RecordCreate, RecordUpdate, RecordResponse,
                     RecordsListResponse, PaginationMeta, MessageResponse)

router = APIRouter(prefix="/records", tags=["Financial Records"])


@router.get("", response_model=RecordsListResponse)
def list_records(
    page:      int            = Query(1, ge=1),
    page_size: int            = Query(20, ge=1, le=100),
    type:      Optional[str]  = Query(None, description="income or expense"),
    category:  Optional[str]  = Query(None),
    date_from: Optional[str]  = Query(None, description="YYYY-MM-DD"),
    date_to:   Optional[str]  = Query(None, description="YYYY-MM-DD"),
    search:    Optional[str]  = Query(None, description="Search in description"),
    _user:     User           = Depends(require_viewer),
    db:        Session        = Depends(get_db),
):
    """
    List financial records with filters.
    Accessible by: viewer, analyst, admin
    """
    q = db.query(FinancialRecord).filter(FinancialRecord.is_deleted == False)

    if type:
        if type not in ("income", "expense"):
            raise HTTPException(status_code=400, detail="type must be 'income' or 'expense'")
        q = q.filter(FinancialRecord.type == type)

    if category:
        q = q.filter(FinancialRecord.category.ilike(f"%{category}%"))

    if date_from:
        q = q.filter(FinancialRecord.date >= date_from)

    if date_to:
        q = q.filter(FinancialRecord.date <= date_to)

    if search:
        q = q.filter(FinancialRecord.description.ilike(f"%{search}%"))

    total   = q.count()
    offset  = (page - 1) * page_size
    records = q.order_by(FinancialRecord.date.desc()).offset(offset).limit(page_size).all()

    return RecordsListResponse(
        records=records,
        meta=PaginationMeta(
            total=total, page=page,
            page_size=page_size,
            total_pages=math.ceil(total / page_size) or 1
        )
    )


@router.get("/{record_id}", response_model=RecordResponse)
def get_record(
    record_id: str,
    _user:     User    = Depends(require_viewer),
    db:        Session = Depends(get_db),
):
    """Get a single record by ID. Accessible by all authenticated users."""
    record = db.query(FinancialRecord).filter(
        FinancialRecord.id == record_id,
        FinancialRecord.is_deleted == False
    ).first()

    if not record:
        raise HTTPException(status_code=404, detail="Record not found")
    return record


@router.post("", response_model=RecordResponse, status_code=201)
def create_record(
    payload: RecordCreate,
    admin:   User    = Depends(require_admin),
    db:      Session = Depends(get_db),
):
    """Create a new financial record. Admin only."""
    record = FinancialRecord(
        amount      = payload.amount,
        type        = payload.type.value,
        category    = payload.category.strip(),
        date        = payload.date,
        description = payload.description or "",
        created_by  = admin.id,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


@router.patch("/{record_id}", response_model=RecordResponse)
def update_record(
    record_id: str,
    payload:   RecordUpdate,
    _admin:    User    = Depends(require_admin),
    db:        Session = Depends(get_db),
):
    """Update a financial record. Admin only."""
    record = db.query(FinancialRecord).filter(
        FinancialRecord.id == record_id,
        FinancialRecord.is_deleted == False
    ).first()

    if not record:
        raise HTTPException(status_code=404, detail="Record not found")

    if payload.amount is not None:
        record.amount = payload.amount
    if payload.type is not None:
        record.type = payload.type.value
    if payload.category is not None:
        record.category = payload.category.strip()
    if payload.date is not None:
        record.date = payload.date
    if payload.description is not None:
        record.description = payload.description

    db.commit()
    db.refresh(record)
    return record


@router.delete("/{record_id}", response_model=MessageResponse)
def delete_record(
    record_id: str,
    _admin:    User    = Depends(require_admin),
    db:        Session = Depends(get_db),
):
    """
    Soft-delete a record (is_deleted = True).
    Admin only. Record is not permanently removed.
    """
    record = db.query(FinancialRecord).filter(
        FinancialRecord.id == record_id,
        FinancialRecord.is_deleted == False
    ).first()

    if not record:
        raise HTTPException(status_code=404, detail="Record not found")

    record.is_deleted = True
    db.commit()
    return {"message": f"Record {record_id} soft-deleted successfully"}
