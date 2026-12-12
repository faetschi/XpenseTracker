import asyncio

from nicegui import ui
from app.core.config import settings, save_user_settings
from app.ui.layout import theme, page_title
from app.ui.category_icons import ICON_CHOICES, PALETTE, category_style
from app.services.llm_factory import check_ai_connection


def edit_category_style(name: str, on_saved) -> None:
    """Sheet to pick a category's symbol and color; saves immediately on Done."""
    current_icon, current_color = category_style(name)
    state = {'icon': current_icon, 'color': current_color}

    with ui.dialog() as dialog, ui.card().classes('w-full max-w-md p-5 gap-3'):
        def done():
            styles = dict(settings.CATEGORY_STYLES or {})
            styles[name] = dict(state)
            settings.CATEGORY_STYLES = styles
            save_user_settings({'CATEGORY_STYLES': styles})
            on_saved()
            dialog.close()

        def reset():
            styles = dict(settings.CATEGORY_STYLES or {})
            styles.pop(name, None)
            settings.CATEGORY_STYLES = styles
            save_user_settings({'CATEGORY_STYLES': styles})
            on_saved()
            dialog.close()

        with ui.row().classes('w-full items-center justify-between no-wrap'):
            ui.button('Cancel', on_click=dialog.close).props('flat dense no-caps').classes('text-blue-600')
            ui.label(name).classes('text-base font-semibold truncate')
            ui.button('Done', on_click=done).props('flat dense no-caps').classes('text-blue-600')

        with ui.row().classes('w-full justify-center py-2'):
            preview = ui.icon(state['icon']).classes('xt-style-preview')

        swatches = ui.element('div').classes('xt-swatches')
        search = ui.input(placeholder='Search symbols').props('dense clearable debounce=200').classes('w-full')
        with search.add_slot('prepend'):
            ui.icon('search')
        grid = ui.element('div').classes('xt-icon-grid')
        with ui.row().classes('w-full items-center gap-2 no-wrap'):
            custom = ui.input(placeholder='Or type any Material icon name').props('dense').classes('flex-1')
            ui.link('Browse', 'https://fonts.google.com/icons?icon.set=Material+Icons', new_tab=True) \
                .classes('text-blue-600 no-underline text-sm font-medium')
        ui.button('Reset to default', on_click=reset).props('flat dense no-caps').classes('text-red-600 self-center')

        def refresh_preview():
            preview.name = state['icon']
            preview.style(f'background:{state["color"]}')
            draw_swatches()
            draw_grid()

        def pick_color(color):
            state['color'] = color
            refresh_preview()

        def pick_icon(icon):
            state['icon'] = icon
            refresh_preview()

        def draw_swatches():
            swatches.clear()
            with swatches:
                for color in PALETTE:
                    ui.element('button').classes('xt-swatch' + (' is-selected' if color == state['color'] else '')) \
                        .style(f'background:{color}').props(f'type=button aria-label="Color {color}"') \
                        .on('click', lambda _, c=color: pick_color(c))

        def draw_grid():
            needle = (search.value or '').strip().lower().replace(' ', '_')
            grid.clear()
            with grid:
                for icon in [i for i in ICON_CHOICES if needle in i] or ICON_CHOICES:
                    ui.button(icon=icon, on_click=lambda i=icon: pick_icon(i)) \
                        .props(f'flat round aria-label="{icon}" title="{icon.replace("_", " ")}"') \
                        .classes('xt-icon-choice' + (' is-selected' if icon == state['icon'] else ''))

        search.on_value_change(lambda _: draw_grid())
        custom.on('keydown.enter', lambda: custom.value and pick_icon(custom.value.strip().lower().replace(' ', '_')))
        custom.on('blur', lambda: custom.value and pick_icon(custom.value.strip().lower().replace(' ', '_')))
        refresh_preview()
    dialog.open()


