"""İş geçmişi ve yazma kilidi: gerçek şemayla."""

import time
from datetime import timedelta

import psycopg
import pytest

from tayers_analysis.automation.domain.schedule import RunStatus
from tayers_analysis.automation.infrastructure.postgres_jobs import PostgresJobHistory
from tayers_analysis.automation.infrastructure.write_lock import PostgresWriteLock
from tayers_analysis.shared.application.errors import (
    DataStoreUnavailableError,
    WriteInProgressError,
)
from tayers_analysis.shared.infrastructure.persistence.job_log import PostgresJobLog
from tests.integration.conftest import TEST_DSN

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(TEST_DSN is None, reason="TAYERS_TEST_DB_DSN tanımlı değil"),
]


def test_records_return_last_success_and_last_finished_run(schema_dsn: str) -> None:
    log, history = PostgresJobLog(schema_dsn), PostgresJobHistory(schema_dsn)
    empty = history.records("fire-update")
    assert (empty.last_success, empty.last_finished) == (None, None)

    log.succeed(log.start("fire-update"), 4)
    log.hold(log.start("fire-update"), "Muğla yayımlanmadı")
    log.start("fire-update")  # sürüyor: "biten" sayılmaz
    log.fail(log.start("compute-fire"), "başka iş")

    records = history.records("fire-update")
    assert records.last_success is not None
    assert (records.last_success.status, records.last_success.items) == (RunStatus.SUCCEEDED, 4)
    assert records.last_finished is not None
    assert (records.last_finished.status, records.last_finished.message) == (
        RunStatus.HELD,
        "Muğla yayımlanmadı",
    )
    assert records.last_finished.finished_at is not None
    assert records.last_finished.finished_at - records.last_finished.started_at < timedelta(1)
    assert records.running is not None
    assert records.running.status is RunStatus.RUNNING


def test_every_abandoned_record_is_closed_as_failed(schema_dsn: str) -> None:
    # Kilidin sahibi kapatır: yarıda kesilmiş el komutlarının kaydı da sonsuza dek açık kalmaz.
    log, history = PostgresJobLog(schema_dsn), PostgresJobHistory(schema_dsn)
    log.start("fire-update")
    log.start("compute-fire", "Muğla")
    log.succeed(log.start("osm-update"), 1)

    assert history.close_abandoned() == 2

    assert history.close_abandoned() == 0
    for name in ("fire-update", "compute-fire"):
        finished = history.records(name).last_finished
        assert finished is not None
        assert finished.status is RunStatus.FAILED
        assert "Yarım kaldı" in (finished.message or "")
    osm = history.records("osm-update").last_finished
    assert osm is not None
    assert osm.status is RunStatus.SUCCEEDED


def test_held_status_is_allowed_by_the_schema_but_unknown_ones_are_not(schema_dsn: str) -> None:
    with (
        psycopg.connect(schema_dsn) as connection,
        pytest.raises(psycopg.errors.CheckViolation, match="ck_job_runs_status"),
    ):
        connection.execute(
            "INSERT INTO job_runs (job_name, started_at, status) VALUES ('x', now(), 'paused')"
        )


def test_only_one_process_may_write_at_a_time(schema_dsn: str) -> None:
    first, second = PostgresWriteLock(schema_dsn), PostgresWriteLock(schema_dsn)
    assert first.holder() is None

    with first.hold("fire-update"):
        assert second.holder() == "fire-update"
        # Aynı iş de başka bir komut da bekletilir; ileti kimin yazdığını söyler.
        for name in ("fire-update", "compute-access"):
            with (
                pytest.raises(WriteInProgressError, match=r"fire-update, \d\d:\d\d UTC'den beri"),
                second.hold(name),
            ):
                pytest.fail("kilit iki sürece birden verildi")

    assert second.holder() is None
    with second.hold("compute-access"):
        assert first.holder() == "compute-access"


def test_lock_is_released_when_the_job_fails(schema_dsn: str) -> None:
    lock = PostgresWriteLock(schema_dsn)

    with pytest.raises(ZeroDivisionError), lock.hold("fire-update"):
        raise ZeroDivisionError

    assert lock.holder() is None


def _drop_lock_connections(dsn: str) -> None:
    """Veritabanı yeniden başlamış gibi: kilidi tutan oturum sonlandırılır."""
    with psycopg.connect(dsn, autocommit=True) as admin:
        admin.execute(
            "SELECT pg_terminate_backend(pid) FROM pg_locks "
            "WHERE locktype = 'advisory' AND pid <> pg_backend_pid()"
        )


def _wait_for_holder(lock: PostgresWriteLock, name: str | None) -> None:
    deadline = time.monotonic() + 5
    while lock.holder() != name and time.monotonic() < deadline:
        time.sleep(0.01)
    assert lock.holder() == name


def test_lock_survives_a_dropped_connection_by_reacquiring_it(schema_dsn: str) -> None:
    lock = PostgresWriteLock(schema_dsn, keepalive_s=0.1)
    other = PostgresWriteLock(schema_dsn)

    with lock.hold("osm-update"):
        _drop_lock_connections(schema_dsn)
        _wait_for_holder(other, "osm-update")  # yeniden alındı: başka süreç araya giremez
    assert other.holder() is None


def test_lock_taken_by_another_process_meanwhile_is_waited_for(schema_dsn: str) -> None:
    lock = PostgresWriteLock(schema_dsn, keepalive_s=0.5)
    other = PostgresWriteLock(schema_dsn)

    with lock.hold("osm-update"):
        _drop_lock_connections(schema_dsn)
        _wait_for_holder(other, None)
        with other.hold("compute-access"):
            time.sleep(1)  # ilk süreç en az bir kez yeniden almayı dener
            assert other.holder() == "compute-access"
        _wait_for_holder(other, "osm-update")


def test_unreachable_database_is_reported_before_any_work() -> None:
    lock = PostgresWriteLock("postgresql://tayers@127.0.0.1:1/tayers", connect_timeout_s=1)

    with pytest.raises(DataStoreUnavailableError, match="bağlanılamadı"), lock.hold("osm-update"):
        pytest.fail("kilitsiz çalıştı")
