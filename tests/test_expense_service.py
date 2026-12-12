from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.database import Base
from app.db.models import Expense
from app.services.expense_service import ExpenseService


@pytest.fixture
def db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine)() as session:
        rows = [
            (date(2024, 11, 30), "expense", "Lebensmittel", "10.00"),
            (date(2024, 12, 1), "expense", "Lebensmittel", "20.00"),
            (date(2024, 12, 31), "expense", "Miete", "500.00"),
            (date(2024, 12, 31), "income", "Gehalt", "3000.00"),
            (date(2025, 1, 1), "expense", "Restaurant", "40.00"),
            (date(2025, 1, 31), "income", "Gehalt", "3100.00"),
        ]
        for day, etype, category, amount in rows:
            session.add(Expense(date=day, type=etype, category=category, description="",
                                amount=Decimal(amount), amount_eur=Decimal(amount)))
        session.commit()
        yield session


def test_summary_respects_month_boundaries(db):
    dec = ExpenseService.get_summary(db, year=2024, month=12)
    assert (float(dec["total_spent"]), float(dec["total_income"])) == (520.0, 3000.0)

    jan = ExpenseService.get_summary(db, year=2025, month=1)
    assert (float(jan["total_spent"]), float(jan["total_income"])) == (40.0, 3100.0)

    year_2024 = ExpenseService.get_summary(db, year=2024)
    assert float(year_2024["total_spent"]) == 530.0


def test_category_breakdown_for_december(db):
    assert ExpenseService.get_category_breakdown(db, year=2024, month=12) == {"Lebensmittel": 20.0, "Miete": 500.0}


def test_monthly_breakdown_stays_within_year(db):
    months = ExpenseService.get_monthly_breakdown(db, year=2024)
    assert months[10] == {"month": 11, "income": 0.0, "spent": 10.0, "balance": -10.0}
    assert months[11] == {"month": 12, "income": 3000.0, "spent": 520.0, "balance": 2480.0}
    assert sum(m["spent"] for m in months) == 530.0


def test_daily_breakdown_for_december(db):
    days = ExpenseService.get_daily_breakdown(db, year=2024, month=12)
    assert len(days) == 31
    assert days[0]["spent"] == 20.0
    assert days[30] == {"day": 31, "income": 3000.0, "spent": 500.0, "balance": 2500.0}
    assert sum(d["spent"] for d in days) == 520.0


def test_filtered_list_and_count_agree(db):
    kwargs = dict(start_date=date(2024, 12, 1), end_date=date(2024, 12, 31), expense_type="expense")
    assert ExpenseService.count_expenses_filtered(db, **kwargs) == 2
    assert [e.amount for e in ExpenseService.get_expenses_filtered(db, **kwargs)] == [Decimal("500.00"), Decimal("20.00")]
    assert ExpenseService.count_expenses_filtered(db, search="miete") == 1