class ListEditor:
    def __init__(self, label, initial_items, styled: bool = False):
        self.items = list(initial_items) # Copy
        self.label = label
        self.styled = styled
        
    def render(self):
        with ui.column().classes('w-full gap-2 p-3 rounded-xl bg-gray-50'):
            with ui.row().classes('w-full justify-between items-center'):
                ui.label(self.label).classes('text-sm font-semibold')
                ui.label('Tap a symbol to change it · drag to reorder' if self.styled else 'Drag to reorder').classes('xt-caption')
            
            # Container for sortable items
            self.chip_container = ui.element('div').classes('w-full gap-2 flex flex-wrap items-center')
            self.update_chips()
            
            # Initialize SortableJS (script is added to each page's head in settings_page)
            ui.run_javascript(f'''
                new Sortable(getElement({self.chip_container.id}), {{
                    animation: 150,
                    ghostClass: 'opacity-50',
                    onEnd: function (evt) {{
                        // Emit custom event to Python
                        emitEvent('reorder_{self.chip_container.id}', {{
                            oldIndex: evt.oldIndex,
                            newIndex: evt.newIndex
                        }});
                    }}
                }});
            ''')
            
            # Listen for the reorder event
            ui.on(f'reorder_{self.chip_container.id}', self.handle_reorder)
            
            with ui.row().classes('w-full items-center gap-2'):
                self.new_item_input = ui.input(placeholder='Add item...').classes('flex-grow dense') \
                    .on('keydown.enter', self.add_item)
                ui.button(icon='add', on_click=self.add_item).props('flat round dense color=green')

    def handle_reorder(self, e):
        old_index = e.args['oldIndex']
        new_index = e.args['newIndex']
        if old_index is not None and new_index is not None:
            item = self.items.pop(old_index)
            self.items.insert(new_index, item)
            # Force re-render to ensure UI state (classes) matches server state
            self.update_chips()

    def update_chips(self):
        self.chip_container.clear()
        with self.chip_container:
            for item in self.items:
                # Chip-like styling
                with ui.element('div').classes('flex items-center gap-1 bg-blue-100 rounded-full pl-3 pr-1 py-1 cursor-move select-none hover:bg-blue-200 transition-colors'
                                               + (' xt-chip-styled' if self.styled else '')):
                    if self.styled:
                        icon, color = category_style(item)
                        # A real <button>: Quasar marks q-icon aria-hidden, so the icon alone is not reachable.
                        with ui.element('button').classes('xt-cat-icon cursor-pointer border-0 p-0').style(f'background:{color}') \
                                .props(f'type=button aria-label="Change symbol for {item}"') \
                                .on('click', lambda _, val=item: edit_category_style(val, self.update_chips)):
                            ui.icon(icon).classes('text-white text-[15px]')
                    ui.label(item).classes('text-blue-900 text-sm font-medium')
                    ui.icon('close').classes('cursor-pointer text-red-500 hover:text-red-700 text-xs ml-1') \
                        .on('click', lambda _, val=item: self.remove_item(val))

    def add_item(self):
        val = self.new_item_input.value.strip()
        if val and val not in self.items:
            self.items.append(val)
            self.new_item_input.value = ""
            self.update_chips()

    # NOTE: Deleting an item only removes it from the list of available options and persists it writing into .env.
    # It does not affect historical records that already use this value.
    def remove_item(self, item):
        if item in self.items:
            self.items.remove(item)
            self.update_chips()

