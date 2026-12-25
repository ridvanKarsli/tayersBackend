"""``WriteLock`` portunun PostgreSQL uygulaması (danışma kilidi).

Kilit oturum düzeyindedir: blok boyunca bağlantı açık kalır; süreç çökerse bağlantıyla birlikte
kilit de kendiliğinden düşer, elle temizlik gerekmez. Kilidi tutanın adı oturumun
``application_name`` alanındadır; kilidi alamayan süreç kimin yazdığını oradan okur.

İş sürerken veritabanı yeniden başlarsa bağlantıyla kilit de düşer, iş ise sürer (indirme ve hesap
veritabanına bağlı değildir). O sırada ikinci bir süreç kilidi almasın diye bağlantı arka planda
düzenli yoklanır; koptuysa yeniden bağlanılıp kilit yeniden alınır.
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress
from datetime import UTC, datetime
from typing import Final

import psycopg

from tayers_analysis.shared.application.errors import (
    DataStoreUnavailableError,
    WriteInProgressError,
)

_KEY: Final = 0x544159455253  # ASCII "TAYERS"
_NAME_PREFIX: Final = "tayers: "
_HOLDER_SQL: Final = """
    SELECT a.application_name, a.backend_start
      FROM pg_locks l
      JOIN pg_stat_activity a ON a.pid = l.pid
     WHERE l.locktype = 'advisory' AND l.granted AND a.datname = current_database()
       AND l.classid::bigint * 4294967296 + l.objid::bigint = %s
"""

_Connection = psycopg.Connection[tuple[object, ...]]


class PostgresWriteLock:
    def __init__(self, dsn: str, connect_timeout_s: int = 5, keepalive_s: float = 30.0) -> None:
        self._dsn = dsn
        self._timeout = connect_timeout_s
        self._keepalive_s = keepalive_s

    @contextmanager
    def hold(self, name: str) -> Iterator[None]:
        def connect() -> _Connection:
            return self._connect(name)

        connection = connect()
        if not _try_lock(connection):
            busy = _holder(connection)
            connection.close()
            raise WriteInProgressError(_busy_message(busy))
        keeper = _LockKeeper(connect, connection, self._keepalive_s)
        keeper.start()
        try:
            yield
        finally:
            keeper.stop()
            keeper.release()

    def holder(self) -> str | None:
        with self._connect("jobs") as connection:
            found = _holder(connection)
        return None if found is None else found[0]

    def _connect(self, name: str) -> _Connection:
        try:
            return psycopg.connect(
                self._dsn,
                connect_timeout=self._timeout,
                autocommit=True,
                application_name=_NAME_PREFIX + name,
            )
        except psycopg.OperationalError as error:
            raise DataStoreUnavailableError(
                f"Veritabanına bağlanılamadı ya da bağlantı koptu: {error}"
            ) from error


class _LockKeeper:
    """Kilidin bağlantısını yoklar; koparsa yeniden bağlanıp kilidi yeniden alır."""

    def __init__(
        self, connect: Callable[[], _Connection], connection: _Connection, interval_s: float
    ) -> None:
        self._connect = connect
        self._connection = connection
        self._interval_s = interval_s
        self._stopped = threading.Event()
        self._guard = threading.Lock()
        self._thread = threading.Thread(target=self._loop, name="write-lock", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stopped.set()
        self._thread.join(timeout=self._interval_s + 5)

    def release(self) -> None:
        with self._guard, suppress(psycopg.Error):
            if not self._connection.closed:
                self._connection.execute("SELECT pg_advisory_unlock(%s::bigint)", (_KEY,))
            self._connection.close()

    def _loop(self) -> None:
        while not self._stopped.wait(self._interval_s):
            with self._guard:
                if self._alive():
                    continue
                with suppress(psycopg.Error):
                    self._connection.close()
                # Veritabanı yeniden başladıysa kilit kimsede değildir; yeniden alınır. Alınamazsa
                # (bu arada başka biri aldıysa) bir sonraki yoklamada yeniden denenir.
                with suppress(DataStoreUnavailableError, psycopg.Error):
                    connection = self._connect()
                    if _try_lock(connection):
                        self._connection = connection
                    else:
                        connection.close()

    def _alive(self) -> bool:
        if self._connection.closed:
            return False
        try:
            self._connection.execute("SELECT 1")
        except psycopg.Error:
            return False
        return True


def _try_lock(connection: _Connection) -> bool:
    row = connection.execute("SELECT pg_try_advisory_lock(%s::bigint)", (_KEY,)).fetchone()
    return bool(row and row[0])


def _holder(connection: _Connection) -> tuple[str, datetime | None] | None:
    row = connection.execute(_HOLDER_SQL, (_KEY,)).fetchone()
    if row is None:
        return None
    name, since = row
    return str(name).removeprefix(_NAME_PREFIX), since if isinstance(since, datetime) else None


def _busy_message(holder: tuple[str, datetime | None] | None) -> str:
    # Kilit, sorulduğu anda bırakılmış olabilir; o zaman sahibinin adı bilinmez.
    who = "başka bir işlem"
    if holder is not None:
        name, since = holder
        start = f", {since.astimezone(UTC):%H:%M} UTC'den beri" if since else ""
        who = f"başka bir işlem ({name}{start})"
    return f"Şu anda {who} yazıyor; bitince yeniden deneyin."
