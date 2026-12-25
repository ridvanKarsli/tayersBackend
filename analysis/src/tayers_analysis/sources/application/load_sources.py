"""Kullanım senaryosu: arşivdeki ham dosyaları kaynak tablolarına yüklemek.

Her kaynak tablosu, hangi dosyalardan yüklendiğini SHA-256 özetleriyle ``source_loads``'a yazar.
Arşivdeki en son dosyalar zaten yüklüyse kaynak atlanır; değiştiyse (yeni TÜİK yılı, yeniden
indirilmiş sınırlar) tablo tek işlemde yenilenir. Eşleştirme ve hesap komutları başlamadan
``ensure_current`` ile bunu kendiliğinden yapar; elle adım unutulamaz.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from tayers_analysis.archive.application import inputs as archive_inputs
from tayers_analysis.archive.application.catalog import ArchiveCatalog, ArchivedFile
from tayers_analysis.shared.application.errors import ConfigurationError
from tayers_analysis.shared.application.job_run import recorded_run
from tayers_analysis.shared.application.ports import JobLog
from tayers_analysis.sources.application.ports import (
    BoundaryFileReader,
    HouseholdFileReader,
    LoadOutcome,
    LoadReport,
    SourceLoad,
    SourceTable,
    SourceTables,
    TuikFileReader,
)
from tayers_analysis.sources.domain.households import HouseholdSize
from tayers_analysis.sources.domain.naming import BoundaryNaming
from tayers_analysis.sources.domain.tuik import RECORD_FORMAT, RegisteredSettlement

JOB_NAME = "load-sources"


@dataclass(frozen=True, slots=True)
class _Source:
    """Bir kaynak tablosu: dosyaları, yüklemeyi belirleyen özetler ve satır yazan yükleyici."""

    table: SourceTable
    files: tuple[ArchivedFile, ...]
    checksums: tuple[str, ...]
    load: Callable[[tuple[ArchivedFile, ...], tuple[str, ...]], int]


class LoadSources:
    """Sınır ve TÜİK kaynak tablolarını arşivle eşitler."""

    def __init__(  # noqa: PLR0913 - her biri ayrı bir port
        self,
        *,
        catalog: ArchiveCatalog,
        boundaries: BoundaryFileReader,
        tuik: TuikFileReader,
        households: HouseholdFileReader,
        tables: SourceTables,
        job_log: JobLog,
        naming: BoundaryNaming,
        progress: Callable[[str], None] = lambda _: None,
    ) -> None:
        self._catalog = catalog
        self._boundaries = boundaries
        self._tuik = tuik
        self._households = households
        self._tables = tables
        self._job_log = job_log
        self._naming = naming
        self._progress = progress

    def execute(self, *, force: bool = False) -> LoadReport:
        """Bütün kaynakları eşitler; ``force`` güncel olanları da yeniden yükler.

        İş kaydı yalnızca yüklenecek bir şey varsa açılır: hesaplar bunu her il için çağırır.
        """
        sources = self._sources()
        stale = [
            source
            for source in sources
            if force or self._tables.loaded_checksums(source.table) != source.checksums
        ]
        rows: dict[SourceTable, int] = {}
        if stale:
            with recorded_run(self._job_log, JOB_NAME) as run:
                for source in stale:
                    rows[source.table] = source.load(source.files, source.checksums)
                run.items = sum(rows.values())
        loads = tuple(
            SourceLoad(
                source.table,
                LoadOutcome.LOADED if source.table in rows else LoadOutcome.CURRENT,
                rows.get(source.table),
                len(source.files),
            )
            for source in sources
        )
        return LoadReport(loads, tuple(self._tables.unmatched_districts()))

    def ensure_current(self) -> None:
        report = self.execute()
        for load in report.loads:
            if load.outcome is LoadOutcome.LOADED:
                self._progress(f"Kaynak tablosu yenilendi: {_LABELS[load.source]} ({load.rows})")
        if report.unmatched_districts:
            self._progress(unmatched_message(report.unmatched_districts))

    def _sources(self) -> list[_Source]:
        boundaries = archive_inputs.boundary_files(self._catalog)
        tuik = archive_inputs.tuik_files(self._catalog)
        households = archive_inputs.household_files(self._catalog)
        sources = [
            _Source(
                SourceTable.BOUNDARIES,
                boundaries,
                _checksums(boundaries, self._naming.fingerprint()),
                self._load_boundaries,
            ),
            _Source(SourceTable.TUIK, tuik, _checksums(tuik, RECORD_FORMAT), self._load_tuik),
        ]
        if households:
            sources.append(
                _Source(
                    SourceTable.HOUSEHOLDS,
                    households,
                    _checksums(households),
                    self._load_households,
                )
            )
        return sources

    def _load_boundaries(self, files: tuple[ArchivedFile, ...], checksums: tuple[str, ...]) -> int:
        self._progress("İl ve ilçe sınırları veritabanına yükleniyor")
        adm1, adm2 = (self._catalog.absolute_path(file) for file in files)
        try:
            records = self._naming.canonical(self._boundaries.read_all(adm1, adm2))
        except ValueError as error:
            raise ConfigurationError(str(error)) from error
        return self._tables.replace_boundaries(records, checksums)

    def _load_tuik(self, files: tuple[ArchivedFile, ...], checksums: tuple[str, ...]) -> int:
        self._progress(f"TÜİK kayıtları veritabanına yükleniyor ({len(files)} dosya)")
        records = self._merged(files)
        if not records:
            raise ConfigurationError("TÜİK dosyalarında okunabilir kayıt yok.")
        return self._tables.replace_tuik(records, checksums)

    def _load_households(self, files: tuple[ArchivedFile, ...], checksums: tuple[str, ...]) -> int:
        self._progress(f"Hanehalkı büyüklükleri veritabanına yükleniyor ({len(files)} dosya)")
        merged: dict[tuple[int, str], HouseholdSize] = {}
        for archived in files:  # Arşivlenme sırasıyla: sonraki dosya öncekini geçersiz kılar.
            for size in self._households.read(self._catalog.absolute_path(archived)):
                merged[(size.year, size.province)] = size
        return self._tables.replace_households(
            sorted(merged.values(), key=lambda s: (s.year, s.province)), checksums
        )

    def _merged(self, files: Sequence[ArchivedFile]) -> list[RegisteredSettlement]:
        """Bütün dosyaların kayıtları birleştirilir.

        Aynı yıl, tür ve kod birden çok dosyada varsa en son arşivlenen geçerlidir (aynı gün
        düzeltilip yeniden içe aktarılan ``ad-2.xls`` gibi). Köy ve mahalle kodları ayrı
        numaralandığından tür anahtara dahildir.
        """
        merged: dict[tuple[int, str], RegisteredSettlement] = {}
        for archived in files:  # Arşivlenme sırasıyla.
            for record in self._tuik.read(self._catalog.absolute_path(archived)):
                merged[(record.year, record.key)] = record  # Tür + kod.
        return sorted(merged.values(), key=lambda r: (r.year, r.kind.value, r.tuik_code))


_LABELS = {
    SourceTable.BOUNDARIES: "il ve ilçe sınırları",
    SourceTable.TUIK: "TÜİK kayıtları",
    SourceTable.HOUSEHOLDS: "hanehalkı büyüklükleri",
}

_SHOWN_UNMATCHED = 10


def unmatched_message(unmatched: tuple[tuple[str, str], ...]) -> str:
    """Kalan ad uyumsuzlukları için uyarı (bu illerin eşleştirmesi ilçe hatası verir)."""
    shown = ", ".join(f"{p}/{d}" for p, d in unmatched[:_SHOWN_UNMATCHED])
    more = (
        f" ve {len(unmatched) - _SHOWN_UNMATCHED} tane daha"
        if len(unmatched) > _SHOWN_UNMATCHED
        else ""
    )
    return (
        f"UYARI: {len(unmatched)} TÜİK ilçesi sınır tablosunda yok: {shown}{more}. "
        "config.yaml → data_sources.geoboundaries.district_aliases'a ekleyin."
    )


def _checksums(files: Sequence[ArchivedFile], *extra: str) -> tuple[str, ...]:
    return tuple(sorted((*(f.checksum for f in files), *extra)))
