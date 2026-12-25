# TAYERS veritabanı: PostgreSQL 16 + PostGIS 3
#
# Resmî postgis/postgis imajı yalnızca amd64 (Intel) için yayımlanıyor; Apple Silicon'da
# "exec format error" verir. Bu imaj, çok mimarili (amd64 + arm64) resmî postgres imajının
# üzerine PostGIS'i PostgreSQL'in kendi paket deposundan (PGDG, imajda hazır tanımlı) kurar.
# Docker Compose ve backend entegrasyon testleri aynı imajı kullanır.
FROM postgres:16-bookworm

ENV POSTGIS_MAJOR=3

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        "postgresql-${PG_MAJOR}-postgis-${POSTGIS_MAJOR}" \
        "postgresql-${PG_MAJOR}-postgis-${POSTGIS_MAJOR}-scripts" \
    && rm -rf /var/lib/apt/lists/*

# PostGIS eklentisi burada açılmaz: şemanın tek sahibi Flyway'dir (V1__ilk_sema.sql).
