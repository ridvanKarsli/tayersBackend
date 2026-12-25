"""Yangın modülü kullanım senaryoları; dış dünya sahte, domain gerçek."""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from tayers_analysis.archive.application.catalog import ArchivedFile, files_version
from tayers_analysis.archive.domain.firms import DateRange, FirmsAvailability
from tayers_analysis.fire.application.compute_fire_exposure import (
    _ALGORITHM,
    JOB_NAME,
    ComputeFireExposure,
    FireDependencies,
    counted_products,
)
from tayers_analysis.fire.application.import_fire_history import ImportFireHistory
from tayers_analysis.fire.application.ports import (
    ExposureBatch,
    ExposureMeter,
    FireDetection,
    FireReport,
    FireSite,
    FireState,
    FirmsReading,
)
from tayers_analysis.fire.application.risk_rules import published_rules
from tayers_analysis.fire.domain.history import HistoryWindow
from tayers_analysis.fire.domain.series import ProductSpan
from tayers_analysis.shared.application.errors import ConfigurationError, PublishHeldError
from tayers_analysis.shared.application.ports import AdminBoundaries, ForestGrid, LandCoverWeights
from tayers_analysis.shared.domain.geo import BoundingBox, Coordinate
from tayers_analysis.shared.infrastructure.config.yaml_config_loader import load_analysis_config
from tests.conftest import REPO_CONFIG_PATH
from tests.fakes import JobLogSpy, SourceGuardSpy

_REPO_CONFIG = load_analysis_config(REPO_CONFIG_PATH)
# Bu dosyanın senaryoları tek ürünlü seriyle (MODIS) yazıldı; çok uydulu seri ayrıca sınanır.
CONFIG = _REPO_CONFIG.model_copy(
    update={
        "fire_history": _REPO_CONFIG.fire_history.model_copy(
            update={"firms_products": ["MODIS_SP"]}
        )
    }
)
AT = datetime(2026, 10, 30, 21, tzinfo=UTC)


def archived(source: str, name: str, checksum: str = "a") -> ArchivedFile:
    return ArchivedFile(source, f"raw/{source}/2026-10-30/{name}", checksum * 64, AT)


FILES = {
    "geoboundaries": [
        archived("geoboundaries", "geoBoundaries-TUR-ADM1.geojson", "b"),
        archived("geoboundaries", "geoBoundaries-TUR-ADM2.geojson", "c"),
    ],
    "worldcover": [archived("worldcover", "N36E027.tif", "d")],
    "corine": [archived("corine", "CLC2018_N36E027.tif", "c")],
    "firms": [
        archived("firms", "MODIS_SP_TUR_2012.csv", "e"),
        archived("firms", "MODIS_SP_TUR_2011.csv", "f"),
        archived("firms", "MODIS_SP_TUR_2013_partial.csv", "4"),
        archived("firms", "VIIRS_SNPP_SP_TUR_2012.csv", "1"),
        archived("firms", "MODIS_NRT_TUR_2013-07.csv", "5"),
        archived("firms", "FIRMS_AVAILABILITY.csv", "6"),
        archived("firms", "MODIS_SP_2011.csv", "2"),  # eski, yalnızca Muğla alanı: yok sayılır
        archived("firms", "MODIS_SP_TUR_notes.txt", "3"),
    ],
}


@dataclass
class Catalog:
    files: dict[str, list[ArchivedFile]] = field(default_factory=lambda: dict(FILES))

    def latest_files(self, source: str) -> Sequence[ArchivedFile]:
        return self.files.get(source, [])

    def absolute_path(self, file: ArchivedFile) -> Path:
        return Path("/data") / file.file_path


