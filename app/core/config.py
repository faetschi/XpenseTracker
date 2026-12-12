from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional

class Settings(BaseSettings):
    # Database Selection
    DB_TYPE: str = "postgres" # postgres, sqlite
    SQLITE_FILE: str = "xpensetracker.db"

    # Postgres Settings
    POSTGRES_USER: str = "postgres"
    POSTGRES_PASSWORD: str = "postgres"
    POSTGRES_DB: str = "xpense"
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    
    # AI Settings
    AI_PROVIDER: str = "testing" # Default to testing
    GOOGLE_API_KEY: str = ""
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4.1-mini"  # 4/4 on tests/test_ai_live.py receipts; gpt-4o-mini misread a year
    GEMINI_MODEL: str = "gemini-1.5-flash"
    BANK_RECURRING_MAPPINGS: list[dict[str, str]] = []

    # Auth Settings
    ADMIN_USERNAME: str = "admin"
    ADMIN_PASSWORD: str = "admin"
    AUTH_SECRET: str = "change-this-secret-in-production"

    # App Constants
    EXPENSE_CATEGORIES: list[str] = [
        "Lebensmittel", "Restaurant", "Transport", "Fortgehen", "Rechnungen/Fixkosten", "Miete",
        "Unterhaltung", "Gesundheit", "Reisen", "Shopping", "Geschenke", "Transfer", "Sonstiges"
    ]
    INCOME_CATEGORIES: list[str] = ["Gehalt", "Geschenk", "Transfer", "Sonstiges"]
    CURRENCIES: list[str] = ["EUR", "UNKNOWN"]
    
    # Dashboard Settings
    DASHBOARD_YEARS_LOOKBACK: int = 10 # list of available years
    DASHBOARD_CACHE_TTL_SECONDS: int = 30
    DASHBOARD_WIDGETS: list[dict] = []  # [{"id": ..., "on": bool}] in display order; empty = defaults
    DASHBOARD_TREND: str = "avg3"  # all-year trend line: off, avg3, cumulative
    CATEGORY_STYLES: dict[str, dict] = {}  # {"Lebensmittel": {"icon": "shopping_cart", "color": "#34c759"}}

    # File Upload Settings
    UPLOAD_RETENTION_MINUTES: int = 1440
    RECEIPT_MAX_SIZE_PX: int = 1200
    RECEIPT_JPEG_QUALITY: int = 75

    # SQLite Performance Settings
    SQLITE_CACHE_SIZE_KB: int = 4000  # Per connection; negative value uses KB units in PRAGMA cache_size
    SQLITE_MMAP_SIZE_MB: int = 64
    SQLITE_TEMP_STORE: str = "MEMORY"

    # Logging Settings
    LOG_LEVEL: str = "INFO"

    # Performance Toggles
    INIT_DB_ON_STARTUP: bool = True
    ENABLE_CHARTS: bool = True
    LIGHTWEIGHT_CHARTS: bool = True

    # UI Settings
    DEFAULT_CURRENCY: str = "EUR"
    THEME_MODE: str = "light" # light, dark, auto
    BANK_AI_AUTO_MAPPING: bool = False

    @property
    def DATABASE_URL(self) -> str:
        if self.DB_TYPE == "sqlite":
            # Store in the app/data directory so it persists with the volume mount in Docker
            return f"sqlite:///./app/data/{self.SQLITE_FILE}"
        return f"postgresql://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"

    model_config = SettingsConfigDict(env_file=".env")

settings = Settings()

# Load user settings from JSON if it exists (overrides .env)
import json
import os

USER_SETTINGS_PATH = "app/data/user_settings.json"

# Only these keys may come from the JSON file, so it can never override secrets or DB settings.
USER_SETTINGS_KEYS = {
    "AI_PROVIDER", "OPENAI_MODEL", "GEMINI_MODEL", "EXPENSE_CATEGORIES", "INCOME_CATEGORIES",
    "CURRENCIES", "DEFAULT_CURRENCY", "THEME_MODE", "DASHBOARD_YEARS_LOOKBACK",
    "UPLOAD_RETENTION_MINUTES", "ENABLE_CHARTS", "LIGHTWEIGHT_CHARTS",
    "BANK_RECURRING_MAPPINGS", "BANK_AI_AUTO_MAPPING", "DASHBOARD_WIDGETS", "DASHBOARD_TREND",
    "CATEGORY_STYLES",
}


def _read_user_settings() -> dict:
    if not os.path.exists(USER_SETTINGS_PATH):
        return {}
    with open(USER_SETTINGS_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def save_user_settings(updates: dict) -> None:
    """Merge updates into user_settings.json, keeping all other keys, and write it atomically."""
    data = _read_user_settings()
    data.update(updates)
    os.makedirs(os.path.dirname(USER_SETTINGS_PATH), exist_ok=True)
    tmp_path = USER_SETTINGS_PATH + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp_path, USER_SETTINGS_PATH)


try:
    for key, value in _read_user_settings().items():
        if key in USER_SETTINGS_KEYS:
            setattr(settings, key, value)
except Exception as e:
    print(f"Failed to load user settings: {e}")
