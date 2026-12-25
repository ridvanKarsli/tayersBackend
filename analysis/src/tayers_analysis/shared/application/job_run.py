"""İş kaydı: kullanım senaryolarının sonucu ``job_runs`` tablosuna tek yerden yazılır."""

from __future__ import annotations

import traceback
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass

from tayers_analysis.shared.application.errors import PublishHeldError
from tayers_analysis.shared.application.ports import JobLog
from tayers_analysis.shared.domain.errors import TayersError


@dataclass(slots=True)
class JobRun:
    """Süren iş; ``items`` iş başarıyla bitince kayda geçer."""

    items: int = 0


@contextmanager
def recorded_run(log: JobLog, job_name: str, province: str | None = None) -> Iterator[JobRun]:
    """Blok hatasız biterse iş başarılı, kalite kapısında kalırsa bekletilmiş, yoksa hatalı kapanır.

    Hata her durumda aynen yükselir.
    """
    job_id = log.start(job_name, province)
    run = JobRun()
    try:
        yield run
    except PublishHeldError as held:
        log.hold(job_id, str(held))
        raise
    except Exception as error:
        log.fail(job_id, failure_text(error))
        raise
    log.succeed(job_id, run.items)


def failure_text(error: Exception) -> str:
    """Beklenen hatanın iletisi; yazılım hatasında yığın izi (ileti tek başına yer söylemez)."""
    if isinstance(error, TayersError):
        return str(error)
    return "".join(traceback.format_exception(error)).strip()
