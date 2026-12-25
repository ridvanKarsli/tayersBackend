"""Zamanlanmış işlerin kurulumu: her iş, ``Container``'daki kullanım senaryolarından oluşur."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING

from tayers_analysis.archive.application.import_manual_file import (
    ImportManualFile,
    find_manual_source,
)
from tayers_analysis.archive.domain.archive import ArchiveReport
from tayers_analysis.automation.application import (
    archive_refresh,
    boundaries_update,
    fire_update,
    osm_update,
    tuik_update,
)
from tayers_analysis.automation.application.ports import Pipeline
from tayers_analysis.fire.infrastructure.fire_store import PostgresFireStore
from tayers_analysis.shared.infrastructure.system_clock import SystemClock
from tayers_analysis.sources.infrastructure.postgres_sources import PostgresSourceTables

if TYPE_CHECKING:
    from tayers_analysis.cli.composition import Container

_TERRAIN_SOURCES = ("worldcover", "corine", "copernicus_dem")

# TÜİK nüfus sonuçlarını her yıl şubat ayında yayımlar.
_TUIK_RELEASE_DAY = (2, 15)


class PipelineFactory:
    """Zamanlayıcının çalıştırdığı işleri adlarıyla üretir."""

    def __init__(self, container: Container, progress: Callable[[str], None]) -> None:
        self._container = container
        self._progress = progress

    def factories(self) -> dict[str, Callable[[], Pipeline]]:
        return {
            tuik_update.JOB_NAME: self._tuik,
            fire_update.JOB_NAME: self._fire,
            osm_update.JOB_NAME: self._osm,
            boundaries_update.JOB_NAME: self._boundaries,
            archive_refresh.JOB_NAME: self._terrain,
        }

    def _fetch(self, *source_ids: str) -> Callable[[], ArchiveReport]:
        """Verilen kaynaklardan ayarda tanımlı olanları arşivleyen iş adımı."""
        available = self._container.data_sources(self._progress)
        sources = [available[name] for name in source_ids if name in available]
        archive = self._container.archive_data_source(self._progress)
        return lambda: _merged([archive.execute(source) for source in sources])

    def _fire(self) -> Pipeline:
        container = self._container
        return fire_update.FireUpdate(
            fetch=self._fetch("firms"),
            history=container.import_fires(self._progress),
            fire=container.compute_fire(self._progress),
            provinces=PostgresFireStore(container.settings.db_dsn),
            today=_today,
            max_data_age_days=container.config().automation.fire_data_max_age_days,
            progress=self._progress,
        )

    def _osm(self) -> Pipeline:
        container = self._container
        return osm_update.OsmUpdate(
            fetch=self._fetch("osm"),
            prune=lambda: container.prune("osm"),
            settlements=container.match_settlements(self._progress),
            access=container.compute_access(self._progress),
            fire=container.compute_fire(self._progress),
            provinces=container.matchable_provinces,
            skipped=container.unmatchable_provinces,
            progress=self._progress,
        )

    def _terrain(self) -> Pipeline:
        return archive_refresh.ArchiveRefresh(
            "Orman ve arazi haritası",
            fetch=self._fetch(*_TERRAIN_SOURCES),
            tiles=self._container.render_tiles(self._progress),
            progress=self._progress,
        )

    def _boundaries(self) -> Pipeline:
        return boundaries_update.BoundariesUpdate(
            fetch=self._fetch("geoboundaries"),
            load=self._container.load_sources(self._progress).execute,
            progress=self._progress,
        )

    def _tuik(self) -> Pipeline:
        settings = self._container.settings
        inbox = _TuikInbox(settings.data_dir / "inbox", self._container.import_manual_file())
        tables = PostgresSourceTables(settings.db_dsn)

        def latest_complete_year() -> int | None:
            population, households = tables.latest_tuik_year(), tables.latest_household_year()
            if population is None or households is None:
                return None
            return min(population, households)

        return tuik_update.TuikUpdate(
            inbox=inbox.files,
            archive=inbox.archive,
            processed=inbox.mark_processed,
            load=self._container.load_sources(self._progress).execute,
            latest_year=latest_complete_year,
            today=_today,
            release_day=_TUIK_RELEASE_DAY,
            instructions=inbox.instructions,
            progress=self._progress,
        )


class _TuikInbox:
    """Elle indirilen TÜİK dosyalarının bırakıldığı klasörler."""

    def __init__(self, root: Path, importer: ImportManualFile) -> None:
        self._importer = importer
        self._population = find_manual_source("tuik")
        self._households = find_manual_source("tuik_hanehalki")
        self._folders = {
            root / "tuik": ("*.xls", self._population),
            root / "hanehalki": ("*.xlsx", self._households),
        }

    @property
    def instructions(self) -> str:
        return (
            f"Köy/mahalle nüfusları (inbox/tuik): {self._population.instructions} | "
            f"Hanehalkı büyüklüğü (inbox/hanehalki): {self._households.instructions}"
        )

    def files(self) -> list[Path]:
        return [
            file
            for folder, (pattern, _) in self._folders.items()
            if folder.is_dir()
            for file in sorted(folder.glob(pattern))
        ]

    def archive(self, file: Path) -> ArchiveReport:
        _, source = self._folders[file.parent]
        return self._importer.execute(source, file)

    @staticmethod
    def mark_processed(file: Path) -> None:
        target = file.parent / "islendi"
        target.mkdir(exist_ok=True)
        file.replace(target / file.name)


def _today() -> date:
    return SystemClock().now().date()


def _merged(reports: Sequence[ArchiveReport]) -> ArchiveReport:
    if len(reports) == 1:
        return reports[0]
    return ArchiveReport(
        source="+".join(r.source for r in reports),
        archived=tuple(e for r in reports for e in r.archived),
        duplicates=tuple(d for r in reports for d in r.duplicates),
        missing=tuple(m for r in reports for m in r.missing),
        failures=tuple(f for r in reports for f in r.failures),
    )
