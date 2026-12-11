# syntax=docker/dockerfile:1.7
FROM python:3.12-slim AS build
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /build
COPY requirements/base.txt requirements/base.txt
RUN python -m venv /venv && /venv/bin/pip install -r requirements/base.txt

FROM python:3.12-slim AS runtime
LABEL org.opencontainers.image.title="nutrition-on-demand-assistance" \
      org.opencontainers.image.source="https://github.com/qadir0108/nutrition-on-demand-assistance" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.authors="Kamran Qadir <https://kamranqadir.com>"
ENV PATH="/venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    DJANGO_SETTINGS_MODULE=config.settings.prod
# Apply Debian security fixes released after the base image was built (Trivy gate).
RUN apt-get update && apt-get -y upgrade && rm -rf /var/lib/apt/lists/* \
    && groupadd --system app && useradd --system --gid app --home /app app
COPY --from=build /venv /venv
WORKDIR /app
COPY --chown=app:app . .
RUN DJANGO_SECRET_KEY=build NODAA_PSEUDONYM_SALT=build python manage.py collectstatic --noinput
USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8000/healthz')"
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3", "--access-logfile", "-"]
