"""Dependency-free charts rendered as one HTML string each.

Each chart is a single NiceGUI element (vs. hundreds of row/label elements or a 4.6 MB plotly.js
download), which keeps page builds and websocket payloads small on the Raspberry Pi.
"""

from __future__ import annotations

from html import escape
from typing import Any, Callable, Optional

from nicegui import ui

from app.ui.layout import PALETTE

MONTH_NAMES = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

Bar = tuple[float, str, str]  # (value, css class, tooltip)


def _bars_html(columns: list[list[Bar]], labels: list[str], avg: Optional[tuple[float, str]] = None) -> str:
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
    axis = ''.join(f'<span>{escape(label)}</span>' for label in labels)
    return f'<div class="xt-chart"><div class="xt-bars">{"".join(cols)}{avg_html}</div><div class="xt-axis">{axis}</div></div>'


def daily_bars_html(daily_data: list[dict], format_currency: Callable[[Any], str], show_income: bool = False) -> str:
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


def monthly_bars_html(monthly_data: list[dict], format_currency: Callable[[Any], str]) -> str:
    columns = []
    for m in monthly_data:
        name = MONTH_NAMES[m['month'] - 1]
        columns.append([
            (m['income'], 'is-income', f"{name} income: {format_currency(m['income'])}"),
            (m['spent'], '', f"{name} expenses: {format_currency(m['spent'])}"),
        ])
    legend = (
        '<div class="flex gap-4 mb-2 xt-caption">'
        f'<span class="flex items-center gap-1"><i class="xt-dot" style="background:var(--xt-green)"></i>Income</span>'
        f'<span class="flex items-center gap-1"><i class="xt-dot" style="background:var(--xt-red)"></i>Expenses</span>'
        '</div>'
    )
    return legend + _bars_html(columns, [MONTH_NAMES[m['month'] - 1] for m in monthly_data])


def category_donut_html(by_category: dict[str, float], format_currency: Callable[[Any], str], max_items: int = 6) -> str:
    items = sorted(by_category.items(), key=lambda kv: kv[1], reverse=True)
    top = items[:max_items]
    rest = sum(value for _, value in items[max_items:])
    if rest > 0:
        top.append(('Other', rest))
    total = sum(value for _, value in top) or 1

    segments, legend, offset = [], [], 0.0
    for i, (name, value) in enumerate(top):
        color = PALETTE[i % len(PALETTE)] if name != 'Other' else '#8e8e93'
        pct = value / total * 100
        gap = 0.8 if pct > 2 and len(top) > 1 else 0
        segments.append(
            f'<circle r="15.9155" cx="18" cy="18" fill="none" stroke="{color}" stroke-width="4.2" '
            f'stroke-dasharray="{pct - gap:.3f} {100 - pct + gap:.3f}" stroke-dashoffset="{-offset:.3f}"></circle>'
        )
        offset += pct
        legend.append(
            f'<div class="xt-legend-row"><i class="xt-dot" style="background:{color}"></i>'
            f'<span class="name">{escape(name)}</span><span class="val">{escape(format_currency(value))}</span>'
            f'<span class="pct">{pct:.0f}%</span></div>'
        )
    return (
        '<div class="xt-donut-wrap">'
        '<div class="xt-donut"><svg viewBox="0 0 36 36" aria-hidden="true">'
        '<circle r="15.9155" cx="18" cy="18" fill="none" stroke="var(--xt-fill)" stroke-width="4.2"></circle>'
        f'{"".join(segments)}</svg>'
        f'<div class="xt-donut-center"><span class="xt-caption">Total</span><b class="xt-num">{escape(format_currency(total))}</b></div></div>'
        f'<div class="xt-legend">{"".join(legend)}</div></div>'
    )


def render_html(content: str) -> None:
    # Content is built from escaped values above, so sanitizing again is unnecessary.
    ui.html(content, sanitize=False).classes('w-full')
