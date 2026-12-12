FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .

# Also precompile optimized (.opt-1.pyc) bytecode: a compose file that still sets PYTHONOPTIMIZE=1 together with
# PYTHONDONTWRITEBYTECODE=1 would otherwise recompile every library from source on each start (~5x slower imports).
RUN pip install --no-cache-dir -r requirements.txt \
    && python -O -m compileall -q /usr/local/lib/python3.11

COPY . .

RUN python -m compileall -q /app && python -O -m compileall -q /app

ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1
# Sessions live in the data volume, so logins survive image updates even with an older compose file.
ENV NICEGUI_STORAGE_PATH=/app/app/data/.nicegui

EXPOSE 8501

# A TCP probe instead of an HTTP GET: each cookieless GET / creates a NiceGUI user-storage entry that is never freed.
HEALTHCHECK --interval=60s --timeout=2s --retries=3 CMD python -c "import socket; socket.create_connection(('127.0.0.1', 8501), 2)"
# for dev add: "--reload"
ENTRYPOINT ["python", "app/main.py"]
