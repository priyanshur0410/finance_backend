"""
seed_data.py — Populate database with sample financial records
Run: python seed_data.py
"""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from database import SessionLocal, FinancialRecord, User, init_db
from datetime import date, timedelta
import random

CATEGORIES_INCOME  = ["Salary", "Freelance", "Investment", "Rental", "Bonus"]
CATEGORIES_EXPENSE = ["Rent", "Utilities", "Food", "Transport", "Marketing",
                      "Software", "Hardware", "Insurance", "Travel", "Misc"]

def seed():
    init_db()
    db = SessionLocal()

    admin = db.query(User).filter(User.role == "admin").first()
    if not admin:
        print("❌ No admin found. Run the app first to create default users.")
        db.close()
        return

    # Check if already seeded
    if db.query(FinancialRecord).count() > 0:
        print("⚠️  Records already exist. Skipping seed.")
        db.close()
        return

    records = []
    base_date = date.today()

    for i in range(90):  # 90 days of data
        d = (base_date - timedelta(days=i)).strftime("%Y-%m-%d")

        # 1-3 records per day
        for _ in range(random.randint(1, 3)):
            is_income = random.random() < 0.35
            if is_income:
                records.append(FinancialRecord(
                    amount      = round(random.uniform(500, 15000), 2),
                    type        = "income",
                    category    = random.choice(CATEGORIES_INCOME),
                    date        = d,
                    description = f"Auto-generated income record",
                    created_by  = admin.id,
                ))
            else:
                records.append(FinancialRecord(
                    amount      = round(random.uniform(50, 5000), 2),
                    type        = "expense",
                    category    = random.choice(CATEGORIES_EXPENSE),
                    date        = d,
                    description = f"Auto-generated expense record",
                    created_by  = admin.id,
                ))

    db.bulk_save_objects(records)
    db.commit()
    print(f"✅ Seeded {len(records)} financial records for 90 days")
    db.close()

if __name__ == "__main__":
    seed()
