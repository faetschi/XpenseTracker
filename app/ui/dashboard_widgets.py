"""Dashboard widgets: a registry of independently orderable cards that share one period and one data loader."""

from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date
from typing import Any, Callable, NamedTuple, Optional

from nicegui import ui

from app.core.config import settings, save_user_settings
from app.services.expense_service import ExpenseService
from app.ui import charts
from app.ui.layout import transaction_row
from app.utils.formatting import format_currency

MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']


@dataclass(frozen=True)
class Period:
    year: int
    month: Optional[int] = None  # None = whole year

    @property
    def start(self) -> date:
        return date(self.year, self.month or 1, 1)

    @property
    def days(self) -> int:
        return calendar.monthrange(self.year, self.month)[1] if self.month else (366 if calendar.isleap(self.year) else 365)

    @property
    def previous_label(self) -> str:
        return 'last month' if self.month else 'last year'

    def previous(self) -> Period:
        if not self.month:
            return Period(self.year - 1)
        return Period(self.year - 1, 12) if self.month == 1 else Period(self.year, self.month - 1)

    def elapsed_days(self, today: date) -> int:
        """Days of this period up to and including today (0 for future periods, all days for past ones)."""
        if today < self.start:
            return 0
        return min((today - self.start).days + 1, self.days)

    def weekday_counts(self, today: date) -> list[int]:
        """How often each weekday (Monday first) occurs in the elapsed part of the period."""
        counts = [0] * 7
        first = self.start.weekday()
        for offset in range(self.elapsed_days(today)):
            counts[(first + offset) % 7] += 1
        return counts


@dataclass
class WidgetContext:
    period: Period
    summary: dict
    load: Callable[[tuple, Callable[[Any], Any]], Any]
    today: date
    refresh: Callable[[], None]
    expenses_label: Optional[ui.label] = None
    income_label: Optional[ui.label] = None
    wide: bool = False  # set per widget by the layout pass


class Widget(NamedTuple):
    title: str
    default_on: bool
    render: Callable[[WidgetContext], None]
    wide: Callable[[Period], bool] = lambda period: False


def _card(title: str, wide: bool = False):
    card = ui.card().classes('w-full p-5 gap-3 min-w-0' + (' xt-span-2' if wide else ''))
    with card:
        header = ui.row().classes('w-full items-center justify-between no-wrap gap-2')
        with header:
            ui.label(title).classes('xt-section-title')
        body = ui.column().classes('w-full gap-2')
    return header, body


def _empty(text: str) -> None:
    ui.label(text).classes('xt-caption')


def _category(ctx: WidgetContext, period: Optional[Period] = None, expense_type: str = 'expense') -> dict[str, float]:
    p = period or ctx.period
    return ctx.load((p, 'category', expense_type),
                    lambda db: ExpenseService.get_category_breakdown(db, year=p.year, month=p.month, expense_type=expense_type))


# --- widgets ---------------------------------------------------------------------------------------------

def render_metrics(ctx: WidgetContext) -> None:
    s = ctx.summary
    balance = s['balance']
    rate = (balance / s['total_income']) * 100 if s['total_income'] > 0 else 0
    with ui.element('div').classes('xt-metrics xt-span-2 xt-fade-in'):
        for key, label, value, tone in (
            ('income', 'Income', format_currency(s['total_income']), 'xt-pos'),
            ('expenses', 'Expenses', format_currency(s['total_spent']), 'xt-neg'),
            ('left', 'Left over', format_currency(balance), 'xt-pos' if balance >= 0 else 'xt-neg'),
            ('rate', 'Savings rate', f'{rate:.1f}%', 'xt-pos' if rate > 1 else ('xt-neg' if rate < -1 else '')),
        ):
            with ui.element('div').classes('xt-metric'):
                label_el = ui.label(label).classes('xt-metric-label')
                value_el = ui.label(value).classes(f'xt-metric-value {tone}')
                if key in ('expenses', 'income'):
                    # Hooks for static/charts.js, which updates them when categories are toggled.
                    label_el.classes(f'xt-{key}-label')
                    value_el.classes(f'xt-{key}-value')
                    setattr(ctx, f'{key}_label', value_el)