@dataclass
class History:
    written: dict[str, list[FireDetection]] = field(default_factory=dict)
    detections: dict[int, int] = field(default_factory=lambda: {1: 10, 2: 0})
    asked: list[tuple[str, float, HistoryWindow, tuple[str, ...]]] = field(default_factory=list)
    loaded: tuple[date, date] | None = (date(2011, 1, 1), date(2025, 12, 31))
    counts: dict[str, int] = field(default_factory=dict)
    version: str | None = None
    minimums: dict[str, int] = field(default_factory=dict)

    def loaded_range(self, products: Sequence[str]) -> tuple[date, date] | None:
        return self.loaded

    def replace_firms(
        self, product: str, detections: Iterable[FireDetection], minimum: int = 0
    ) -> int:
        rows = list(detections)
        self.minimums[product] = minimum
        if len(rows) < minimum:
            raise PublishHeldError([f"{product} düştü"])
        self.written[product] = rows
        return len(rows)

    def count(self, product: str) -> int:
        return self.counts.get(product, 0)

    def loaded_version(self) -> str | None:
        return self.version

    def record_version(self, version: str, rows: int) -> None:
        self.version = version

    def detections_near(
        self, province: str, radius_m: float, window: HistoryWindow, spans: Sequence[ProductSpan]
    ) -> Mapping[int, int]:
        self.asked.append((province, radius_m, window, tuple(spans)))
        return self.detections


GROUND = Coordinate(28.0, 37.0)
PLANT = Coordinate(27.8, 37.3)  # Termik santral: SP'de type = 2.
NEAR_PLANT = Coordinate(27.805, 37.3)  # ~440 m doğusu.
LONE_STATIC = Coordinate(29.0, 38.0)

ROWS: dict[str, list[FirmsReading]] = {
    "MODIS_SP_TUR_2011.csv": [FirmsReading(date(2011, 8, 1), GROUND, 0)],
    "MODIS_SP_TUR_2012.csv": [
        FirmsReading(date(2012, 8, 1), GROUND, 0),
        *(FirmsReading(date(2012, 8, day), PLANT, 2) for day in range(2, 7)),  # kalıcı kaynak
        FirmsReading(date(2012, 9, 1), LONE_STATIC, 2),  # tek seferlik: maskelenmez
    ],
    "MODIS_SP_TUR_2013_partial.csv": [FirmsReading(date(2013, 6, 30), GROUND, 0)],
    "VIIRS_SNPP_SP_TUR_2012.csv": [FirmsReading(date(2012, 8, 1), GROUND, 0)],
    "MODIS_NRT_TUR_2013-07.csv": [
        FirmsReading(date(2013, 6, 30), GROUND, None),  # SP'de de var: sayılmaz.
        FirmsReading(date(2013, 7, 1), GROUND, None),
        FirmsReading(date(2013, 7, 2), NEAR_PLANT, None),  # santral: sayılmaz.
        FirmsReading(date(2013, 7, 3), LONE_STATIC, None),  # tek seferlik kaynağın yanı: sayılır
    ],
}

AVAILABILITY = FirmsAvailability(
    {
        "MODIS_SP": DateRange(date(2000, 11, 1), date(2013, 6, 30)),
        "MODIS_NRT": DateRange(date(2013, 1, 1), date(2013, 7, 31)),
    }
)


@dataclass
class Reader:
    read_files: list[str] = field(default_factory=list)
    available: FirmsAvailability = AVAILABILITY

    def read(self, path: Path) -> Iterable[FirmsReading]:
        self.read_files.append(path.name)
        yield from ROWS[path.name]

    def availability(self, path: Path) -> FirmsAvailability:
        assert path.name == "FIRMS_AVAILABILITY.csv"
        return self.available


def importer(
    history: History,
    reader: Reader,
    jobs: JobLogSpy,
    catalog: Catalog | None = None,
    **kwargs: object,
) -> ImportFireHistory:
    progress = kwargs.pop("progress", lambda _: None)
    fire_history = kwargs.pop("fire_history", CONFIG.fire_history)
    assert not kwargs
    return ImportFireHistory(
        catalog=catalog or Catalog(),
        reader=reader,
        store=history,
        job_log=jobs,
        firms=CONFIG.data_sources.firms,
        history=fire_history,  # type: ignore[arg-type]
        gate=CONFIG.automation.publish_gate,
        progress=progress,  # type: ignore[arg-type]
    )


