from nicegui import ui
from datetime import date, datetime, timedelta
from typing import Optional
from app.core.database import SessionLocal
from app.services.expense_service import ExpenseService
from app.db.models import Expense
from app.utils.formatting import format_currency
from app.core.config import settings
from app.ui.layout import theme, page_title, transaction_row
import json

MOBILE_BREAKPOINT_PX = 785


def categories_for(expense_type: str) -> list[str]:
    if expense_type == 'income':
        return settings.INCOME_CATEGORIES
    if expense_type == 'transfer':
        return sorted(set(settings.INCOME_CATEGORIES + settings.EXPENSE_CATEGORIES))
    return settings.EXPENSE_CATEGORIES


async def history_page():
    theme('history')

    # Build only the view this device needs: AG Grid (1.1 MB JS) on desktop, a light list on phones.
    # shortcut: chosen once per page load, so resizing across the breakpoint needs a reload.
    await ui.context.client.connected()
    is_mobile = bool(await ui.run_javascript(f'window.innerWidth < {MOBILE_BREAKPOINT_PX}'))

    with ui.column().classes('xt-page history-container'):
        page_title('History')

        page_size = 25
        state = {'page': 1, 'total': 0, 'suppress': False}

        today = date.today()
        default_start_date = today - timedelta(days=30)

        def to_date(value: Optional[str]) -> Optional[date]:
            if not value:
                return None
            try:
                return datetime.strptime(value, '%Y-%m-%d').date()
            except ValueError:
                return None

        def build_rows(expenses_list):
            return [
                {
                    'id': e.id,
                    'date': e.date.strftime('%d.%m.%Y'),
                    'type': e.type,
                    'category': e.category,
                    'description': e.description,
                    'amount': float(e.amount),
                    'currency': e.currency,
                    'amount_eur': float(e.amount_eur),
                    'actions': '<span class="material-icons" style="color:var(--xt-red);font-size:18px;cursor:pointer">delete</span>'
                } for e in expenses_list
            ]

        async def handle_cell_value_change(e):
            row_id = int(e.args['data']['id'])
            field = e.args['colId']
            new_value = e.args['newValue']

            updates = {}
            if field == 'amount':
                try:
                    updates['amount'] = float(new_value)
                except ValueError:
                    ui.notify('Invalid amount', type='negative')
                    return
            elif field == 'date':
                try:
                    updates['date'] = datetime.strptime(new_value, '%d.%m.%Y').date()
                except ValueError:
                    ui.notify('Invalid date format. Use DD.MM.YYYY', type='negative')
                    return
            elif field in ('type', 'category', 'description', 'currency'):
                updates[field] = new_value
            else:
                return

            db = SessionLocal()
            try:
                updated = ExpenseService.update_expense(db, row_id, updates)
                if updated:
                    ui.notify(f'Updated {field}', type='positive')
                else:
                    ui.notify('Failed to update', type='negative')
            except Exception as ex:
                ui.notify(f'Error: {str(ex)}', type='negative')
            finally:
                db.close()

        async def confirm(title: str, detail: str = '', action: str = 'Delete') -> bool:
            with ui.dialog() as dialog, ui.card().classes('p-5 gap-1 w-80'):
                ui.label(title).classes('text-lg font-semibold')
                if detail:
                    ui.label(detail).classes('xt-caption')
                with ui.row().classes('w-full justify-end gap-2 mt-4'):
                    ui.button('Cancel', on_click=lambda: dialog.submit(False)).props('flat').classes('text-blue-600')
                    ui.button(action, on_click=lambda: dialog.submit(True)).props('unelevated color=negative')
            return bool(await dialog)

        async def delete_handler(expense_id, expense_type=None, category=None, amount_eur=None) -> bool:
            detail = f"{category} · {format_currency(amount_eur)}" if category and amount_eur else ''
            if not await confirm(f"Delete this {expense_type or 'transaction'}?", detail):
                return False
            db = SessionLocal()
            try:
                deleted = ExpenseService.delete_expense(db, expense_id)
            finally:
                db.close()
            if deleted:
                ui.notify('Deleted', type='positive')
                load_page(state['page'])
            else:
                ui.notify('Failed to delete', type='negative')
            return deleted

        def show_edit_dialog(expense):
            with ui.dialog() as edit_dialog, ui.card().classes('w-full max-w-md p-5 gap-3'):
                with ui.row().classes('w-full items-center justify-between'):
                    ui.button('Cancel', on_click=edit_dialog.close).props('flat dense').classes('text-blue-600')
                    ui.label(f'Edit {expense.type}').classes('text-base font-semibold')
                    save_btn = ui.button('Save').props('flat dense').classes('text-blue-600')

                with ui.input('Date') as date_input:
                    date_input.classes('w-full')
                    date_input.value = expense.date.strftime('%Y-%m-%d')
                    with date_input.add_slot('append'):
                        ui.icon('event').classes('cursor-pointer').on('click', lambda: menu.open())
                    with ui.menu() as menu:
                        ui.date().bind_value(date_input)

                type_select = ui.select(['expense', 'income', 'transfer'], label='Type', value=expense.type).classes('w-full')
                category_select = ui.select(categories_for(expense.type), label='Category', value=expense.category).classes('w-full')
                desc_input = ui.input('Description', value=expense.description or '').classes('w-full')
                with ui.row().classes('w-full gap-3 no-wrap'):
                    amount_input = ui.number('Amount', value=float(expense.amount), format='%.2f').props('inputmode=decimal').classes('flex-1')
                    currency_select = ui.select(settings.CURRENCIES, label='Currency', value=expense.currency).classes('w-28')

                def update_category_options():
                    options = categories_for(type_select.value)
                    category_select.options = options
                    if category_select.value not in options:
                        category_select.value = options[0]
                    category_select.update()

                type_select.on_value_change(update_category_options)

                async def save_changes():
                    try:
                        try:
                            dt = datetime.strptime(date_input.value, '%Y-%m-%d').date()
                        except ValueError:
                            dt = datetime.strptime(date_input.value, '%d.%m.%Y').date()

                        updates = {
                            'date': dt,
                            'type': type_select.value,
                            'category': category_select.value,
                            'description': desc_input.value,
                            'amount': float(amount_input.value),
                            'currency': currency_select.value
                        }

                        db = SessionLocal()
                        try:
                            updated = ExpenseService.update_expense(db, expense.id, updates)
                        finally:
                            db.close()
                        if updated:
                            ui.notify('Saved', type='positive')
                            edit_dialog.close()
                            load_page(state['page'])
                        else:
                            ui.notify('Failed to update', type='negative')
                    except Exception as e:
                        ui.notify(f'Error: {str(e)}', type='negative')

                async def delete_from_dialog():
                    if await delete_handler(expense.id, expense.type, expense.category, expense.amount_eur):
                        edit_dialog.close()

                save_btn.on_click(save_changes)
                ui.button(f'Delete {expense.type}', icon='delete', on_click=delete_from_dialog) \
                    .props('flat no-caps color=negative').classes('w-full mt-2')

            edit_dialog.open()

        # Filters & Search
        all_categories = sorted(set(settings.INCOME_CATEGORIES + settings.EXPENSE_CATEGORIES))

        def apply_filters():
            if not state['suppress']:
                load_page(1)

        with ui.column().classes('w-full gap-3'):
            search_input = ui.input(placeholder='Search').props('dense clearable debounce=350') \
                .classes('w-full') \
                .on_value_change(lambda _: apply_filters())
            with search_input.add_slot('prepend'):
                ui.icon('search')
            with ui.element('div').classes('grid grid-cols-2 md:grid-cols-4 gap-3 w-full'):
                type_select = ui.select(['All', 'expense', 'income', 'transfer'], value='All', label='Type') \
                    .props('dense options-dense behavior="menu"') \
                    .on_value_change(lambda _: apply_filters())
                category_select = ui.select(['All'] + all_categories, value='All', label='Category') \
                    .props('dense options-dense behavior="menu"') \
                    .on_value_change(lambda _: apply_filters())
                from_date = ui.input('From', value=default_start_date.strftime('%Y-%m-%d')) \
                    .props('type=date dense').on_value_change(lambda _: apply_filters())
                to_date_input = ui.input('To', value=today.strftime('%Y-%m-%d')) \
                    .props('type=date dense').on_value_change(lambda _: apply_filters())

            async def delete_selected():
                selected = await grid.get_selected_rows()
                if not selected:
                    ui.notify('Select at least one transaction.', type='warning')
                    return
                ids = [int(row['id']) for row in selected if row.get('id')]
                if not ids:
                    ui.notify('No valid rows selected.', type='warning')
                    return
                if not await confirm(f'Delete {len(ids)} transactions?', 'This cannot be undone.'):
                    return

                db = SessionLocal()
                try:
                    db.query(Expense).filter(Expense.id.in_(ids)).delete(synchronize_session=False)
                    db.commit()
                finally:
                    db.close()

                ui.notify(f'Deleted {len(ids)} transactions.', type='positive')
                load_page(state['page'])

            with ui.row().classes('w-full gap-2 items-center'):
                count_label = ui.label('').classes('xt-caption')
                ui.space()
                ui.button('Reset', on_click=lambda: reset_filters()).props('flat dense').classes('text-blue-600 px-3')
                if not is_mobile:
                    ui.button('Delete selected', on_click=delete_selected, icon='delete') \
                        .props('flat dense color=negative').classes('px-3')

        if is_mobile:
            with ui.card().classes('w-full p-3'):
                mobile_list = ui.element('div').classes('xt-list')
        else:
            grid = ui.aggrid({
                'columnDefs': [
                    {'headerName': '', 'checkboxSelection': True, 'headerCheckboxSelection': True, 'width': 44,
                     'pinned': 'left', 'sortable': False, 'filter': False, 'resizable': False},
                    {'headerName': 'Date', 'field': 'date', 'sortable': True, 'filter': True, 'editable': True, 'width': 110},
                    {'headerName': 'Type', 'field': 'type', 'sortable': True, 'filter': True, 'editable': True,
                     'cellEditor': 'agSelectCellEditor',
                     'cellEditorParams': {'values': ['expense', 'income', 'transfer']}, 'width': 100},
                    {'headerName': 'Category', 'field': 'category', 'sortable': True, 'filter': True, 'editable': True, 'width': 150,
                     ':cellEditorSelector': f"""(params) => {{
                          if (params.data.type === 'income') {{
                              return {{ component: 'agSelectCellEditor', params: {{ values: {json.dumps(categories_for('income'))} }} }};
                          }}
                          if (params.data.type === 'transfer') {{
                              return {{ component: 'agSelectCellEditor', params: {{ values: {json.dumps(categories_for('transfer'))} }} }};
                          }}
                          return {{ component: 'agSelectCellEditor', params: {{ values: {json.dumps(categories_for('expense'))} }} }};
                      }}"""
                     },
                    {'headerName': 'Description', 'field': 'description', 'sortable': True, 'filter': True, 'editable': True, 'width': 260},
                    {'headerName': 'Amount', 'field': 'amount', 'sortable': True, 'filter': 'agNumberColumnFilter', 'editable': True,
                     'valueFormatter': "Number(value).toFixed(2)", 'width': 110, 'type': 'rightAligned',
                     'cellClassRules': {
                         'xt-pos': 'data.type == "income"',
                         'xt-neg': 'data.type == "expense"',
                         'xt-xfer': 'data.type == "transfer"',
                     }},
                    {'headerName': 'Currency', 'field': 'currency', 'sortable': True, 'filter': True, 'editable': True,
                     'cellEditor': 'agSelectCellEditor',
                     'cellEditorParams': {'values': settings.CURRENCIES}, 'width': 100},
                    {'headerName': '', 'field': 'actions', 'width': 56, 'editable': False, 'sortable': False, 'filter': False, 'pinned': 'right'}
                ],
                'rowData': [],
                'pagination': False,
                'domLayout': 'autoHeight',
                'rowSelection': 'multiple',
                'rowMultiSelectWithClick': True,
                'suppressRowClickSelection': True,
                'rowHeight': 44,
                'headerHeight': 40,
                'defaultColDef': {'resizable': True, 'sortable': True, 'filter': True}
            }, html_columns=[7]).classes('w-full').style('height: auto').on('cellValueChanged', handle_cell_value_change)

            async def handle_cell_clicked(e):
                if e.args['colId'] == 'actions':
                    data = e.args['data']
                    await delete_handler(int(data['id']), data['type'], data['category'], data['amount_eur'])

            grid.on('cellClicked', handle_cell_clicked)

        with ui.row().classes('w-full items-center justify-center gap-3'):
            prev_btn = ui.button(icon='chevron_left', on_click=lambda: load_page(state['page'] - 1)) \
                .props('flat round dense aria-label="Previous page"').classes('text-blue-600')
            page_label = ui.label('1 of 1').classes('xt-caption xt-num')
            next_btn = ui.button(icon='chevron_right', on_click=lambda: load_page(state['page'] + 1)) \
                .props('flat round dense aria-label="Next page"').classes('text-blue-600')

        def reset_filters():
            state['suppress'] = True
            search_input.value = ''
            type_select.value = 'All'
            category_select.value = 'All'
            from_date.value = default_start_date.strftime('%Y-%m-%d')
            to_date_input.value = today.strftime('%Y-%m-%d')
            state['suppress'] = False
            load_page(1)

        def load_page(page: int):
            page = max(page, 1)
            filters = dict(
                start_date=to_date(from_date.value),
                end_date=to_date(to_date_input.value),
                category=category_select.value if category_select.value != 'All' else None,
                expense_type=type_select.value if type_select.value != 'All' else None,
                search=search_input.value.strip() if search_input.value else None,
            )

            db = SessionLocal()
            try:
                total = ExpenseService.count_expenses_filtered(db, **filters)
                max_page = max(1, (total + page_size - 1) // page_size)
                page = min(page, max_page)
                expenses_page = ExpenseService.get_expenses_filtered(db, skip=(page - 1) * page_size, limit=page_size, **filters)
            finally:
                db.close()

            state['page'], state['total'] = page, total
            count_label.text = f'{total} transaction' + ('' if total == 1 else 's')
            page_label.text = f'{page} of {max_page}'
            prev_btn.set_enabled(page > 1)
            next_btn.set_enabled(page < max_page)

            if not is_mobile:
                grid.options['rowData'] = build_rows(expenses_page)
                grid.update()
                return

            mobile_list.clear()
            with mobile_list:
                if not expenses_page:
                    ui.label('No transactions found.').classes('xt-caption p-3')
                for expense in expenses_page:
                    transaction_row(expense, on_click=lambda _, e=expense: show_edit_dialog(e))

        load_page(1)
