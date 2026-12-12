from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.core.config import settings
from app.services import bank_ai_service
from app.utils.bank_csv import BankCsvEntry


def fake_client(content: str, finish_reason: str = "stop"):
    def create(**kwargs):
        assert kwargs["response_format"] == {"type": "json_object"}
        message = SimpleNamespace(content=content)
        return SimpleNamespace(choices=[SimpleNamespace(message=message, finish_reason=finish_reason)])
    return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))


def test_truncated_reply_raises_clear_error():
    with pytest.raises(ValueError, match="cut off"):
        bank_ai_service._call_openai(fake_client('{"mappings":[{"id":1,"cat', finish_reason="length"), [])


def test_object_and_legacy_array_replies_both_parse():
    assert bank_ai_service._call_openai(fake_client('{"mappings":[{"id":1,"category":"Lebensmittel"}]}'), []) == [
        {"id": 1, "category": "Lebensmittel"}]
    assert bank_ai_service._parse_ai_json('```json\n[{"id":2,"category":"Transport"}]\n```') == [{"id": 2, "category": "Transport"}]


def test_out_of_range_ids_do_not_remap_other_rows(monkeypatch):
    entries = [BankCsvEntry(date=date(2026, 11, d), description=desc, amount=Decimal("5"), currency="EUR",
                            entry_type="expense", category="Sonstiges")
               for d, desc in ((1, "BILLA"), (2, "OEBB"))]
    monkeypatch.setattr(settings, "AI_PROVIDER", "openai")
    monkeypatch.setattr(settings, "OPENAI_API_KEY", "sk-test")
    monkeypatch.setattr(settings, "BANK_RECURRING_MAPPINGS", [])
    monkeypatch.setattr(bank_ai_service, "_call_openai", lambda client, payload: [
        {"id": 1, "category": "Lebensmittel"}, {"id": 0, "category": "Transport"}, {"id": 9, "category": "Transport"}])

    mapping = bank_ai_service.map_bank_categories(entries)

    assert mapping[1] == "Lebensmittel"
    assert mapping[2] == bank_ai_service._default_category("expense")