def test_import_merges_standard_and_near_real_time_without_double_counting() -> None:
    history, reader, jobs = History(), Reader(), JobLogSpy()
    progress: list[str] = []

    summary = importer(history, reader, jobs, progress=progress.append).execute()

    assert reader.read_files == [
        "MODIS_SP_TUR_2011.csv",
        "MODIS_SP_TUR_2012.csv",
        "MODIS_SP_TUR_2013_partial.csv",
        "VIIRS_SNPP_SP_TUR_2012.csv",
        "MODIS_NRT_TUR_2013-07.csv",
    ]
    assert [d.day for d in history.written["MODIS_SP"]] == [
        date(2011, 8, 1),
        date(2012, 8, 1),
        date(2013, 6, 30),
    ]  # santral (type = 2) yazılmadı
    assert [d.day for d in history.written["MODIS_NRT"]] == [date(2013, 7, 1), date(2013, 7, 3)]
    assert summary.loaded
    assert summary.detections == {"MODIS_SP": 3, "VIIRS_SNPP_SP": 1, "MODIS_NRT": 2}
    assert summary.periods["MODIS_SP"] == ("2011", "2013")
    assert summary.periods["MODIS_NRT"] == ("2013-07", "2013-07")
    assert summary.standard_end == {"MODIS_SP": date(2013, 6, 30)}
    assert summary.excluded_static == {"MODIS_NRT": 1}
    assert jobs.calls == [("start", "import-fires", None), ("succeed", 6)]
    assert progress[0] == "MODIS_SP: 2011 – 2013 (3 dosya)"
    assert history.version is not None


def test_import_skips_when_table_matches_the_archive() -> None:
    history, jobs = History(), JobLogSpy()
    importer(history, Reader(), jobs).execute()
    jobs.calls.clear()
    history.written.clear()

    assert importer(history, Reader(), jobs).is_current()
    summary = importer(history, Reader(), jobs).execute()

    assert not summary.loaded
    assert history.written == {}
    assert jobs.calls == []
    assert importer(history, Reader(), jobs).execute(force=True).loaded


def test_new_archive_file_makes_the_table_stale() -> None:
    history = History()
    importer(history, Reader(), JobLogSpy()).execute()
    catalog = Catalog()
    renewed = archived("firms", "MODIS_NRT_TUR_2013-07.csv", "9")  # aynı ad, yeni içerik
    catalog.files["firms"] = [
        renewed if f.file_name == renewed.file_name else f for f in FILES["firms"]
    ]

    assert not importer(history, Reader(), JobLogSpy(), catalog).is_current()


def test_gated_import_holds_a_standard_product_whose_count_collapsed() -> None:
    history, jobs = History(counts={"MODIS_SP": 100}), JobLogSpy()

    with pytest.raises(PublishHeldError):
        importer(history, Reader(), jobs).execute(gated=True)

    assert history.minimums["MODIS_SP"] == 98  # %2 düşüşe kadar kabul
    assert "MODIS_SP" not in history.written
    assert history.version is None  # yarım yükleme "güncel" sayılmaz
    assert jobs.calls[-1][0] == "hold"


def test_ungated_import_has_no_minimum() -> None:
    history = History(counts={"MODIS_SP": 100})

    importer(history, Reader(), JobLogSpy()).execute()

    assert history.minimums["MODIS_SP"] == 0


def test_near_real_time_needs_the_availability_file() -> None:
    catalog = Catalog()
    catalog.files["firms"] = [f for f in FILES["firms"] if "AVAILABILITY" not in f.file_name]

    with pytest.raises(ConfigurationError, match="veri kapsamı"):
        importer(History(), Reader(), JobLogSpy(), catalog).execute()


def test_import_without_firms_files_explains_what_to_run() -> None:
    with pytest.raises(ConfigurationError, match="tayers fetch firms"):
        importer(History(), Reader(), JobLogSpy(), Catalog({"firms": []})).execute()


PATH_FORESTED = (Coordinate(28.0, 37.0), Coordinate(28.1, 37.0))
PATH_OPEN = (Coordinate(28.0, 37.0), Coordinate(27.9, 37.0))


def site(  # noqa: PLR0913 - test verisi
    settlement_id: int,
    footprint: str,
    *,
    exits: int | None,
    paths: tuple[tuple[Coordinate, ...], ...],
    population: int | None = 270,
    capacity: int | None = 600,
    deficit: bool | None = None,
) -> FireSite:
    return FireSite(
        settlement_id,
        f"Köy {settlement_id}",
        "Ula",
        Coordinate(28.0, 37.0),
        footprint,
        population,
        exits,
        deficit,
        capacity,
        paths,
        "erisim-v1",
    )


