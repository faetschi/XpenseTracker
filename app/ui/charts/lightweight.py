"""Dependency-free charts rendered as one HTML string each.

Each chart is a single NiceGUI element (vs. hundreds of row/label elements or a 4.6 MB plotly.js
download), which keeps page builds and websocket payloads small on the Raspberry Pi. Interaction
(category toggling) runs in the browser via static/charts.js, so it costs the Pi nothing.
"""

from __future__ import annotations

from html import escape
from typing import Any, Callable, Optional, Sequence

from nicegui import ui

from app.ui.category_icons import category_style

MONTH_NAMES = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
WEEKDAY_NAMES = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']

Bar = tuple[float, str, str]  # (value, css class, tooltip)
Fmt = Callable[[Any], str]


def _trend_svg(values: Sequence[Optional[float]], peak: float, shared_scale: bool) -> str:
    points = [(i, v) for i, v in enumerate(values) if v is not None]
    if len(points) < 2:
        return ''
    if shared_scale:
        lo, hi = 0.0, peak
    else:
        lo = min(0.0, min(v for _, v in points))
        hi = max(v for _, v in points)
    span = (hi - lo) or 1
    n = len(values)
    coords = ' '.join(f'{(i + 0.5) / n * 100:.2f},{100 - (v - lo) / span * 100:.2f}' for i, v in points)
    return (
        '<svg class="xt-trend" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">'
        f'<polyline points="{coords}" vector-effect="non-scaling-stroke"></polyline></svg>'
    )


def _bars_html(columns: list[list[Bar]], labels: list[str], avg: Optional[tuple[float, str]] = None,
               trend: Optional[Sequence[Optional[float]]] = None, trend_shared_scale: bool = True) -> str:
    peak = max((value for col in columns for value, _, _ in col), default=0) or 1
    cols = []
    for col in columns:
        bars = ''.join(
            f'<div class="xt-bar {cls if value > 0 else "is-empty"}" style="height:{value / peak * 100:.2f}%" title="{escape(tip)}"></div>'
            for value, cls, tip in col
        )
        cols.append(f'<div class="xt-bar-col">{bars}</div>')
    avg_html = ''
    if avg and avg[0] > 0:
        avg_html = f'<div class="xt-avg" style="bottom:{avg[0] / peak * 100:.2f}%"><span>{escape(avg[1])}</span></div>'
    trend_html = _trend_svg(trend, peak, trend_shared_scale) if trend else ''
    axis = ''.join(f'<span>{escape(label)}</span>' for label in labels)
    return f'<div class="xt-chart"><div class="xt-bars">{"".join(cols)}{avg_html}{trend_html}</div><div class="xt-axis">{axis}</div></div>'


def _legend(*items: tuple[str, str], line: Optional[str] = None) -> str:
    dots = ''.join(f'<span class="flex items-center gap-1"><i class="xt-dot" style="background:{color}"></i>{escape(label)}</span>'
                   for label, color in items)
    if line:
        dots += f'<span class="flex items-center gap-1"><i class="xt-line-key"></i>{escape(line)}</span>'
    return f'<div class="flex flex-wrap gap-x-4 gap-y-1 mb-2 xt-caption">{dots}</div>'


def daily_bars_html(daily_data: list[dict], format_currency: Fmt, show_income: bool = False) -> str:
    last_day = len(daily_data)
    columns = []
    for d in daily_data:
        col = [(d['spent'], '', f"Day {d['day']}: {format_currency(d['spent'])}")]
        if show_income:
            col.append((d['income'], 'is-income', f"Day {d['day']} income: {format_currency(d['income'])}"))
        columns.append(col)
    labels = [str(d['day']) if d['day'] in (1, 5, 10, 15, 20, 25, last_day) else '' for d in daily_data]
    avg = sum(d['spent'] for d in daily_data) / (last_day or 1)
    return _bars_html(columns, labels, (avg, f'Ø {format_currency(avg)}'))


TREND_LABELS = {'avg3': 'Spending, 3-month average', 'cumulative': 'Savings, cumulative'}


