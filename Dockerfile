FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

# Build static files without a database (DEVELOPMENT_MODE only switches the DB to SQLite for this step).
RUN DEVELOPMENT_MODE=True SECRET_KEY=build-only python manage.py collectstatic --noinput

RUN useradd --create-home app && mkdir -p /app/media && chown -R app:app /app
USER app

EXPOSE 8000

# Apply migrations, then serve.
# One worker with threads keeps memory low; recycle it periodically so memory cannot creep up.
CMD ["sh", "-c", "python manage.py migrate --noinput && exec gunicorn content_aggregator.wsgi:application --bind 0.0.0.0:8000 --workers 1 --threads 4 --worker-class gthread --max-requests 1000 --max-requests-jitter 100 --timeout 60 --access-logfile -"]