@dataclass
class Meter:
    """Alan adına göre sabit ölçümler: ORMAN ormanlı, ACIK ormansız, BOS veri yok."""

    def surrounding_forest_ratio(self, footprint_wkt: str, radius_m: float) -> float | None:
        assert radius_m == 1000
        return {"ORMAN": 0.6, "ACIK": 0.1}.get(footprint_wkt)

    def forest_near_edge(
        self, footprint_wkt: str, distance_m: float, cell_min_ratio: float, cell_min_share: float
    ) -> bool | None:
        assert (distance_m, cell_min_ratio, cell_min_share) == (200, 0.5, 0.5)
        return {"ORMAN": True, "ACIK": False}.get(footprint_wkt)

    def corridor_forest_ratio(
        self, path: Sequence[Coordinate], length_m: float, width_m: float
    ) -> float | None:
        assert (length_m, width_m) == (5000, 100)
        return 0.7 if path == PATH_FORESTED else 0.05

    def buffer_area_km2(self, footprint_wkt: str, radius_m: float) -> float:
        assert radius_m == 5000
        return 0.0 if footprint_wkt == "BOS" else 100.0


@dataclass
class Meters:
    grids: list[ForestGrid] = field(default_factory=list)

    def build(self, grid: ForestGrid) -> ExposureMeter:
        self.grids.append(grid)
        return Meter()


@dataclass
class Grid:
    def ratio_around(self, point: Coordinate, radius_m: float) -> float | None:
        return None

    def cells_within(self, area_wkt: str) -> Sequence[tuple[float, float]]:
        return []


@dataclass
class ForestSource:
    loads: list[tuple[BoundingBox, str]] = field(default_factory=list)
    land_cover: list[LandCoverWeights | None] = field(default_factory=list)

    def load(  # noqa: PLR0913 - portun imzası
        self,
        tiles: Sequence[Path],
        area: BoundingBox,
        forest_classes: Sequence[int],
        aggregation_pixels: int,
        cache_key: str,
        *,
        land_cover: LandCoverWeights | None = None,
    ) -> ForestGrid:
        self.loads.append((area, cache_key))
        self.land_cover.append(land_cover)
        return Grid()


@dataclass
class Box:
    def contains(self, point: Coordinate) -> bool:
        return True

    def is_near(self, point: Coordinate) -> bool:
        return True

    @property
    def bounds(self) -> BoundingBox:
        return BoundingBox(27.9, 36.9, 28.1, 37.1)

    @property
    def wkt(self) -> str:
        return "MULTIPOLYGON EMPTY"

    @property
    def center(self) -> Coordinate:
        return Coordinate(28.0, 37.0)


@dataclass
class Boundaries:
    def read_province(self, province: str, search_buffer_m: float) -> AdminBoundaries:
        return AdminBoundaries(province, Box(), {"Ula": Box()})


@dataclass
class Store:
    sites_: list[FireSite] = field(default_factory=list)
    previous: dict[int, str] = field(default_factory=dict)
    fire_state: FireState = FireState(frozenset(), frozenset(), 0)
    batches: list[ExposureBatch] = field(default_factory=list)
    path_length: list[float] = field(default_factory=list)

    def sites(self, province: str, path_length_m: float) -> Sequence[FireSite]:
        self.path_length.append(path_length_m)
        return self.sites_ if province == "Muğla" else []

    def computed_provinces(self) -> Sequence[str]:
        return ["Muğla"]

    def state(self, province: str) -> FireState:
        return self.fire_state

    def published_classes(self, province: str) -> Mapping[int, str]:
        assert province == "Muğla"
        return self.previous

    def save(self, batch: ExposureBatch) -> None:
        self.batches.append(batch)


@dataclass
class Clock:
    def now(self) -> datetime:
        return AT


@dataclass
class Reports:
    written: list[FireReport] = field(default_factory=list)

    def write(self, report: FireReport) -> Sequence[Path]:
        self.written.append(report)
        return []


