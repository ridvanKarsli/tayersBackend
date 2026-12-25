# TAYERS analiz motoru: tek seferlik komutlar (analysis) ve sürekli çalışan zamanlayıcı (scheduler)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    UV_NO_CACHE=1 \
    UV_PYTHON_DOWNLOADS=never \
    PATH=/app/.venv/bin:$PATH

# osmium-tool: Türkiye OSM dosyasından il kesiti üretir (C++, düşük bellek).
RUN apt-get update \
 && apt-get install -y --no-install-recommends osmium-tool \
 && rm -rf /var/lib/apt/lists/*

# Root olmayan kullanıcı
RUN useradd --create-home --uid 10001 tayers
WORKDIR /app

# Sürümler uv.lock'tan gelir: aynı commit hangi gün derlenirse derlensin aynı kütüphaneleri kurar.
RUN pip install uv==0.11.32
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-install-project
COPY src ./src
RUN uv sync --frozen --no-editable

USER tayers
WORKDIR /workspace
ENTRYPOINT ["tayers"]
CMD ["--help"]
