"""Kaynak tablolarının portları."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Protocol

from tayers_analysis.sources.domain.boundaries import BoundaryRecord
from tayers_analysis.sources.domain.households import HouseholdSize
from tayers_analysis.sources.domain.tuik import RegisteredSettlement


class SourceTable(StrEnum):
    BOUNDARIES = "boundaries"
    TUIK = "tuik"
    HOUSEHOLDS = "households"


class BoundaryFileReader(Protocol):
    """geoBoundaries il (ADM1) ve ilçe (ADM2) dosyalarını okur."""

    def read_all(self, adm1: Path, adm2: Path) -> Sequence[BoundaryRecord]:
        """Bütün iller ve ilçeleri (ilçenin ili sınır içerme ile bulunur)."""
        ...


class TuikFileReader(Protocol):
    def read(self, path: Path) -> Sequence[RegisteredSettlement]: ...


class HouseholdFileReader(Protocol):
    """TÜİK il başına ortalama hanehalkı büyüklüğü tablosunu okur."""

    def read(self, path: Path) -> Sequence[HouseholdSize]: ...


class SourceTables(Protocol):
    """Kaynak tablolarına yazar ve hangi dosyalardan yüklendiklerini bilir."""

    def loaded_checksums(self, source: SourceTable) -> tuple[str, ...] | None:
        """Tabloya son yüklenen dosyaların SHA-256 özetleri; hiç yüklenmediyse ``None``."""
        ...

    def replace_boundaries(
        self, records: Sequence[BoundaryRecord], checksums: tuple[str, ...]
    ) -> int:
        """Sınır tablosunu tek işlemde yeniler; yazılan satır sayısı."""
        ...

    def replace_tuik(
        self, records: Sequence[RegisteredSettlement], checksums: tuple[str, ...]
    ) -> int:
        """TÜİK tablosunu tek işlemde yeniler; yazılan satır sayısı."""
        ...

    def replace_households(self, sizes: Sequence[HouseholdSize], checksums: tuple[str, ...]) -> int:
        """Hanehalkı büyüklüğü tablosunu tek işlemde yeniler; yazılan satır sayısı."""
        ...

    def unmatched_districts(self) -> list[tuple[str, str]]:
        """TÜİK'te olup sınır tablosunda bulunmayan (il, ilçe) çiftleri."""
        ...


class LoadOutcome(StrEnum):
    LOADED = "loaded"
    CURRENT = "current"  # Arşivdeki dosyalar zaten yüklü.


@dataclass(frozen=True, slots=True)
class SourceLoad:
    source: SourceTable
    outcome: LoadOutcome
    rows: int | None  # Yalnızca yüklendiyse.
    files: int


@dataclass(frozen=True, slots=True)
class LoadReport:
    """Bütün kaynakların yükleme özeti ve çapraz denetim."""

    loads: tuple[SourceLoad, ...]
    unmatched_districts: tuple[tuple[str, str], ...]  # TÜİK'te var, sınırda yok.