@dataclass
class World:
    store: Store = field(default_factory=Store)
    history: History = field(default_factory=History)
    forest: ForestSource = field(default_factory=ForestSource)
    meters: Meters = field(default_factory=Meters)
    catalog: Catalog = field(default_factory=Catalog)
    jobs: JobLogSpy = field(default_factory=JobLogSpy)
    reports: Reports = field(default_factory=Reports)
    progress: list[str] = field(default_factory=list)
    sources: SourceGuardSpy = field(default_factory=SourceGuardSpy)

    def use_case(self) -> ComputeFireExposure:
        dependencies = FireDependencies(
            catalog=self.catalog,
            boundaries=Boundaries(),
            forest=self.forest,
            meters=self.meters,
            store=self.store,
            history=self.history,
            job_log=self.jobs,
            reports=self.reports,
            clock=Clock(),
            sources=self.sources,
        )
        return ComputeFireExposure(dependencies, CONFIG, self.progress.append)


def standard_sites() -> list[FireSite]:
    return [
        # 1: ormanlı, iki çıkış (biri ormanlı), hane sayısına göre yetersiz
        site(1, "ORMAN", exits=2, paths=(PATH_FORESTED, PATH_OPEN), deficit=True),
        # 2: ormanlı, tek ve ormanlı çıkış, nüfusu bilinmiyor
        site(2, "ORMAN", exits=1, paths=(PATH_FORESTED,), population=None),
        # 3: ormansız: ölçülür ama puanlanmaz
        site(3, "ACIK", exits=3, paths=(PATH_OPEN, PATH_OPEN, PATH_OPEN)),
        # 4: ormanlı ama çekirdek motorda değerlendirilemedi
        site(4, "ORMAN", exits=None, paths=(), capacity=None),
        # 5: orman verisi yok
        site(5, "BOS", exits=1, paths=(PATH_OPEN,)),
    ]


def test_measures_scores_and_saves_the_province() -> None:
    world = World(store=Store(standard_sites()))

    report = world.use_case().execute("Muğla")

    (batch,) = world.store.batches
    records = {r.settlement_id: r for r in batch.records}
    assert batch.history_cutoff == date(2026, 10, 30)
    assert batch.config_version == CONFIG.config_version
    assert batch.rules == published_rules(CONFIG)
    one, two, three, four, five = (records[n] for n in range(1, 6))
    assert (one.forest_contact, one.forest_exits, one.non_forest_exits) == (True, 1, 1)
    assert one.exit_forest_ratio == 0.05  # en iyi (en az ormanlı) çıkış
    assert one.pop_per_capacity == pytest.approx(270 / 600)
    assert (one.fires_10y_count, one.fires_10y_density) == (10, 0.1)
    assert one.exits == 2  # ölçümün dayandığı çıkış sayısı sonuçla birlikte saklanır
    assert one.exit_forest_ratios == (0.7, 0.05)  # çıkış sırasıyla
    assert four.exit_forest_ratios == ()
    assert (two.forest_exits, two.non_forest_exits, two.pop_per_capacity) == (1, 0, None)
    assert not three.forest_contact
    assert (four.forest_contact, four.exits, four.non_forest_exits) == (True, None, None)
    assert (five.forest_ratio_1km, five.forest_contact, five.fires_10y_density) == (
        None,
        False,
        0.0,
    )

    assert set(batch.scores) == {1, 2}
    assert batch.scores[2].risk_class in {"Yüksek", "Çok yüksek"}  # tek çıkış
    assert batch.scores[2].breakdown.exits == 45.0
    assert batch.scores[2].breakdown.capacity is None  # hane sayısı bilinmiyor
    assert batch.scores[1].breakdown.capacity == CONFIG.risk_score.points.capacity_deficit
    assert world.store.path_length == [5000.0]
    s = report.summary
    assert (s.settlements, s.forest_contact, s.scored, s.unscored_contact) == (5, 3, 2, 1)
    assert s.single_exit == 1
    assert s.history_window == HistoryWindow(date(2016, 10, 30), date(2026, 10, 30))
    assert s.history_data_end == date(2026, 1, 1)  # yüklenmiş son tespit + 1 gün
    assert s.firms_products == ("MODIS_SP", "MODIS_NRT")  # SP'nin ardını NRT doldurur
    assert world.history.asked[0][1:] == (
        5000.0,
        s.history_window,
        (ProductSpan("MODIS_SP", None, None), ProductSpan("MODIS_NRT", None, None)),
    )
    assert world.jobs.calls == [("start", JOB_NAME, "Muğla"), ("succeed", 5)]
    assert world.reports.written == [report]
    assert world.progress[-1].startswith("Kaydediliyor")