def settings_page():
    theme('settings')
    ui.add_head_html('<script src="https://cdnjs.cloudflare.com/ajax/libs/Sortable/1.15.0/Sortable.min.js"></script>')
    
    with ui.column().classes('xt-page pb-24'):
        page_title('Settings')
        
        # --- AI Configuration ---
        with ui.card().classes('w-full p-5 gap-4'):
            ui.label('Receipt scanning').classes('xt-section-title')
            
            with ui.grid(columns=1).classes('w-full gap-4'):
                ai_provider = ui.select(
                    options=['gemini', 'openai', 'testing'],
                    label='AI Provider',
                    value=settings.AI_PROVIDER
                ).classes('w-full')
                with ai_provider:
                    ui.tooltip('Choose the AI provider used to scan receipts.').props('anchor="bottom left" self="top left"')
                
                google_key = ui.input(
                    label='Google API Key',
                    value=settings.GOOGLE_API_KEY,
                    password=True
                ).props('reveal').classes('w-full') \
                 .bind_visibility_from(ai_provider, 'value', backward=lambda v: v == 'gemini')
                with google_key:
                    ui.tooltip('API key for Google Generative AI / Gemini.').props('anchor="bottom left" self="top left"')
                
                openai_key = ui.input(
                    label='OpenAI API Key',
                    value=settings.OPENAI_API_KEY,
                    password=True
                ).props('reveal').classes('w-full') \
                 .bind_visibility_from(ai_provider, 'value', backward=lambda v: v == 'openai')
                with openai_key:
                    ui.tooltip('API key for OpenAI.').props('anchor="bottom left" self="top left"')

                openai_model = ui.input(
                    label='OpenAI Model',
                    value=settings.OPENAI_MODEL,
                    placeholder='e.g. gpt-4.1-mini'
                ).classes('w-full') \
                 .bind_visibility_from(ai_provider, 'value', backward=lambda v: v == 'openai')
                with openai_model:
                    ui.tooltip('Model name used for OpenAI calls.').props('anchor="bottom left" self="top left"')

                gemini_model = ui.input(
                    label='Gemini Model',
                    value=settings.GEMINI_MODEL,
                    placeholder='e.g. gemini-1.5-flash'
                ).classes('w-full') \
                 .bind_visibility_from(ai_provider, 'value', backward=lambda v: v == 'gemini')
                with gemini_model:
                    ui.tooltip('Model name used for Gemini calls.').props('anchor="bottom left" self="top left"')

            async def test_connection():
                provider = ai_provider.value
                key = openai_key.value if provider == 'openai' else google_key.value
                model = openai_model.value if provider == 'openai' else gemini_model.value
                test_btn.props('loading')
                try:
                    message = await asyncio.to_thread(check_ai_connection, provider, key, model)
                    ui.notify(message, type='positive')
                except ValueError as exc:
                    ui.notify(str(exc), type='negative', timeout=8000)
                finally:
                    test_btn.props(remove='loading')

            test_btn = ui.button('Test connection', icon='wifi_tethering', on_click=test_connection) \
                .props('flat no-caps').classes('text-blue-600 self-start')
            with test_btn:
                ui.tooltip('Sends one tiny request with the key and model above (not yet saved) to check they work.')

        # --- App Constants (Lists) ---
        with ui.card().classes('w-full p-5 gap-4'):
            ui.label('Categories & currencies').classes('xt-section-title')
            ui.label('Options shown in the category and currency pickers.').classes('xt-caption -mt-3')

            expense_cats_editor = ListEditor('Expense Categories', settings.EXPENSE_CATEGORIES, styled=True)
            expense_cats_editor.render()
            
            income_cats_editor = ListEditor('Income Categories', settings.INCOME_CATEGORIES, styled=True)
            income_cats_editor.render()
            
            currencies_editor = ListEditor('Currencies', settings.CURRENCIES)
            currencies_editor.render()

        # --- UI & System Settings ---
        with ui.card().classes('w-full p-5 gap-4'):
            ui.label('App').classes('xt-section-title')
            
            with ui.grid(columns=2).classes('w-full gap-4 responsive-grid-2'):
                default_currency = ui.select(
                    options=settings.CURRENCIES,
                    label='Default Currency',
                    value=settings.DEFAULT_CURRENCY
                ).classes('w-full')
                with default_currency:
                    ui.tooltip('Pre-selected currency when adding a new transaction.').props('anchor="bottom left" self="top left"')

                theme_mode = ui.select(
                    options=['light', 'dark', 'auto'],
                    label='Theme Mode',
                    value=settings.THEME_MODE
                ).classes('w-full')
                with theme_mode:
                    ui.tooltip('Choose app theme: light, dark, or follow system (auto).').props('anchor="bottom left" self="top left"')

                lookback = ui.number(
                    label='Dashboard Years Lookback',
                    value=settings.DASHBOARD_YEARS_LOOKBACK,
                    precision=0,
                    min=1, max=50
                ).classes('w-full')
                with lookback:
                    ui.tooltip('How many years back the dashboard filters should include.').props('anchor="bottom left" self="top left"')
                
                retention = ui.number(
                    label='Upload Retention (Minutes)',
                    value=settings.UPLOAD_RETENTION_MINUTES,
                    precision=0,
                    min=1
                ).classes('w-full')
                with retention:
                    ui.tooltip('Automatically delete uploaded receipt images older than this value (minutes).').props('anchor="bottom left" self="top left"')

                enable_charts = ui.switch(
                    text='Enable Charts',
                    value=settings.ENABLE_CHARTS
                ).classes('w-full')
                with enable_charts:
                    ui.tooltip('Toggle chart rendering on the dashboard.').props('anchor="bottom left" self="top left"')

                lightweight_charts = ui.switch(
                    text='Lightweight Charts',
                    value=settings.LIGHTWEIGHT_CHARTS
                ).classes('w-full')
                with lightweight_charts:
                    ui.tooltip('Use lightweight charts for better performance.').props('anchor="bottom left" self="top left"')

        def save_settings():
            try:
                # Update in-memory settings
                settings.AI_PROVIDER = ai_provider.value
                settings.GOOGLE_API_KEY = google_key.value
                settings.OPENAI_API_KEY = openai_key.value
                settings.OPENAI_MODEL = openai_model.value
                settings.GEMINI_MODEL = gemini_model.value
                
                settings.EXPENSE_CATEGORIES = expense_cats_editor.items
                settings.INCOME_CATEGORIES = income_cats_editor.items
                settings.CURRENCIES = currencies_editor.items
                
                settings.DEFAULT_CURRENCY = default_currency.value
                settings.THEME_MODE = theme_mode.value

                settings.DASHBOARD_YEARS_LOOKBACK = int(lookback.value)
                settings.UPLOAD_RETENTION_MINUTES = int(retention.value)
                settings.ENABLE_CHARTS = bool(enable_charts.value)
                settings.LIGHTWEIGHT_CHARTS = bool(lightweight_charts.value)
                
                # Persist to user_settings.json (JSON is better suited for complex data types and user prefs)
                # NOTE: API keys are excluded here to prevent saving secrets to this file.
                save_user_settings({
                    "AI_PROVIDER": settings.AI_PROVIDER,
                    "OPENAI_MODEL": settings.OPENAI_MODEL,
                    "GEMINI_MODEL": settings.GEMINI_MODEL,
                    "EXPENSE_CATEGORIES": settings.EXPENSE_CATEGORIES,
                    "INCOME_CATEGORIES": settings.INCOME_CATEGORIES,
                    "CURRENCIES": settings.CURRENCIES,
                    "DEFAULT_CURRENCY": settings.DEFAULT_CURRENCY,
                    "THEME_MODE": settings.THEME_MODE,
                    "DASHBOARD_YEARS_LOOKBACK": settings.DASHBOARD_YEARS_LOOKBACK,
                    "UPLOAD_RETENTION_MINUTES": settings.UPLOAD_RETENTION_MINUTES,
                    "ENABLE_CHARTS": settings.ENABLE_CHARTS,
                    "LIGHTWEIGHT_CHARTS": settings.LIGHTWEIGHT_CHARTS
                })
                
                ui.notify('Settings saved successfully!', type='positive')
                
            except Exception as e:
                ui.notify(f'Error saving settings: {str(e)}', type='negative')

    # Floating Save Button (Pinned)
    with ui.page_sticky(position='bottom-right', x_offset=20, y_offset=20):
        ui.button('Save', on_click=save_settings, icon='check') \
            .props('unelevated color=primary').classes('px-6 py-2 shadow-lg')