def _render_category_card(ctx: WidgetContext, title: str, expense_type: str, target: str, target_label: str) -> None:
    if not settings.ENABLE_CHARTS:
        return
    _, body = _card(title, ctx.wide)
    by_category = _category(ctx, expense_type=expense_type)
    tile = ctx.income_label if expense_type == 'income' else ctx.expenses_label
    with body:
        if not by_category:
            _empty(f'No {target_label.lower()} in this period.')
        elif settings.LIGHTWEIGHT_CHARTS:
            charts.render_html(charts.category_donut_html(by_category, format_currency, currency=settings.DEFAULT_CURRENCY,
                                                          target=target, target_label=target_label))
        else:
            charts.render_expenses_by_category_pie(by_category=by_category, expenses_label=tile, format_currency=format_currency)


def render_category(ctx: WidgetContext) -> None:
    _render_category_card(ctx, 'Spending by category', 'expense', 'expenses', 'Expenses')


def render_income_category(ctx: WidgetContext) -> None:
    _render_category_card(ctx, 'Income by category', 'income', 'income', 'Income')


def render_spending(ctx: WidgetContext) -> None:
    if not settings.ENABLE_CHARTS:
        return
    p = ctx.period
    if p.month:
        _render_daily(ctx)
        return

    header, body = _card('Income vs. expenses', wide=True)
    monthly = ctx.load((p, 'monthly'), lambda db: ExpenseService.get_monthly_breakdown(db, year=p.year))
    if settings.LIGHTWEIGHT_CHARTS:
        with header:
            trend_options = {'off': 'No trend', **charts.TREND_LABELS}
            trend = ui.select(trend_options, value=settings.DASHBOARD_TREND if settings.DASHBOARD_TREND in trend_options else 'avg3') \
                .props('dense options-dense borderless behavior="menu" aria-label="Trend line"').classes('xt-caption')

    last_month = ctx.today.month if p.year == ctx.today.year else (12 if p.year < ctx.today.year else 0)

    def draw():
        body.clear()
        with body:
            if not any(m['spent'] > 0 or m['income'] > 0 for m in monthly):
                _empty('No data for this year.')
            elif settings.LIGHTWEIGHT_CHARTS:
                charts.render_html(charts.monthly_bars_html(monthly, format_currency, trend.value, last_month))
            else:
                charts.render_monthly_bar_chart(monthly_data=monthly, format_currency=format_currency)

    if settings.LIGHTWEIGHT_CHARTS:
        def on_trend(e):
            settings.DASHBOARD_TREND = e.value
            save_user_settings({'DASHBOARD_TREND': e.value})
            draw()
        trend.on_value_change(on_trend)
    draw()


def _render_daily(ctx: WidgetContext) -> None:
    p = ctx.period
    header, body = _card('Daily spending', ctx.wide)
    with header:
        income_toggle = ui.switch('Income').props('dense')
    daily = ctx.load((p, 'daily'), lambda db: ExpenseService.get_daily_breakdown(db, year=p.year, month=p.month))

    def draw(show_income: bool):
        body.clear()
        with body:
            if not any(d['spent'] > 0 for d in daily):
                _empty('No expenses this month.')
            elif settings.LIGHTWEIGHT_CHARTS:
                charts.render_html(charts.daily_bars_html(daily, format_currency, show_income))
            else:
                charts.render_daily_bar_chart(daily_data=daily, format_currency=format_currency, show_income=show_income)

    income_toggle.on_value_change(lambda e: draw(e.value))
    draw(False)


def render_recent(ctx: WidgetContext) -> None:
    recent = ctx.load(('recent',), lambda db: ExpenseService.get_expenses(db, limit=5))
    with ui.card().classes('w-full p-5 gap-2 xt-span-2'):
        with ui.row().classes('w-full items-center justify-between'):
            ui.label('Recent').classes('xt-section-title')
            ui.link('See all', '/history').classes('text-blue-600 no-underline text-sm font-medium')
        if recent:
            with ui.element('div').classes('xt-list'):
                for expense in recent:
                    transaction_row(expense)
        else:
            _empty('No transactions yet.')


