# XpenseTracker ðŸ’°

A self-hosted, Python-based expense and income tracking application with AI receipt scanning.

![XpenseTracker dashboard on desktop](docs/screenshots/desktop-dashboard.png)

| Dashboard on a phone | History on a phone | Dark mode |
|---|---|---|
| <img src="docs/screenshots/readme-mobile-dashboard.png" width="260" alt="Dashboard on a phone"> | <img src="docs/screenshots/readme-mobile-history.png" width="260" alt="History on a phone"> | <img src="docs/screenshots/readme-mobile-dark-dashboard.png" width="260" alt="Dashboard in dark mode"> |

More screens (every page, desktop and phone, light and dark) are in [docs/screenshots](docs/screenshots).

## Features
- **Modern UI**  
  Apple-style, mobile-first design built with NiceGUI: bottom tab bar on phones, light and dark mode.
- **Financial Dashboard**  
  Income, expenses, balance and savings rate, plus spending and income by category. Tap a category to leave it out of the totals. Optional widgets (forecast, comparison with last month, top places, spending by weekday) can be shown and reordered.
- **Category Symbols**  
  Every category has a configurable symbol and colour.
- **AI Receipt Scanning**  
  Upload a receipt and let AI extract the details automatically.
- **Income & Expense Tracking**  
  Log both earnings and spendings with strict input validation.
- **Transaction History**  
  View all your transactions with inline editing and dynamic category filtering.
- **Customizable Settings**  
  Manage categories, currencies, and AI providers.
- **Data Safety**  
  Includes scripts for automated data backups.

## Tech Stack
- **Frontend**: NiceGui
- **Backend**: Python, FastAPI, SQLAlchemy
- **Database**: PostgreSQL or SQLite
- **AI**: Google Gemini API / OpenAI API (& more to come)

## Configuration

You can configure the database type in `.env`:

```env
DB_TYPE=postgres # or sqlite
```

If using SQLite, the database file will be stored in `app/data/xpensetracker.db`.

## Installation Setup

1.  **Clone the repository**.
2.  **Configure Environment**:
    - Rename `.env.example` to the active configuration file `.env` and fill in the required content, including any necessary **API keys**.

3.  **Run with Docker**:
    ```bash
    docker compose up --build
    ```
4.  **Access the App**:
    - Open your browser and navigate to `http://localhost:8501`.

## Development Setup

1.  **Create Virtual Environment**:
    ```bash
    python -m venv .venv
    ```

2.  **Activate Virtual Environment**:
    - **Windows (PowerShell)**:
        ```powershell
        .venv\Scripts\Activate.ps1
        ```
    - **Linux/macOS**:
        ```bash
        source .venv/bin/activate
        ```

3.  **Install Dependencies**:
    ```bash
    pip install -r requirements-dev.txt
    ```
    (`requirements.txt` holds the runtime dependencies only; the Docker image installs just that.)

4.  **Run Tests**:
    <br>
    See [tests/TESTING.md](tests/TESTING.md) for detailed testing instructions.
    ```powershell
    & ".venv/Scripts/python.exe" -m pytest tests/
    ```

## Deployment & Backups

For detailed instructions on how to deploy to a Raspberry Pi or manage backups, see the [deployment/](deployment/) folder:
- [Raspberry Pi Guide](deployment/RASPBERRY-PI.md)
- [Production & Backup Guide](deployment/PRODUCTION.md)
  - Includes manual update steps if Watchtower is disabled.