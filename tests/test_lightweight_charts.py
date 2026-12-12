import re

from app.ui.charts.lightweight import category_donut_html, daily_bars_html, monthly_bars_html
from app.utils.formatting import format_currency


def test_donut_groups_tail_into_other_and_escapes_names():
    by_category = {f'Cat{i}': float(10 - i) for i in range(8)}
    by_category['<b>x</b>'] = 0.5
    html = category_donut_html(by_category, format_currency, max_items=6)

    assert html.count('class="xt-legend-row"') == 7
    assert 'Other' in html
    assert '<b>x</b>' not in html
    pcts = [int(p) for p in re.findall(r'<span class="pct">(\d+)%</span>', html)]
    assert 98 <= sum(pcts) <= 102


def test_daily_bars_one_column_per_day_with_peak_at_full_height():
    daily = [{'day': d, 'spent': 0.0, 'income': 0.0} for d in range(1, 31)]
    daily[4]['spent'] = 50.0
    daily[9]['spent'] = 100.0
    html = daily_bars_html(daily, format_currency)

    assert html.count('class="xt-bar-col"') == 30
    assert 'height:100.00%' in html
    assert 'height:50.00%' in html
    assert '<span>30</span>' in html and '<span>2</span>' not in html


def test_daily_bars_with_income_adds_income_bars():
    daily = [{'day': 1, 'spent': 10.0, 'income': 20.0}, {'day': 2, 'spent': 0.0, 'income': 0.0}]
    assert daily_bars_html(daily, format_currency, show_income=True).count('is-income') == 1


def test_monthly_bars_twelve_months_two_series():
    monthly = [{'month': m, 'income': 100.0, 'spent': 50.0, 'balance': 50.0} for m in range(1, 13)]
    html = monthly_bars_html(monthly, format_currency)

    assert html.count('class="xt-bar-col"') == 12
    assert html.count('xt-bar is-income') == 12