def test_reuses_the_forest_grid_of_the_core_engine() -> None:
    world = World(store=Store(standard_sites()))

    world.use_case().execute("Muğla")

    ((area, key),) = world.forest.loads
    expected = BoundingBox(27.9, 36.9, 28.1, 37.1).expanded_by_km(
        CONFIG.road_graph.subgraph_radius_km
    )
    assert area == expected
    assert key == files_version(FILES["worldcover"])
    # Yangına yatkınlık ağırlıkları CORINE karolarıyla verilir.
    (weights,) = world.forest.land_cover
    assert weights is not None
    assert [p.name for p in weights.tiles] == ["CLC2018_N36E027.tif"]
    assert weights.class_weights[312] == 1.0
    assert 222 not in weights.class_weights


def test_province_without_core_engine_results_explains_what_to_run() -> None:
    world = World()

    with pytest.raises(ConfigurationError, match="tayers compute-access Aydın"):
        world.use_case().execute("Aydın")
    assert world.jobs.calls[-1][0] == "fail"


def test_stale_core_engine_results_without_exit_paths_are_refused() -> None:
    stale = site(1, "ORMAN", exits=3, paths=())  # V2 öncesi çekirdek motor sonucu
    world = World(store=Store([stale]))

    with pytest.raises(ConfigurationError, match="çıkış yolları eksik.*compute-access Muğla"):
        world.use_case().execute("Muğla")
    assert world.store.batches == []


def test_fires_must_be_imported_before_scoring() -> None:
    world = World(store=Store(standard_sites()), history=History(loaded=None))

    with pytest.raises(ConfigurationError, match="tayers import-fires"):
        world.use_case().execute("Muğla")
    assert world.store.batches == []


def test_settlement_without_any_exit_is_at_least_high() -> None:
    sites = [
        site(1, "ORMAN", exits=0, paths=(), capacity=0),
        *(site(n, "ORMAN", exits=2, paths=(PATH_OPEN, PATH_OPEN)) for n in (2, 3, 4)),
    ]
    world = World(store=Store(sites))

    report = world.use_case().execute("Muğla")

    assert report.scores[1].score >= 50


def test_gated_run_holds_when_too_many_classes_change() -> None:
    world = World(store=Store(standard_sites(), previous={1: "Düşük", 2: "Düşük"}))

    with pytest.raises(PublishHeldError, match="risk sınıfı"):
        world.use_case().execute("Muğla", gated=True)

    assert world.store.batches == []  # yazılmadı
    assert world.jobs.calls[-1][0] == "hold"
    assert world.reports.written == []


@pytest.mark.parametrize(
    ("data_version", "config_version", "guarded"),
    [
        (f"{_ALGORITHM}-eski", CONFIG.config_version, True),
        (f"{_ALGORITHM}-eski", "2026.10.13", False),
        (f"{_ALGORITHM - 1}-eski", CONFIG.config_version, False),
        ("eski", CONFIG.config_version, False),  # hesap numarası yazılmadan önceki sürümler
    ],
)
def test_gate_only_guards_against_changed_inputs(
    data_version: str, config_version: str, guarded: bool
) -> None:
    # Ayar ya da hesap değişince sınıfların değişmesi beklenir; kapı bütün ülkeyi bekletmemeli.
    world = World(store=Store(standard_sites(), previous={1: "Düşük", 2: "Düşük"}))
    world.store.fire_state = FireState(
        frozenset(), frozenset({(data_version, config_version, date(2026, 10, 1))}), 0
    )

    if guarded:
        with pytest.raises(PublishHeldError):
            world.use_case().execute("Muğla", gated=True)
    else:
        world.use_case().execute("Muğla", gated=True)

    assert len(world.store.batches) == (0 if guarded else 1)


def test_scoring_is_ready_once_fire_data_is_loaded() -> None:
    assert World().use_case().is_ready()
    assert not World(history=History(loaded=None)).use_case().is_ready()


def test_gate_is_skipped_without_gated_flag_and_on_first_run() -> None:
    changed = World(store=Store(standard_sites(), previous={1: "Düşük", 2: "Düşük"}))
    first = World(store=Store(standard_sites()))

    changed.use_case().execute("Muğla")
    first.use_case().execute("Muğla", gated=True)

    assert len(changed.store.batches) == len(first.store.batches) == 1