def monthly_trend(monthly_data: list[dict], kind: str, last_month: int = 12) -> Optional[list[Optional[float]]]:
    """Trend values per month (None after last_month). avg3: rolling 3-month spending; cumulative: running balance."""
    if kind not in TREND_LABELS:
        return None
    values: list[Optional[float]] = []
    running = 0.0
    for i, m in enumerate(monthly_data):
        if m['month'] > last_month:
            values.append(None)
            continue
        if kind == 'avg3':
            window = [x['spent'] for x in monthly_data[max(0, i - 2):i + 1]]
            values.append(sum(window) / len(window))
        else:
            running += m['balance']
            values.append(running)
    return values


def monthly_bars_html(monthly_data: list[dict], format_currency: Fmt, trend_kind: str = 'off', last_month: int = 12) -> str:
    columns = []
    for m in monthly_data:
        name = MONTH_NAMES[m['month'] - 1]
        columns.append([
            (m['income'], 'is-income', f"{name} income: {format_currency(m['income'])}"),
            (m['spent'], '', f"{name} expenses: {format_currency(m['spent'])}"),
        ])
    trend = monthly_trend(monthly_data, trend_kind, last_month)
    legend = _legend(('Income', 'var(--xt-green)'), ('Expenses', 'var(--xt-red)'), line=TREND_LABELS.get(trend_kind) if trend else None)
    return legend + _bars_html(columns, [MONTH_NAMES[m['month'] - 1] for m in monthly_data],
                               trend=trend, trend_shared_scale=trend_kind == 'avg3')


def category_donut_html(by_category: dict[str, float], format_currency: Fmt, max_items: int = 8, currency: str = 'EUR',
                        target: str = 'expenses', target_label: str = 'Expenses') -> str:
    """target names the metric tile (.xt-<target>-value / -label) that charts.js keeps in sync with the selection."""
    items = sorted(by_category.items(), key=lambda kv: kv[1], reverse=True)
    top = items[:max_items]
    rest = sum(value for _, value in items[max_items:])
    if rest > 0:
        top.append(('Other', rest))
    total = sum(value for _, value in top) or 1

    segments, legend, offset = [], [], 0.0
    for i, (name, value) in enumerate(top):
        icon, color = ('more_horiz', '#8e8e93') if name == 'Other' else category_style(name)
        pct = value / total * 100
        gap = 0.8 if pct > 2 and len(top) > 1 else 0
        segments.append(
            f'<circle data-i="{i}" r="15.9155" cx="18" cy="18" fill="none" stroke="{color}" stroke-width="4.2" '
            f'stroke-dasharray="{pct - gap:.3f} {100 - pct + gap:.3f}" stroke-dashoffset="{-offset:.3f}" '
            f'onclick="xtDonut.toggleSegment(this)"><title>{escape(name)}</title></circle>'
        )
        offset += pct
        legend.append(
            f'<button type="button" class="xt-legend-row" data-i="{i}" data-v="{value:.2f}" aria-pressed="true" '
            f'onclick="xtDonut.toggle(this)"><i class="material-icons xt-cat-icon" style="background:{color}">{escape(icon)}</i>'
            f'<span class="name">{escape(name)}</span><span class="val">{escape(format_currency(value))}</span>'
            f'<span class="pct">{pct:.0f}%</span></button>'
        )
    return (
        f'<div class="xt-donut-wrap" data-cur="{escape(currency)}" data-target="{escape(target)}" data-label="{escape(target_label)}">'
        f'<div class="xt-donut"><svg viewBox="0 0 36 36" role="img" aria-label="{escape(target_label)} by category">'
        '<circle r="15.9155" cx="18" cy="18" fill="none" stroke="var(--xt-fill)" stroke-width="4.2"></circle>'
        f'{"".join(segments)}</svg>'
        f'<div class="xt-donut-center"><span class="xt-caption">Total</span><b class="xt-num">{escape(format_currency(total))}</b>'
        '<button type="button" class="xt-donut-reset" onclick="xtDonut.reset(this)">Show all</button></div></div>'
        f'<div class="xt-legend">{"".join(legend)}'
        '<div class="xt-caption xt-legend-hint">Tap a category to leave it out of the total.</div></div></div>'
    )


