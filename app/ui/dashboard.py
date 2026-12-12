import time

from nicegui import ui, app
from datetime import date
from app.core.database import SessionLocal
from app.services.expense_service import ExpenseService
from app.core.config import settings, save_user_settings
from app.ui.layout import theme, page_title
from app.ui.dashboard_widgets import MONTHS, WIDGETS, Period, WidgetContext, card_widths, resolve_layout

MONTH_OPTIONS = {i + 1: f'{i + 1:02d} - {name}' for i, name in enumerate(MONTHS)}


def dashboard_page():
    theme('dashboard')

    with ui.column().classes('xt-page'):
        with ui.row().classes('w-full items-center justify-between no-wrap'):
            page_title('Dashboard')
            ui.button(icon='settings', on_click=lambda: open_customize()) \
                .props('flat round aria-label="Customize dashboard" title="Customize dashboard"') \
                .classes('text-gray-500 mt-2')

        current_year = date.today().year
        current_month = date.today().month
        year_options = [current_year - i for i in range(settings.DASHBOARD_YEARS_LOOKBACK)]

        now_ts = time.time()
        saved_filters = app.storage.user.get('dashboard_filters')
        use_saved_filters = False
        if isinstance(saved_filters, dict):
            saved_ts = saved_filters.get('ts')
            if isinstance(saved_ts, (int, float)) and now_ts - saved_ts <= 300:
                use_saved_filters = True

        saved_year = saved_filters.get('year') if use_saved_filters else None
        saved_month = saved_filters.get('month') if use_saved_filters else None
        saved_all_year = saved_filters.get('all_year') if use_saved_filters else False

        initial_year = saved_year if isinstance(saved_year, int) and saved_year in year_options else current_year
        initial_month = saved_month if isinstance(saved_month, int) and 1 <= saved_month <= 12 else current_month
        last_month = initial_month
        # Programmatic value changes fire on_value_change too; this keeps one user action = one refresh.
        suppress = {'active': False}

        def persist_filters():
            app.storage.user['dashboard_filters'] = {
                'year': year_select.value,
                'month': month_select.value,
                'all_year': all_year_switch.value,
                'ts': time.time(),
            }

        def change_month(delta):
            if not month_select.value:
                return
            new_val = month_select.value + delta
            if 1 <= new_val <= 12:
                month_select.value = new_val
            elif year_select.value + (1 if new_val > 12 else -1) in year_options:
                suppress['active'] = True
                year_select.value += 1 if new_val > 12 else -1
                suppress['active'] = False
                month_select.value = 1 if new_val > 12 else 12

        def apply_all_year_state(is_all_year: bool, month_value: int):
            suppress['active'] = True
            all_year_switch.value = is_all_year
            for el in (month_select, btn_prev, btn_next):
                el.set_enabled(not is_all_year)
            month_select.value = None if is_all_year else month_value
            suppress['active'] = False

        def jump_to_current_date():
            nonlocal last_month
            today = date.today()
            suppress['active'] = True
            year_select.value = today.year
            suppress['active'] = False
            last_month = today.month
            apply_all_year_state(False, today.month)
            on_filters_change()

        with ui.row().classes('w-full items-center gap-2 flex-wrap'):
            with ui.element('div').classes('xt-period'):
                btn_prev = ui.button(icon='chevron_left', on_click=lambda: change_month(-1)) \
                    .props('flat round dense aria-label="Previous month"').classes('text-blue-600')
                month_select = ui.select(options=MONTH_OPTIONS, value=initial_month) \
                    .props('dense options-dense borderless behavior="menu" aria-label="Month" placeholder="Whole year"') \
                    .classes('xt-period-month')
                year_select = ui.select(options=year_options, value=initial_year) \
                    .props('dense options-dense borderless behavior="menu" aria-label="Year"').classes('xt-period-year')
                btn_next = ui.button(icon='chevron_right', on_click=lambda: change_month(1)) \
                    .props('flat round dense aria-label="Next month"').classes('text-blue-600')
            ui.space()
            ui.button('Today', on_click=jump_to_current_date).props('flat dense no-caps').classes('text-blue-600 px-3')
            all_year_switch = ui.switch('All year')

        content = ui.element('div').classes('xt-widgets')

        stats_cache: dict[tuple, tuple[float, object]] = {}

        def cached(key, loader):
            hit = stats_cache.get(key)
            if hit and settings.DASHBOARD_CACHE_TTL_SECONDS > 0 and time.time() - hit[0] <= settings.DASHBOARD_CACHE_TTL_SECONDS:
                return hit[1]
            db = SessionLocal()
            try:
                value = loader(db)
            finally:
                db.close()
            stats_cache[key] = (time.time(), value)
            return value

        def refresh_dashboard():
            content.clear()
            period = Period(year_select.value, None if all_year_switch.value else month_select.value)
            summary = cached((period, 'summary'), lambda db: ExpenseService.get_summary(db, year=period.year, month=period.month))
            ctx = WidgetContext(period=period, summary=summary, load=cached, today=date.today(), refresh=refresh_dashboard)
            visible = [wid for wid, enabled in resolve_layout(settings.DASHBOARD_WIDGETS) if enabled]
            with content:
                for widget_id, wide in zip(visible, card_widths(visible, period)):
                    ctx.wide = wide
                    WIDGETS[widget_id].render(ctx)

        def open_customize():
            layout = resolve_layout(settings.DASHBOARD_WIDGETS)

            def save():
                settings.DASHBOARD_WIDGETS = [{'id': wid, 'on': on} for wid, on in layout]
                save_user_settings({'DASHBOARD_WIDGETS': settings.DASHBOARD_WIDGETS})
                refresh_dashboard()

            with ui.dialog() as dialog, ui.card().classes('w-full max-w-md p-5 gap-2'):
                with ui.row().classes('w-full items-center justify-between'):
                    ui.button('Reset', on_click=lambda: reset()).props('flat dense no-caps').classes('text-blue-600')
                    ui.label('Customize dashboard').classes('text-base font-semibold')
                    ui.button('Done', on_click=dialog.close).props('flat dense no-caps').classes('text-blue-600')
                ui.label('Choose what the dashboard shows and in which order.').classes('xt-caption')
                rows = ui.column().classes('w-full gap-0')

                def move(index: int, delta: int):
                    target = index + delta
                    if 0 <= target < len(layout):
                        layout[index], layout[target] = layout[target], layout[index]
                        draw_rows()
                        save()

                def reset():
                    layout[:] = resolve_layout([])
                    draw_rows()
                    save()

                def toggle(index: int, on: bool):
                    layout[index] = (layout[index][0], on)
                    draw_rows()
                    save()

                def draw_rows():
                    rows.clear()
                    with rows:
                        for index, (wid, on) in enumerate(layout):
                            with ui.element('div').classes('xt-customize-row w-full' + ('' if on else ' is-off')):
                                ui.switch(value=on, on_change=lambda e, i=index: toggle(i, e.value)) \
                                    .props(f'dense aria-label="Show {WIDGETS[wid].title}"')
                                ui.label(WIDGETS[wid].title).classes('name')
                                ui.button(icon='keyboard_arrow_up', on_click=lambda i=index: move(i, -1)) \
                                    .props(f'flat round dense size=sm aria-label="Move {WIDGETS[wid].title} up"') \
                                    .classes('text-blue-600').set_enabled(index > 0)
                                ui.button(icon='keyboard_arrow_down', on_click=lambda i=index: move(i, 1)) \
                                    .props(f'flat round dense size=sm aria-label="Move {WIDGETS[wid].title} down"') \
                                    .classes('text-blue-600').set_enabled(index < len(layout) - 1)

                draw_rows()
            dialog.open()

        def on_filters_change():
            nonlocal last_month
            if suppress['active']:
                return
            if month_select.value:
                last_month = month_select.value
            persist_filters()
            refresh_dashboard()

        def on_all_year_change(e):
            if suppress['active']:
                return
            apply_all_year_state(e.value, last_month)
            on_filters_change()

        apply_all_year_state(bool(saved_all_year), initial_month)

        year_select.on_value_change(on_filters_change)
        month_select.on_value_change(on_filters_change)
        all_year_switch.on_value_change(on_all_year_change)

        refresh_dashboard()
