FROM python:3.15-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app
COPY pyproject.toml ./
COPY app ./app
# Make the source world-readable: files checked out with owner-only permissions
# (e.g. 0600) would otherwise be unreadable by the non-root runtime user.
RUN chmod -R a+rX /app \
    && pip install . \
    && useradd --create-home --uid 10001 gardenops
USER gardenops

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/health')"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
