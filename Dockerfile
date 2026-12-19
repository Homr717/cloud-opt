FROM python:3.11-slim

WORKDIR /app
COPY . .
RUN pip install --no-cache-dir . \
    && useradd --create-home --shell /usr/sbin/nologin appuser
USER appuser

ENTRYPOINT ["cloudopt"]
CMD ["audit", "--help"]
