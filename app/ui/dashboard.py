import time

from nicegui import ui, app
from datetime import date
from app.core.database import SessionLocal
from app.services.expense_service import ExpenseService
from app.utils.formatting import format_currency
from app.core.config import settings
from app.ui.layout import theme, page_title, transaction_row
from app.ui import charts

MONTHS = {
    1: 'January', 2: 'February', 3: 'March', 4: 'April', 5: 'May', 6: 'June',
    7: 'July', 8: 'August', 9: 'September', 10: 'October', 11: 'November', 12: 'December'
}


def dashboard_page():
    theme('dashboard')

    with ui.column().classes('xt-page'):
        page_title('Dashboard')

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
            with ui.row().classes('items-center gap-1 flex-nowrap'):
                btn_prev = ui.button(icon='chevron_left', on_click=lambda: change_month(-1)) \
                    .props('flat round dense aria-label="Previous month"').classes('text-blue-600')
                month_select = ui.select(options=MONTHS, value=initial_month) \
                    .props('dense options-dense borderless behavior="menu" aria-label="Month"').classes('w-32')
                btn_next = ui.button(icon='chevron_right', on_click=lambda: change_month(1)) \
                    .props('flat round dense aria-label="Next month"').classes('text-blue-600')
            year_select = ui.select(options=year_options, value=initial_year) \
                .props('dense options-dense borderless behavior="menu" aria-label="Year"').classes('w-24')
            ui.space()
            ui.button('Today', on_click=jump_to_current_date).props('flat dense no-caps').classes('text-blue-600 px-3')
            all_year_switch = ui.switch('All year')

        content = ui.column().classes('w-full gap-4')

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

        def chart_card(title: str):
            card = ui.card().classes('flex-1 w-full p-5 gap-3 min-w-[280px]')
            with card:
                header = ui.row().classes('w-full items-center justify-between no-wrap')
                with header:
                    ui.label(title).classes('xt-section-title')
                body = ui.column().classes('w-full')
            return header, body

        def render_daily(container, year, month, show_income):
            daily_data = cached((year, month, 'daily'), lambda db: ExpenseService.get_daily_breakdown(db, year=year, month=month))
            container.clear()
            with container:
                if not any(d['spent'] > 0 for d in daily_data):
                    ui.label('No expenses this month.').classes('xt-caption')
                elif settings.LIGHTWEIGHT_CHARTS:
                    charts.render_html(charts.daily_bars_html(daily_data, format_currency, show_income))
                else:
                    charts.render_daily_bar_chart(daily_data=daily_data, format_currency=format_currency, show_income=show_income)

        def refresh_dashboard():
            content.clear()

            selected_year = year_select.value
            selected_month = month_select.value if not all_year_switch.value else None

            summary = cached((selected_year, selected_month), lambda db: ExpenseService.get_summary(db, year=selected_year, month=selected_month))
            db = SessionLocal()
            try:
                expenses = ExpenseService.get_expenses(db, limit=5)
            finally:
                db.close()

            balance = summary['balance']
            savings_rate = (balance / summary['total_income']) * 100 if summary['total_income'] > 0 else 0
            with content:
                with ui.element('div').classes('xt-metrics xt-fade-in'):
                    for label, value, tone in (
                        ('Income', format_currency(summary['total_income']), ''),
                        ('Expenses', format_currency(summary['total_spent']), ''),
                        ('Left over', format_currency(balance), 'xt-pos' if balance >= 0 else 'xt-neg'),
                        ('Savings rate', f'{savings_rate:.1f}%', 'xt-pos' if savings_rate > 1 else ('xt-neg' if savings_rate < -1 else '')),
                    ):
                        with ui.element('div').classes('xt-metric'):
                            ui.label(label).classes('xt-metric-label')
                            value_label = ui.label(value).classes(f'xt-metric-value {tone}')
                            if label == 'Expenses':
                                expenses_label = value_label

                if not settings.ENABLE_CHARTS:
                    pass
                elif all_year_switch.value:
                    _, body = chart_card('Income vs. expenses')
                    monthly_data = cached((selected_year, 'monthly'), lambda db: ExpenseService.get_monthly_breakdown(db, year=selected_year))
                    with body:
                        if not any(m['spent'] > 0 or m['income'] > 0 for m in monthly_data):
                            ui.label('No data for this year.').classes('xt-caption')
                        elif settings.LIGHTWEIGHT_CHARTS:
                            charts.render_html(charts.monthly_bars_html(monthly_data, format_currency))
                        else:
                            charts.render_monthly_bar_chart(monthly_data=monthly_data, format_currency=format_currency)
                else:
                    with ui.row().classes('w-full gap-4 responsive-row'):
                        _, body = chart_card('Spending by category')
                        by_category = cached((selected_year, selected_month, 'category'),
                                             lambda db: ExpenseService.get_category_breakdown(db, year=selected_year, month=selected_month))
                        with body:
                            if not by_category:
                                ui.label('No expenses this month.').classes('xt-caption')
                            elif settings.LIGHTWEIGHT_CHARTS:
                                charts.render_html(charts.category_donut_html(by_category, format_currency))
                            else:
                                charts.render_expenses_by_category_pie(by_category=by_category, expenses_label=expenses_label, format_currency=format_currency)

                        header, daily_body = chart_card('Daily spending')
                        with header:
                            income_toggle = ui.switch('Income').props('dense')
                        income_toggle.on_value_change(lambda e: render_daily(daily_body, selected_year, selected_month, e.value))
                        render_daily(daily_body, selected_year, selected_month, False)

                with ui.card().classes('w-full p-5 gap-2'):
                    with ui.row().classes('w-full items-center justify-between'):
                        ui.label('Recent').classes('xt-section-title')
                        ui.link('See all', '/history').classes('text-blue-600 no-underline text-sm font-medium')
                    if expenses:
                        with ui.element('div').classes('xt-list'):
                            for expense in expenses:
                                transaction_row(expense)
                    else:
                        ui.label('No transactions yet.').classes('xt-caption')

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