def test_province_is_current_only_with_the_same_inputs() -> None:
    world = World(store=Store(standard_sites()))
    world.use_case().execute("Muğla")
    (batch,) = world.store.batches
    stored = (batch.data_version, batch.config_version, batch.history_cutoff)
    world.store.fire_state = FireState(frozenset({"erisim-v1"}), frozenset({stored}), 0)
    use_case = world.use_case()

    assert use_case.is_current("Muğla")

    older = (f"{_ALGORITHM - 1}{batch.data_version[1:]}", *stored[1:])
    world.store.fire_state = FireState(frozenset({"erisim-v1"}), frozenset({older}), 0)
    assert not use_case.is_current("Muğla")  # hesap kodu değişti
    world.store.fire_state = FireState(frozenset({"erisim-v2"}), frozenset({stored}), 0)
    assert not use_case.is_current("Muğla")  # çekirdek motor yeniden hesaplandı
    world.store.fire_state = FireState(frozenset({"erisim-v1"}), frozenset({stored}), 3)
    assert not use_case.is_current("Muğla")  # yangın sonucu olmayan yeni yerleşimler
    world.history.loaded = (date(2011, 1, 1), date(2026, 10, 29))
    world.store.fire_state = FireState(frozenset({"erisim-v1"}), frozenset({stored}), 0)
    assert not use_case.is_current("Muğla")  # yangın tablosuna yeni tespit geldi


def test_province_without_core_engine_results_needs_nothing() -> None:
    assert World().use_case().is_current("Aydın")


def test_data_end_is_the_last_day_of_the_counted_near_real_time_product() -> None:
    assert importer(History(), Reader(), JobLogSpy()).data_end() == date(2013, 7, 31)  # MODIS_NRT
    only_sp = Reader(available=FirmsAvailability({"MODIS_SP": AVAILABILITY.ranges["MODIS_SP"]}))
    assert importer(History(), only_sp, JobLogSpy()).data_end() == date(2013, 6, 30)
    catalog = Catalog()
    catalog.files["firms"] = [f for f in FILES["firms"] if "AVAILABILITY" not in f.file_name]
    assert importer(History(), Reader(), JobLogSpy(), catalog).data_end() is None


def test_coverage_gap_between_standard_and_near_real_time_is_reported() -> None:
    assert importer(History(), Reader(), JobLogSpy()).coverage_gaps() == []  # NRT SP'yi örtüyor
    late = Reader(
        available=FirmsAvailability(
            {
                "MODIS_SP": DateRange(date(2000, 11, 1), date(2013, 6, 30)),
                "MODIS_NRT": DateRange(date(2013, 7, 4), date(2013, 7, 31)),
            }
        )
    )

    (gap,) = importer(History(), late, JobLogSpy()).coverage_gaps()

    assert "3 gün sayılamıyor" in gap


def test_freshness_follows_the_active_satellite_of_the_series() -> None:
    series = CONFIG.fire_history.model_copy(
        update={"firms_products": ["VIIRS_SNPP_SP", "VIIRS_NOAA20_SP"]}
    )
    reader = Reader(
        available=FirmsAvailability(
            {
                "VIIRS_SNPP_SP": DateRange(date(2012, 1, 20), date(2026, 7, 31)),
                "VIIRS_SNPP_NRT": DateRange(date(2026, 8, 1), date(2026, 11, 2)),  # durdu
                "VIIRS_NOAA20_SP": DateRange(date(2018, 4, 1), date(2026, 7, 31)),
                "VIIRS_NOAA20_NRT": DateRange(date(2026, 8, 1), date(2027, 3, 1)),
            }
        )
    )

    use_case = importer(History(), reader, JobLogSpy(), fire_history=series)

    assert use_case.data_end() == date(2027, 3, 1)  # Suomi NPP'nin durması bayatlık değil
    assert use_case.coverage_gaps() == []


def test_repository_config_counts_the_viirs_series() -> None:
    assert _REPO_CONFIG.fire_history.firms_products == ["VIIRS_SNPP_SP", "VIIRS_NOAA20_SP"]
    assert counted_products(_REPO_CONFIG) == (
        "VIIRS_SNPP_SP",
        "VIIRS_SNPP_NRT",
        "VIIRS_NOAA20_SP",
        "VIIRS_NOAA20_NRT",
    )
