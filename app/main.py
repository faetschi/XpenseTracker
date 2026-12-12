import asyncio
import hmac

from nicegui import ui, app
from fastapi.responses import RedirectResponse
from app.core.database import Base, engine
from app.core.config import settings
from app.ui.layout import apply_theme_mode
from app.ui.dashboard import dashboard_page
from app.ui.add_expense import add_expense_page
from app.ui.history import history_page
from app.ui.settings_page import settings_page
import os

# Ensure data directory exists for SQLite and settings
os.makedirs('app/data', exist_ok=True)

# Initialize DB tables (optional for faster startup in production)
if settings.INIT_DB_ON_STARTUP:
    Base.metadata.create_all(bind=engine)

# Serve uploads directory
os.makedirs('app/data/uploads', exist_ok=True)
app.add_static_files('/uploads', 'app/data/uploads')
app.add_static_files('/ui/static', 'app/ui/static', max_cache_age=86400)

def check_auth():
    if not app.storage.user.get('authenticated', False):
        return RedirectResponse('/login')
    return None

def credentials_match(username: str, password: str) -> bool:
    user_ok = hmac.compare_digest((username or '').encode(), settings.ADMIN_USERNAME.encode())
    pass_ok = hmac.compare_digest((password or '').encode(), settings.ADMIN_PASSWORD.encode())
    return user_ok and pass_ok

@ui.page('/login')
def login():
    async def try_login():
        if credentials_match(username.value, password.value):
            app.storage.user['authenticated'] = True
            ui.navigate.to('/')
            return
        login_btn.disable()
        await asyncio.sleep(1)  # slows down password guessing
        login_btn.enable()
        ui.notify('Invalid username or password', type='negative')

    if app.storage.user.get('authenticated', False):
        return RedirectResponse('/')

    apply_theme_mode()
    with ui.card().classes('absolute-center xt-login'):
        with ui.element('div').classes('xt-login-mark'):
            ui.icon('account_balance_wallet', size='34px')
        ui.label('XpenseTracker').classes('xt-section-title text-center w-full')
        ui.label('Sign in to continue').classes('xt-caption text-center w-full mb-3')
        username = ui.input('Username').props('autocomplete=username').classes('w-full').on('keydown.enter', try_login)
        password = ui.input('Password', password=True, password_toggle_button=True) \
            .props('autocomplete=current-password').classes('w-full').on('keydown.enter', try_login)
        login_btn = ui.button('Sign in', on_click=try_login).props('unelevated color=primary').classes('w-full mt-3 py-2')

@ui.page('/')
def index_page():
    if auth := check_auth(): return auth
    dashboard_page()

@ui.page('/add')
def add_page():
    if auth := check_auth(): return auth
    add_expense_page()

@ui.page('/history')
async def history_page_route():
    if auth := check_auth(): return auth
    await history_page()

@ui.page('/settings')
def settings_page_route():
    if auth := check_auth(): return auth
    settings_page()

ui.run(
    title='XpenseTracker',
    port=8501,
    favicon='💰',
    storage_secret=settings.AUTH_SECRET,
    reload=False,
    # Phones suspend background tabs; a longer window avoids a full page rebuild (and its queries) on return.
    reconnect_timeout=30,
)
