# --- Stage 1: Builder ---
FROM python:3.11-slim AS builder

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# --- Stage 2: Production Runtime (Cloud Run) ---
FROM python:3.11-slim AS runtime

WORKDIR /app

# Usuário sem privilégios de root
RUN groupadd -g 10001 appgroup \
    && useradd -u 10000 -g appgroup -m appuser

# Copia dependências instaladas e código da aplicação
COPY --from=builder /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin
COPY . .

# Coleta arquivos estáticos e prepara banco SQLite inicial de demonstração
RUN python manage.py collectstatic --noinput \
    && python manage.py migrate --noinput \
    && python populate.py \
    && chown -R appuser:appgroup /app

ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1
ENV PORT=8080

EXPOSE 8080
USER appuser

CMD ["sh", "-c", "if [ -n \"$DATABASE_URL\" ]; then python manage.py migrate --noinput; fi && exec gunicorn rotaalt.wsgi:application --bind 0.0.0.0:${PORT:-8080} --workers 2 --threads 4 --timeout 0"]
