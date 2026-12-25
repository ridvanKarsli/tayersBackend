"""``JobHistory`` portunun PostgreSQL uygulaması (``job_runs``)."""

from __future__ import annotations

from datetime import datetime
from typing import Final

from tayers_analysis.automation.domain.schedule import JobRecords, RunRecord, RunStatus
from tayers_analysis.shared.application.errors import DataStoreError
from tayers_analysis.shared.infrastructure.persistence.connection import transaction

_COLUMNS: Final = "started_at, finished_at, status, items, error"
_LAST_SUCCESS_SQL: Final = f"""
    SELECT {_COLUMNS} FROM job_runs
     WHERE job_name = %s AND status = 'succeeded'
     ORDER BY started_at DESC LIMIT 1
"""

_LAST_FINISHED_SQL: Final = f"""
    SELECT {_COLUMNS} FROM job_runs
     WHERE job_name = %s AND status <> 'running'
     ORDER BY started_at DESC LIMIT 1
"""

_RUNNING_SQL: Final = f"""
    SELECT {_COLUMNS} FROM job_runs
     WHERE job_name = %s AND status = 'running'
     ORDER BY started_at DESC LIMIT 1
"""

_ABANDON_SQL: Final = """
    UPDATE job_runs
       SET status = 'failed', finished_at = greatest(started_at, clock_timestamp()),
           error = 'Yarım kaldı: süreç iş bitmeden durdu.'
     WHERE status = 'running'
"""


class PostgresJobHistory:
    def __init__(self, dsn: str) -> None:
        self._dsn = dsn

    def records(self, job_name: str) -> JobRecords:
        with transaction(self._dsn, "İş geçmişi okunamadı") as connection:
            success = connection.execute(_LAST_SUCCESS_SQL, (job_name,)).fetchone()
            finished = connection.execute(_LAST_FINISHED_SQL, (job_name,)).fetchone()
            running = connection.execute(_RUNNING_SQL, (job_name,)).fetchone()
        return JobRecords(_record(success), _record(finished), _record(running))

    def close_abandoned(self) -> int:
        with transaction(self._dsn, "Yarım kalan iş kayıtları kapatılamadı") as connection:
            return connection.execute(_ABANDON_SQL).rowcount


def _record(row: tuple[object, ...] | None) -> RunRecord | None:
    if row is None:
        return None
    started, finished, status, items, message = row
    if not isinstance(started, datetime) or not isinstance(finished, datetime | None):
        raise DataStoreError("job_runs zaman sütunları beklenen türde değil.")
    return RunRecord(
        started_at=started,
        finished_at=finished,
        status=RunStatus(str(status)),
        items=int(str(items)),
        message=None if message is None else str(message),
    )
