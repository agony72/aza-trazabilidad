# Imagen del backend (Django + Gunicorn), con instalación reproducible.
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    DJANGO_SETTINGS_MODULE=config.settings.prod

WORKDIR /app

# pg_dump para el respaldo diario de la base (servicio "respaldo" de docker-compose).
RUN apt-get update \
    && apt-get install -y --no-install-recommends postgresql-client \
    && rm -rf /var/lib/apt/lists/*

# Usuario sin privilegios: el proceso nunca corre como root.
RUN useradd --create-home --uid 10001 aza

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY --chown=aza:aza . .

# Archivos estáticos del admin y de la documentación de la API (servidos por Caddy).
RUN DJANGO_SECRET_KEY=solo-para-construir DB_MOTOR=sqlite python manage.py collectstatic --noinput \
    && mkdir -p /app/almacen_privado /respaldos && chown -R aza:aza /app/staticfiles /app/almacen_privado /respaldos

USER aza
EXPOSE 8000

# La sonda se presenta como lo haría Caddy: con un Host permitido y marcada como
# HTTPS. Sin eso, Django la rechaza (host no permitido) o la redirige a https.
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
    CMD python -c "import urllib.request as u; u.urlopen(u.Request('http://127.0.0.1:8000/api/salud/', headers={'Host': 'backend', 'X-Forwarded-Proto': 'https'}), timeout=4)"

CMD ["sh", "-c", "python manage.py migrate --noinput && gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 4 --timeout 30 --access-logfile -"]
