"""Live accuracy checks against the configured AI provider (paid API, a few cents per run).

Skipped unless RUN_LIVE_AI=1:  $env:RUN_LIVE_AI=1; python -m pytest -s tests/test_ai_live.py
"""

import os
from datetime import date
from decimal import Decimal

import pytest

from app.core.config import settings
from app.utils.bank_csv import BankCsvEntry

pytestmark = pytest.mark.skipif(os.environ.get("RUN_LIVE_AI") != "1", reason="set RUN_LIVE_AI=1 to call the real AI provider")

RECEIPTS_DIR = os.path.join(os.path.dirname(__file__), "test_receipts")

# Ground truth read off the receipt images.
RECEIPTS = [
    ("billa_1.jpeg", "billa", date(2025, 12, 6), Decimal("20.13")),
    ("hofer_1.jpeg", "hofer", date(2025, 12, 9), Decimal("37.54")),
    ("lidl_1.jpeg", "lidl", date(2025, 11, 18), Decimal("8.74")),
    ("spar_1.jpeg", "spar", date(2025, 9, 26), Decimal("7.45")),
]

# Unambiguous merchants with the category a person would pick; tuples allow equally valid answers.
BANK_ROWS = [
    ("BILLA DANKT 1234 WIEN", "expense", ("Lebensmittel",)),
    ("HOFER DANKT 0815", "expense", ("Lebensmittel",)),
    ("SPAR DANKT 5678", "expense", ("Lebensmittel",)),
    ("WIENER LINIEN TICKET", "expense", ("Transport",)),
    ("OEBB TICKET ONLINE", "expense", ("Transport", "Reisen")),
    ("NETFLIX.COM", "expense", ("Unterhaltung",)),
    ("SPOTIFY AB", "expense", ("Unterhaltung",)),
    ("APOTHEKE ZUM ENGEL", "expense", ("Gesundheit",)),
    ("PIZZERIA DA MARIO", "expense", ("Restaurant",)),
    ("ZALANDO SE", "expense", ("Shopping",)),
    ("A1 TELEKOM AUSTRIA", "expense", ("Rechnungen/Fixkosten",)),
    ("GEHALT ACME GMBH", "income", ("Gehalt",)),
]


@pytest.fixture(autouse=True)
def needs_provider(monkeypatch):
    if settings.AI_PROVIDER == "testing":
        pytest.skip("AI_PROVIDER is 'testing'; configure openai or gemini")
    if os.environ.get("LIVE_AI_MODEL"):  # compare models without touching user_settings.json
        monkeypatch.setattr(settings, "OPENAI_MODEL", os.environ["LIVE_AI_MODEL"])
        monkeypatch.setattr(settings, "GEMINI_MODEL", os.environ["LIVE_AI_MODEL"])


@pytest.mark.parametrize("filename,shop,expected_date,expected_total", RECEIPTS)
def test_receipt_scan_reads_shop_date_and_total(filename, shop, expected_date, expected_total):
    from app.services.llm_factory import LLMFactory

    result = LLMFactory.get_scanner().scan_receipt(os.path.join(RECEIPTS_DIR, filename))
    print(f"{filename}: {result.description} | {result.date} | {result.amount} {result.currency} | {result.category}")

    assert shop in (result.description or "").lower()
    assert result.date == expected_date
    assert Decimal(str(result.amount)).quantize(Decimal("0.01")) == expected_total
    assert result.category == "Lebensmittel"


def test_bank_mapping_categorises_clear_merchants():
    from app.services.bank_ai_service import map_bank_categories

    entries = [BankCsvEntry(date=date(2026, 11, 1 + i), description=desc, amount=Decimal("9.99"), currency="EUR",
                            entry_type=etype, category="Sonstiges") for i, (desc, etype, _) in enumerate(BANK_ROWS)]
    mapping = map_bank_categories(entries)

    wrong = [(desc, mapping[i], ok) for i, (desc, _, ok) in enumerate(BANK_ROWS, start=1) if mapping[i] not in ok]
    for desc, got, ok in wrong:
        print(f"  {desc}: got {got!r}, expected one of {ok}")
    print(f"bank mapping: {len(BANK_ROWS) - len(wrong)}/{len(BANK_ROWS)} correct")
    assert not wrong
