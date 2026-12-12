from __future__ import annotations

from typing import Any, Callable

from nicegui import ui

from app.ui.category_icons import category_style

from .plotly_utils import js_emit_visible_legend_labels, with_static_config


def render_expenses_by_category_pie(
    *,
    by_category: dict[str, float] | None,
    expenses_label: ui.label | None,
    format_currency: Callable[[Any], str],
) -> None:
    """Render an expenses-by-category pie chart and keep the Expenses card in sync.

    The Expenses card updates when the user hides/shows categories via the legend.
    """

    if not by_category:
        ui.label('No data available for this period.').classes('text-gray-400 italic')
        return

    import plotly.graph_objects as go

    fig = go.Figure(go.Pie(
        labels=list(by_category.keys()),
        values=list(by_category.values()),
        hole=0.6,
        sort=True,
        marker=dict(colors=[category_style(name)[1] for name in by_category], line=dict(width=0)),
        textinfo='percent',
    ))
    fig.update_layout(
        margin=dict(t=0, b=0, l=0, r=0), height=300, showlegend=True,
        paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
        font=dict(family='-apple-system, BlinkMacSystemFont, Segoe UI, Roboto, sans-serif'),
    )

    chart = ui.plotly(with_static_config(fig)).classes('w-full h-80')

    def update_expenses_for_visible_labels(visible_labels: set[str]) -> None:
        if expenses_label is None:  # Totals widget hidden or placed after this chart
            return
        visible_total = sum(amount for category, amount in by_category.items() if str(category) in visible_labels)
        expenses_label.text = format_currency(visible_total)
        expenses_label.update()

    def handle_visible_labels_update(e) -> None:
        # NiceGUI may provide e.args either as a dict (preferred)
        # or as a list/tuple of arguments. Be defensive.
        payload: Any = None
        if not e.args:
            payload = None
        elif isinstance(e.args, dict):
            payload = e.args
        elif isinstance(e.args, (list, tuple)):
            payload = e.args[0] if len(e.args) == 1 else list(e.args)
        else:
            payload = e.args

        visible: list[str] = []
        if isinstance(payload, dict):
            visible = payload.get('visible', []) or []
        elif isinstance(payload, (list, tuple, set)):
            visible = list(payload)

        visible_set = set(str(v) for v in visible)
        update_expenses_for_visible_labels(visible_set)

    # Bind to post-update events to avoid being one click behind.
    js_handler = js_emit_visible_legend_labels(element_html_id=chart.html_id)
    chart.on('plotly_relayout', handle_visible_labels_update, js_handler=js_handler)
    chart.on('plotly_restyle', handle_visible_labels_update, js_handler=js_handler)
    chart.on('plotly_afterplot', handle_visible_labels_update, js_handler=js_handler)
