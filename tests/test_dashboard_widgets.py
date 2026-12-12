from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.database import Base
from app.db.models import Expense
from app.services.expense_service import ExpenseService
from app.ui.charts.lightweight import category_donut_html, compare_html, monthly_bars_html, monthly_trend
from app.core.config import settings
from app.ui.category_icons import category_style
from app.ui.dashboard_widgets import WIDGETS, Period, card_widths, resolve_layout
from app.utils.formatting import format_currency


def test_layout_keeps_saved_order_drops_unknown_and_appends_new_widgets_with_defaults():
    layout = resolve_layout([{'id': 'recent', 'on': True}, {'id': 'gone', 'on': True}, {'id': 'metrics', 'on': False},
                             {'id': 'recent', 'on': False}])

    assert layout[:2] == [('recent', True), ('metrics', False)]
    assert [wid for wid, _ in layout] == ['recent', 'metrics'] + [w for w in WIDGETS if w not in ('recent', 'metrics')]
    assert dict(layout)['forecast'] is False


def test_unpaired_half_width_cards_stretch_so_the_grid_has_no_gaps():
    month, year = Period(2026, 12), Period(2026)
    # month view: category + daily pair up; forecast alone before recent stretches
    assert card_widths(['metrics', 'category', 'spending', 'forecast', 'recent'], month) == [True, False, False, True, True]
    # year view: the monthly chart is wide, so category would sit alone next to a gap
    assert card_widths(['metrics', 'category', 'spending', 'recent'], year) == [True, True, True, True]
    assert card_widths(['compare', 'merchants', 'weekday'], month) == [False, False, True]


def test_category_style_prefers_user_setting_then_default_then_stable_fallback(monkeypatch):
    monkeypatch.setattr(settings, 'CATEGORY_STYLES', {'Transport': {'icon': 'train', 'color': '#123456'}})

    assert category_style('Transport') == ('train', '#123456')
    assert category_style('Lebensmittel') == ('shopping_cart', '#34c759')
    icon, color = category_style('Brand new')
    assert icon == 'label' and color == category_style('Brand new')[1]


def test_period_previous_wraps_and_counts_elapsed_days():
    assert Period(2026, 1).previous() == Period(2025, 12)
    assert Period(2026).previous() == Period(2025)
    december = Period(2026, 12)
    assert december.elapsed_days(date(2026, 12, 12)) == 12
    assert december.elapsed_days(date(2027, 3, 1)) == 31
    assert december.elapsed_days(date(2026, 11, 30)) == 0
    # 1-12 Dec 2026 runs Tuesday..Saturday of the next week: Tue-Sat twice, Sun and Mon once.
    assert december.weekday_counts(date(2026, 12, 12)) == [1, 2, 2, 2, 2, 2, 1]


def test_trend_rolling_average_and_cumulative_stop_after_last_month():
    monthly = [{'month': m, 'income': 1000.0, 'spent': 100.0 * m, 'balance': 1000.0 - 100.0 * m} for m in range(1, 13)]

    avg = monthly_trend(monthly, 'avg3', last_month=4)
    assert avg[:4] == [100.0, 150.0, 200.0, 300.0]
    assert avg[4:] == [None] * 8
    assert monthly_trend(monthly, 'cumulative', last_month=2) == [900.0, 1700.0] + [None] * 10
    assert monthly_trend(monthly, 'off') is None
    assert '<polyline' in monthly_bars_html(monthly, format_currency, 'avg3', 4)
    assert '<polyline' not in monthly_bars_html(monthly, format_currency, 'off', 4)


def test_donut_is_interactive_and_carries_values_for_the_browser():
    html = category_donut_html({'Miete': 890.0, 'Kino': 12.5}, format_currency)

    assert html.count('onclick="xtDonut.toggle(this)"') == 2
    assert 'data-v="890.00"' in html and 'data-cur="EUR"' in html


def test_compare_shows_increase_as_negative_tone():
    html = compare_html({'Miete': 900.0, 'Kino': 10.0}, {'Miete': 900.0, 'Kino': 40.0, 'Reisen': 200.0}, format_currency, 'last month')

    assert '−230.00 EUR' in html  # total went down
    assert 'Reisen' in html and 'xt-pos' in html


@pytest.fixture
def db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine)() as session:
        for day, desc, category, amount in [
            (date(2026, 12, 7), 'BILLA', 'Lebensmittel', '10'),   # Monday
            (date(2026, 12, 14), 'BILLA', 'Lebensmittel', '30'),  # Monday
            (date(2026, 12, 13), '', 'Kino', '12'),               # Sunday, no description
            (date(2026, 11, 30), 'SPAR', 'Lebensmittel', '99'),   # other month
        ]:
            session.add(Expense(date=day, type='expense', category=category, description=desc,
                                amount=Decimal(amount), amount_eur=Decimal(amount)))
        session.add(Expense(date=date(2026, 12, 1), type='income', category='Gehalt', description='Gehalt',
                            amount=Decimal('3000'), amount_eur=Decimal('3000')))
        session.commit()
        yield session


def test_top_descriptions_group_by_description_and_fall_back_to_category(db):
    assert ExpenseService.get_top_descriptions(db, 2026, 12) == [('BILLA', 40.0, 2), ('Kino', 12.0, 1)]


def test_income_breakdown_and_donut_drive_the_income_tile(db):
    income = ExpenseService.get_category_breakdown(db, 2026, 12, expense_type='income')
    assert income == {'Gehalt': 3000.0}
    html = category_donut_html(income, format_currency, target='income', target_label='Income')
    assert 'data-target="income"' in html and 'data-label="Income"' in html


def test_weekday_totals_are_monday_first_and_expenses_only(db):
    assert ExpenseService.get_weekday_totals(db, 2026, 12) == [40.0, 0.0, 0.0, 0.0, 0.0, 0.0, 12.0]
