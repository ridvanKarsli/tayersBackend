"""``JobLog`` portunun PostgreSQL uygulaması (``job_runs`` tablosu)."""

from __future__ import annotations

from typing import Final

from tayers_analysis.shared.application.errors import DataStoreError
from tayers_analysis.shared.infrastructure.persistence.connection import transaction

_TEXT_MAX: Final = 4000
_PROVINCE_ID: Final = "(SELECT id FROM admin_areas WHERE level = 'province' AND name = %s)"


class PostgresJobLog:
    def __init__(self, dsn: str) -> None:
        self._dsn = dsn
        self._provinces: dict[int, str | None] = {}

    def start(self, job_name: str, province: str | None = None) -> int:
        with transaction(self._dsn, "İş kaydı açılamadı") as connection:
            row = connection.execute(
                "INSERT INTO job_runs (job_name, province_id, started_at, status) "
                f"VALUES (%s, {_PROVINCE_ID}, clock_timestamp(), 'running') RETURNING id",
                (job_name, province),
            ).fetchone()
        if row is None:  # pragma: no cover
            raise DataStoreError("İş kaydı açılamadı.")
        job_id = int(row[0])
        self._provinces[job_id] = province
        return job_id

    def succeed(self, job_id: int, items: int) -> None:
        self._finish(job_id, "succeeded", items, None)

    def fail(self, job_id: int, error: str) -> None:
        self._finish(job_id, "failed", 0, _shortened(error))

    def hold(self, job_id: int, reason: str) -> None:
        self._finish(job_id, "held", 0, _shortened(reason))

    def _finish(self, job_id: int, status: str, items: int, text: str | None) -> None:
        """İl bir daha aranır: ilk eşleştirme il satırını iş başladıktan sonra oluşturur."""
        province = self._provinces.pop(job_id, None)
        with transaction(self._dsn, "İş kaydı kapatılamadı") as connection:
            connection.execute(
                "UPDATE job_runs SET finished_at = clock_timestamp(), status = %s, items = %s, "
                f"error = %s, province_id = coalesce(province_id, {_PROVINCE_ID}) WHERE id = %s",
                (status, items, text, province, job_id),
            )


def _shortened(text: str) -> str:
    """Uzun metnin ortası atılır: il listesinin başı, yığın izinin sonu gereklidir."""
    if len(text) <= _TEXT_MAX:
        return text
    half = (_TEXT_MAX - 3) // 2
    return f"{text[:half]}...{text[-half:]}"
