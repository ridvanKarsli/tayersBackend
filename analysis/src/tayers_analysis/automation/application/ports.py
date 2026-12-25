"""Otomatik güncellemenin dış dünyayla sözleşmeleri."""

from __future__ import annotations

from collections.abc import Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from typing import Protocol

from tayers_analysis.automation.domain.disk import DiskUsage
from tayers_analysis.automation.domain.schedule import JobRecords
from tayers_analysis.fire.application.ports import FireImportSummary, FireReport


class JobHistory(Protocol):
    def records(self, job_name: str) -> JobRecords: ...

    def close_abandoned(self) -> int:
        """Süreci durduğu için ``running`` kalmış bütün kayıtları hatalı kapatır; kapatılan sayısı.

        Yalnızca yazma kilidinin sahibi çağırır: başka yazan yoksa süren iş de yoktur.
        """
        ...


class WriteLock(Protocol):
    """Arşive ve sonuç tablolarına aynı anda tek sürecin yazmasını sağlar."""

    def hold(self, name: str) -> AbstractContextManager[None]:
        """Kilidi alır, blok bitince bırakır; başkası tutuyorsa ``WriteInProgressError``."""
        ...

    def holder(self) -> str | None:
        """Kilidi tutan iş ya da komutun adı; kilit boşsa ``None``."""
        ...


class DiskMonitor(Protocol):
    def usage(self) -> Sequence[DiskUsage]: ...


class OutcomeKind(StrEnum):
    UPDATED = "güncellendi"
    UNCHANGED = "değişiklik yok"
    HELD = "bekletildi"


@dataclass(frozen=True, slots=True)
class Outcome:
    """Bir işin sonucu: tür, yapılan iş sayısı ve kullanıcıya gösterilecek satırlar."""

    kind: OutcomeKind
    items: int
    lines: tuple[str, ...] = ()


class Pipeline(Protocol):
    """Zamanlanabilir bir iş: girdiyi yeniler, gereken sonuçları yeniden hesaplar."""

    def run(self, *, approve: bool) -> Outcome:
        """Çalışır. ``approve``: kalite kapısı bu kez atlanır (insan onayı)."""
        ...


class FireHistoryImport(Protocol):
    def execute(self, *, force: bool = False, gated: bool = False) -> FireImportSummary: ...

    def data_end(self) -> date | None: ...

    def coverage_gaps(self) -> list[str]:
        """Standart arşiv ile hızlı ürün arasında kalan günler (açıklama satırları)."""
        ...


class FireComputation(Protocol):
    def is_ready(self) -> bool:
        """Puanlama için gereken yangın verisi yüklü mü."""
        ...

    def is_current(self, province: str) -> bool: ...

    def execute(self, province: str, *, gated: bool = False) -> FireReport:
        """İli hesaplar ve yayımlar (kapı açıksa kapıdan geçerek)."""
        ...


class ProvinceCatalog(Protocol):
    def computed_provinces(self) -> Sequence[str]: ...


class ProvinceStage(Protocol):
    """İl başına bir hesap aşaması (eşleştirme, çekirdek motor)."""

    def is_current(self, province: str) -> bool: ...

    def execute(self, province: str, *, gated: bool = False) -> object:
        """İli hesaplar ve yayımlar (kapı açıksa kapıdan geçerek)."""
        ...