def render_forecast(ctx: WidgetContext) -> None:
    p = ctx.period
    elapsed = p.elapsed_days(ctx.today)
    if elapsed == 0:
        return
    prev = p.previous()
    prev_summary = ctx.load((prev, 'summary'), lambda db: ExpenseService.get_summary(db, year=prev.year, month=prev.month))
    spent = float(ctx.summary['total_spent'])
    complete = elapsed >= p.days
    projected = spent if complete else spent / elapsed * p.days
    _, body = _card('Month-end forecast' if p.month else 'Year-end forecast', ctx.wide)
    with body:
        charts.render_html(charts.forecast_html(spent, projected, float(prev_summary['total_spent']), format_currency, complete, p.previous_label))


def render_compare(ctx: WidgetContext) -> None:
    p = ctx.period
    prev = p.previous()
    current, previous = _category(ctx), _category(ctx, prev)
    _, body = _card(f'Compared with {p.previous_label}', ctx.wide)
    with body:
        if not current and not previous:
            _empty('No expenses in either period.')
        else:
            charts.render_html(charts.compare_html(current, previous, format_currency, p.previous_label))


def render_merchants(ctx: WidgetContext) -> None:
    p = ctx.period
    top = ctx.load((p, 'merchants'), lambda db: ExpenseService.get_top_descriptions(db, year=p.year, month=p.month))
    _, body = _card('Top places', ctx.wide)
    with body:
        if not top:
            _empty('No expenses in this period.')
        else:
            rows = [(name, total, f'{count} payment' + ('' if count == 1 else 's')) for name, total, count in top]
            charts.render_html(charts.ranked_list_html(rows, format_currency))


def render_weekday(ctx: WidgetContext) -> None:
    if not settings.ENABLE_CHARTS:
        return
    p = ctx.period
    totals = ctx.load((p, 'weekday'), lambda db: ExpenseService.get_weekday_totals(db, year=p.year, month=p.month))
    counts = p.weekday_counts(ctx.today)
    averages = [total / count if count else 0.0 for total, count in zip(totals, counts)]
    _, body = _card('Spending by weekday', ctx.wide)
    with body:
        if not any(averages):
            _empty('No expenses in this period.')
        else:
            ui.label('Average per day').classes('xt-caption -mt-2')
            charts.render_html(charts.weekday_bars_html(averages, format_currency))


WIDGETS: dict[str, Widget] = {
    'metrics': Widget('Totals', True, render_metrics, lambda period: True),
    'category': Widget('Spending by category', True, render_category),
    'income_category': Widget('Income by category', True, render_income_category),
    'spending': Widget('Daily / monthly spending', True, render_spending, lambda period: period.month is None),
    'recent': Widget('Recent transactions', True, render_recent, lambda period: True),
    'forecast': Widget('Forecast', False, render_forecast),
    'compare': Widget('Compared with last period', False, render_compare),
    'merchants': Widget('Top places', False, render_merchants),
    'weekday': Widget('Spending by weekday', False, render_weekday),
}


def resolve_layout(saved: list) -> list[tuple[str, bool]]:
    """Saved order and on/off state, ignoring unknown ids; widgets added later are appended with their defaults."""
    layout: list[tuple[str, bool]] = []
    for item in saved or []:
        if isinstance(item, dict) and item.get('id') in WIDGETS and all(item['id'] != wid for wid, _ in layout):
            layout.append((item['id'], bool(item.get('on', True))))
    known = {wid for wid, _ in layout}
    layout += [(wid, widget.default_on) for wid, widget in WIDGETS.items() if wid not in known]
    return layout


def card_widths(widget_ids: list[str], period: Period) -> list[bool]:
    """Full-width flag per widget: wide widgets stay wide; half-width ones pair up in order, and one left without a
    half-width neighbour stretches so the two-column grid never shows a gap."""
    wide = [WIDGETS[wid].wide(period) for wid in widget_ids]
    result, i = list(wide), 0
    while i < len(wide):
        if wide[i]:
            i += 1
        elif i + 1 < len(wide) and not wide[i + 1]:
            i += 2
        else:
            result[i] = True
            i += 1
    return result
