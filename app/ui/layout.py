import os
import zlib
from typing import Callable, Optional

from nicegui import ui, app
from app.core.config import settings
from app.utils.formatting import format_currency

NAV_LINKS = [
    ('Dashboard', '/', 'space_dashboard', 'dashboard'),
    ('Add', '/add', 'add_circle', 'add_expense'),
    ('History', '/history', 'receipt_long', 'history'),
    ('Settings', '/settings', 'settings', 'settings'),
]

# iOS system palette, used for category badges and chart series
PALETTE = ['#007aff', '#34c759', '#ff9500', '#af52de', '#ff2d55', '#5ac8fa', '#5856d6', '#ffcc00', '#ff3b30', '#00c7be', '#a2845e', '#8e8e93']

_CSS_VERSION = int(os.path.getmtime(os.path.join(os.path.dirname(__file__), 'static', 'styles.css')))

HEAD_HTML = f'''
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="default">
<meta name="theme-color" content="#f5f5f7" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#000000" media="(prefers-color-scheme: dark)">
<link rel="stylesheet" href="/ui/static/styles.css?v={_CSS_VERSION}">
'''


def category_color(name: str) -> str:
    return PALETTE[zlib.crc32((name or '').encode()) % len(PALETTE)]


def apply_theme_mode() -> None:
    dark = ui.dark_mode()
    if settings.THEME_MODE == 'dark':
        dark.enable()
    elif settings.THEME_MODE == 'light':
        dark.disable()
    else:
        dark.auto()
    ui.colors(primary='#007aff', positive='#34c759', negative='#ff3b30', warning='#ff9500', info='#007aff')
    ui.add_head_html(HEAD_HTML)


def logout() -> None:
    app.storage.user['authenticated'] = False
    ui.navigate.to('/login')


def theme(current_page: Optional[str] = None):
    """Applies the common chrome: translucent header (desktop nav) and a bottom tab bar on phones."""
    apply_theme_mode()

    with ui.header(elevated=False).classes('xt-header p-0'):
        with ui.element('div').classes('xt-header-inner w-full'):
            with ui.link(target='/').classes('flex items-center gap-2 no-underline'):
                ui.icon('account_balance_wallet', size='22px').classes('text-blue-600')
                ui.label('XpenseTracker').classes('xt-brand')

            with ui.element('nav').classes('xt-nav xt-desktop'):
                for label, href, icon, key in NAV_LINKS:
                    with ui.link(target=href).classes('is-active' if current_page == key else ''):
                        ui.icon(icon)
                        ui.label(label)

            ui.button(icon='logout', on_click=logout) \
                .props('flat round dense aria-label="Log out" title="Log out"').classes('text-gray-500')

    with ui.footer(elevated=False).classes('xt-tabbar xt-mobile p-0'):
        with ui.element('nav').classes('xt-tabbar-inner w-full'):
            for label, href, icon, key in NAV_LINKS:
                with ui.link(target=href).classes('is-active' if current_page == key else ''):
                    ui.icon(icon)
                    ui.label(label)


def page_title(text: str) -> None:
    ui.label(text).classes('xt-title')


def transaction_row(expense, on_click: Optional[Callable] = None) -> None:
    """One inset-list row: category badge, category + date/description, signed amount."""
    etype = getattr(expense, 'type', 'expense')
    sign, tone = {'income': ('+', 'xt-pos'), 'transfer': ('↔ ', 'xt-xfer')}.get(etype, ('−', ''))
    subtitle = expense.date.strftime('%d.%m.%Y')
    if expense.description:
        subtitle += f' · {expense.description}'

    row = ui.element('div').classes('xt-row' + (' is-tappable' if on_click else ''))
    if on_click:
        row.on('click', on_click)
    with row:
        ui.label((expense.category or '?')[:1].upper()).classes('xt-row-icon') \
            .style(f'background:{category_color(expense.category)}')
        with ui.element('div').classes('xt-row-main'):
            ui.label(expense.category).classes('xt-row-title')
            ui.label(subtitle).classes('xt-row-sub')
        ui.label(f'{sign}{format_currency(expense.amount_eur)}').classes(f'xt-row-amount {tone}')
        if on_click:
            ui.icon('chevron_right').classes('xt-row-chevron')
