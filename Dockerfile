FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN python -m compileall -q /app

ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1

EXPOSE 8501

# A TCP probe instead of an HTTP GET: each cookieless GET / creates a NiceGUI user-storage entry that is never freed.
HEALTHCHECK --interval=60s --timeout=2s --retries=3 CMD python -c "import socket; socket.create_connection(('127.0.0.1', 8501), 2)"
# for dev add: "--reload"
ENTRYPOINT ["python", "app/main.py"]
