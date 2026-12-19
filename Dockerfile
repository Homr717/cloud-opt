FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app
RUN useradd --uid 10001 --create-home --shell /usr/sbin/nologin appuser
COPY --chown=appuser:appuser . .
RUN pip install --no-cache-dir .

USER appuser

ENTRYPOINT ["cloudopt"]
CMD ["audit", "--help"]
