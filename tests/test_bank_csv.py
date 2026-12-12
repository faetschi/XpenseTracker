from datetime import date
from decimal import Decimal

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.database import Base
from app.db.models import Expense
from app.utils.bank_csv import mark_duplicates, parse_easybank_csv


def test_kontotransfer_is_imported_as_transfer():
    content = (
        "1;Kontotransfer;25.10.2026;unused;-25,00;EUR\n"
    ).encode("utf-8")

    entries, errors, transfer_count = parse_easybank_csv(content)

    assert errors == []
    assert transfer_count == 1
    assert len(entries) == 1
    assert entries[0].entry_type == "transfer"
    assert entries[0].category == "Transfer"


def test_identical_csv_rows_only_skip_as_many_as_exist_in_db():
    content = (
        "1;BILLA DANKT;03.11.2026;unused;-12,5;EUR\n"
        "2;BILLA DANKT;03.11.2026;unused;-12,5;EUR\n"
        "3;SPAR;04.11.2026;unused;-7,00;EUR\n"
    ).encode("utf-8")
    entries, errors, _ = parse_easybank_csv(content)
    assert errors == []

    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine)() as db:
        db.add(Expense(date=date(2026, 11, 3), type="expense", category="Lebensmittel", description="BILLA DANKT",
                       amount=Decimal("12.50"), amount_eur=Decimal("12.50"), currency="EUR"))
        db.commit()
        existing = db.query(Expense.date, Expense.description, Expense.amount, Expense.type, Expense.currency).all()

    flags = mark_duplicates(entries, existing)

    assert flags == [True, False, False]
    assert [e.description for e, dup in zip(entries, flags) if not dup] == ["BILLA DANKT", "SPAR"]