def ranked_list_html(rows: list[tuple[str, float, str]], format_currency: Fmt) -> str:
    """Label, value and a secondary caption per row, with a proportional bar behind each value."""
    peak = max((value for _, value, _ in rows), default=0) or 1
    items = ''.join(
        f'<div class="xt-rank-row"><div class="xt-rank-main"><span class="name">{escape(label)}</span>'
        f'<span class="xt-caption">{escape(sub)}</span></div>'
        f'<div class="xt-rank-val"><b class="xt-num">{escape(format_currency(value))}</b>'
        f'<i class="xt-rank-bar" style="width:{value / peak * 100:.1f}%"></i></div></div>'
        for label, value, sub in rows
    )
    return f'<div class="xt-rank">{items}</div>'


def weekday_bars_html(averages: list[float], format_currency: Fmt) -> str:
    columns = [[(value, '', f'{WEEKDAY_NAMES[i]}: {format_currency(value)} on average')] for i, value in enumerate(averages)]
    return _bars_html(columns, WEEKDAY_NAMES)


def forecast_html(spent: float, projected: float, previous: float, format_currency: Fmt, complete: bool, previous_label: str) -> str:
    scale = max(projected, previous, spent) or 1
    diff = projected - previous
    if previous > 0:
        tone = 'xt-neg' if diff > 0 else 'xt-pos'
        verdict = f'{abs(diff) / previous * 100:.0f}% {"more" if diff > 0 else "less"} than {previous_label}'
    else:
        tone, verdict = '', f'No data for {previous_label}'
    headline = 'Final' if complete else 'Projected'
    return (
        '<div class="xt-forecast">'
        f'<div class="xt-caption">{headline}</div><div class="xt-metric-value">{escape(format_currency(projected))}</div>'
        f'<div class="xt-caption {tone}">{escape(verdict)}</div>'
        '<div class="xt-meter">'
        f'<i class="xt-meter-fill" style="width:{spent / scale * 100:.1f}%"></i>'
        f'<i class="xt-meter-proj" style="width:{projected / scale * 100:.1f}%"></i>'
        f'<i class="xt-meter-mark" style="left:{previous / scale * 100:.1f}%" title="{escape(previous_label)}"></i></div>'
        f'<div class="flex justify-between xt-caption"><span>Spent {escape(format_currency(spent))}</span>'
        f'<span>{escape(previous_label.capitalize())} {escape(format_currency(previous))}</span></div></div>'
    )


def compare_html(current: dict[str, float], previous: dict[str, float], format_currency: Fmt, previous_label: str, limit: int = 4) -> str:
    total_now, total_before = sum(current.values()), sum(previous.values())
    changes = sorted(
        ((cat, current.get(cat, 0.0) - previous.get(cat, 0.0)) for cat in set(current) | set(previous)),
        key=lambda kv: abs(kv[1]), reverse=True,
    )[:limit]

    def signed(delta: float) -> str:
        return ('+' if delta > 0 else '−') + format_currency(abs(delta))

    total_delta = total_now - total_before
    head_tone = 'xt-neg' if total_delta > 0 else 'xt-pos'
    head = (f'<div class="xt-caption">Total vs. {escape(previous_label)}</div>'
            f'<div class="xt-metric-value {head_tone}">{escape(signed(total_delta))}</div>')
    rows = ''.join(
        f'<div class="xt-legend-row is-static"><span class="name">{escape(cat)}</span>'
        f'<span class="val {"xt-neg" if delta > 0 else "xt-pos"}">{escape(signed(delta))}</span></div>'
        for cat, delta in changes if abs(delta) >= 0.005
    )
    return f'<div class="flex flex-col gap-3">{head}<div class="xt-legend">{rows}</div></div>'


def render_html(content: str) -> None:
    # Content is built from escaped values above, so sanitizing again is unnecessary.
    ui.html(content, sanitize=False).classes('w-full')
