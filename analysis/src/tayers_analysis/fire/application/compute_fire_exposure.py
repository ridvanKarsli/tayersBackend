"""Kullanım senaryosu: bir ilin yangın maruziyeti ve tahliye risk puanı.

Akış: çekirdek motor sonuçlarını ve çıkış yollarını oku → orman oranı ızgarasını yükle (çekirdek
motorla aynı alan, aynı önbellek) → her yerleşim için ormanla temas, çıkış koridorlarının orman
oranı, nüfus ÷ darboğaz ve geçmiş yangın tespitlerini ölç → ormanla temaslı olanları puanla → kalite
kapısı → ili kaydet → rapor yaz.

Puan mutlak ölçektir: yalnızca hesaplanan ilin yerleşimleri puanlanır, başka il etkilenmez.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from tayers_analysis.archive.application import inputs as archive_inputs
from tayers_analysis.archive.application.catalog import (
    ArchiveCatalog,
    ArchivedFile,
    made_by,
    result_version,
)
from tayers_analysis.archive.application.forest_inputs import forest_files, load_forest_grid
from tayers_analysis.fire.application.ports import (
    ExposureBatch,
    ExposureMeter,
    ExposureMeterFactory,
    ExposureRecord,
    FireHistoryStore,
    FireReport,
    FireReportWriter,
    FireSite,
    FireStore,
    FireSummary,
)
from tayers_analysis.fire.application.risk_rules import published_rules
from tayers_analysis.fire.domain.exposure import ContactRule, classify_exits
from tayers_analysis.fire.domain.gate import ChangeGate
from tayers_analysis.fire.domain.history import HistoryWindow
from tayers_analysis.fire.domain.risk import (
    RiskBand,
    RiskInputs,
    RiskModel,
    RiskPoints,
    RiskScore,
)
from tayers_analysis.fire.domain.series import ProductSpan, series_spans
from tayers_analysis.shared.application.config import AnalysisConfig
from tayers_analysis.shared.application.errors import ConfigurationError, PublishHeldError
from tayers_analysis.shared.application.job_run import recorded_run
from tayers_analysis.shared.application.ports import (
    BoundarySource,
    Clock,
    ForestGrid,
    ForestGridSource,
    JobLog,
    SourceGuard,
)

JOB_NAME = "compute-fire"
# Aynı girdiden başka sonuç çıkaracak her değişiklikte artırılır (bkz. ``result_version``).
_ALGORITHM = 2
_PROGRESS_EVERY = 100


@dataclass(frozen=True, slots=True)
class FireDependencies:
    """Kullanım senaryosunun portları (her biri tek bir sorumluluk)."""

    catalog: ArchiveCatalog
    boundaries: BoundarySource
    forest: ForestGridSource
    meters: ExposureMeterFactory
    store: FireStore
    history: FireHistoryStore
    job_log: JobLog
    reports: FireReportWriter
    clock: Clock
    sources: SourceGuard  # Kaynak tabloları arşivle eşit.


def risk_model(config: AnalysisConfig) -> RiskModel:
    points = config.risk_score.points
    return RiskModel(
        RiskPoints(
            exit_count_points=dict(points.exit_count),
            exit_forest_max=points.exit_forest_max,
            capacity_deficit=points.capacity_deficit,
            surroundings_max=points.surroundings_max,
            history_max=points.history_max,
            history_saturation_count=points.history_saturation_count,
        ),
        [RiskBand(c.name, c.min, c.max) for c in config.risk_score.classes],
    )


class ComputeFireExposure:
    """Bir ilin yangın maruziyetini ve risk puanlarını hesaplar, kaydeder."""

    def __init__(
        self,
        dependencies: FireDependencies,
        config: AnalysisConfig,
        progress: Callable[[str], None] = lambda _: None,
    ) -> None:
        self._deps = dependencies
        self._config = config
        self._progress = progress
        self._model = risk_model(config)
        gate = config.automation.publish_gate
        self._gate = ChangeGate(gate.max_class_change_ratio, gate.max_scored_drop_ratio)

    def execute(self, province: str, *, gated: bool = False) -> FireReport:
        """İli hesaplar; hata olursa iş kaydı ``failed`` olarak kapanır.

        ``gated``: otomatik güncelleme. Sonuç kalite kapısını geçemezse yazılmaz,
        ``PublishHeldError`` verilir ve iş kaydı ``held`` olarak kapanır.
        """
        with recorded_run(self._deps.job_log, JOB_NAME, province) as run:
            report = self._run(province, gated)
            self._deps.reports.write(report)
            run.items = len(report.records)
        return report

    def is_ready(self) -> bool:
        """Yangın tablosu yüklü mü; ilk kurulumda yüklenene kadar puan hesaplanamaz."""
        return self._deps.history.loaded_range(counted_products(self._config)) is not None

    def is_current(self, province: str) -> bool:
        """İlin yangın sonucu bugünkü girdilerle (arşiv, yangın tablosu, çekirdek motor) aynı mı."""
        deps = self._deps
        state = deps.store.state(province)
        if not state.access_versions:
            return True  # Çekirdek motor sonucu yok: hesaplanacak bir şey yok.
        inputs = self._inputs()
        if inputs.loaded is None or state.without_fire:
            return False
        expected = (
            inputs.data_version(state.access_versions),
            self._config.config_version,
            inputs.window.end,
        )
        return state.fire_versions == {expected}

    def _inputs(self) -> _Inputs:
        deps, config = self._deps, self._config
        tiles = forest_files(deps.catalog, config)
        products = counted_products(config)
        firms = archive_inputs.firms_files(
            deps.catalog, products, config.data_sources.firms.area.label
        )
        series = config.fire_history.firms_products
        spans = series_spans(
            series,
            config.data_sources.firms.near_real_time_of,
            lambda product: _first_day(deps.history.loaded_range([product])),
        )
        return _Inputs(
            files=(*tiles, *(archived for periods in firms.values() for _, archived in periods)),
            products=products,
            spans=tuple(spans),
            window=HistoryWindow.before(
                deps.clock.now().date(), config.fire_history.lookback_years
            ),
            loaded=deps.history.loaded_range(products),
        )

    def _run(self, province: str, gated: bool) -> FireReport:
        deps, config = self._deps, self._config
        deps.sources.ensure_current()
        corridor_m = config.forest.exit_corridor_length_km * 1000
        sites = deps.store.sites(province, corridor_m)
        if not sites:
            raise ConfigurationError(
                f"'{province}' için çekirdek motor sonucu yok. "
                f"Önce: tayers compute-access {province}"
            )
        inputs = self._inputs()
        products, window, loaded = inputs.products, inputs.window, inputs.loaded
        if loaded is None:
            raise ConfigurationError(
                f"Geçmiş yangın tablosunda {', '.join(products)} kaydı yok. "
                "Önce: tayers import-fires"
            )

        self._progress("Orman oranı ızgarası yükleniyor")
        meter = deps.meters.build(self._forest_grid(province))

        radius_m = config.fire_history.radius_km * 1000
        self._progress(f"Geçmiş yangınlar sayılıyor ({window.start} – {window.end})")
        detections = deps.history.detections_near(province, radius_m, window, inputs.spans)

        _require_exit_paths(province, sites)
        evaluator = _Evaluator(config, meter, detections)
        records: list[ExposureRecord] = []
        scores: dict[int, RiskScore] = {}
        for position, site in enumerate(sites, start=1):
            record = evaluator.evaluate(site)
            records.append(record)
            if (score := self._score(site, record)) is not None:
                scores[site.settlement_id] = score
            if position % _PROGRESS_EVERY == 0 or position == len(sites):
                self._progress(f"{position}/{len(sites)} yerleşim ölçüldü")

        if gated:
            self._review(province, {key: score.risk_class for key, score in scores.items()})
        self._progress("Kaydediliyor")
        data_version = inputs.data_version({site.access_data_version for site in sites})
        deps.store.save(
            ExposureBatch(
                records=records,
                scores=scores,
                rules=published_rules(config),
                history_cutoff=window.end,
                data_version=data_version,
                config_version=config.config_version,
            )
        )
        summary = _summary(
            province,
            records,
            scores,
            window=window,
            data_end=loaded[1] + timedelta(days=1),
            products=products,
            data_version=data_version,
        )
        return FireReport(summary, sites, records, scores)

    def _score(self, site: FireSite, record: ExposureRecord) -> RiskScore | None:
        """Ormanla teması olmayan ya da çıkışları hesaplanamamış yerleşime puan verilmez."""
        if not record.forest_contact or record.exits is None:
            return None
        return self._model.score(
            RiskInputs(
                exits=record.exits,
                exit_forest_ratio=record.exit_forest_ratio,
                capacity_deficit=site.capacity_deficit,
                forest_contact_ratio=record.forest_ratio_1km,
                fire_history_count=record.fires_10y_count,
            )
        )

    def _review(self, province: str, current: Mapping[int, str]) -> None:
        """Kapı veri hatalarına karşıdır; hesap ya da ayar değiştiyse sonucun değişmesi beklenir."""
        store = self._deps.store
        same_rules = all(
            made_by(data, _ALGORITHM) and settings == self._config.config_version
            for data, settings, _ in store.state(province).fire_versions
        )
        if same_rules and (
            reasons := self._gate.reasons(store.published_classes(province), current)
        ):
            raise PublishHeldError(reasons)

    def _forest_grid(self, province: str) -> ForestGrid:
        """Çekirdek motorla aynı alan ve anahtar: önbellekteki ızgara yeniden kullanılır."""
        deps, config = self._deps, self._config
        boundaries = deps.boundaries.read_province(
            province, config.settlement_matching.district_search_buffer_m
        )
        area = boundaries.province_boundary.bounds.expanded_by_km(
            config.road_graph.subgraph_radius_km
        )
        return load_forest_grid(deps.forest, deps.catalog, config, area)


def counted_products(config: AnalysisConfig) -> tuple[str, ...]:
    """Sayıma giren ürünler: serinin SP ürünleri ve ardlarını dolduran NRT eşleri.

    Yükleme NRT'yi SP'nin bittiği günden sonrasıyla sınırladığı için ikisi aynı günü saymaz;
    seri içindeki uydular da birbirinin aralığına girmez (``series_spans``).
    """
    firms = config.data_sources.firms
    products: list[str] = []
    for product in config.fire_history.firms_products:
        products.append(product)
        if (nrt := firms.near_real_time_of(product)) is not None:
            products.append(nrt)
    return tuple(products)


@dataclass(frozen=True, slots=True)
class _Inputs:
    files: tuple[ArchivedFile, ...]
    products: tuple[str, ...]
    spans: tuple[ProductSpan, ...]
    window: HistoryWindow
    loaded: tuple[date, date] | None

    def data_version(self, access_versions: Iterable[str]) -> str:
        loaded = "yok" if self.loaded is None else f"{self.loaded[0]}..{self.loaded[1]}"
        series = "+".join(span.label() for span in self.spans)
        return result_version(
            _ALGORITHM,
            self.files,
            *set(access_versions),
            f"firms-yuklu:{loaded}",
            f"seri:{series}",
        )


def _first_day(loaded: tuple[date, date] | None) -> date | None:
    return None if loaded is None else loaded[0]


def _require_exit_paths(province: str, sites: Sequence[FireSite]) -> None:
    """Çıkış sayısı kadar çıkış yolu saklanmış olmalı.

    Eksik yol "ormansız 0" sayılır ve puanı sessizce en riskli değere kaydırırdı.
    """
    missing = [
        s.name
        for s in sites
        if s.node_disjoint_exits is not None and len(s.exit_paths) != s.node_disjoint_exits
    ]
    if missing:
        raise ConfigurationError(
            f"{len(missing)} yerleşimin çıkış yolları eksik (ör. {missing[0]}); çekirdek motor "
            f"sonuçları eski. Önce: tayers compute-access {province}"
        )


class _Evaluator:
    def __init__(
        self,
        config: AnalysisConfig,
        meter: ExposureMeter,
        detections: Mapping[int, int],
    ) -> None:
        forest = config.forest
        self._meter = meter
        self._detections = detections
        self._contact = ContactRule(forest.contact_min_ratio)
        self._contact_radius_m = forest.contact_radius_km * 1000
        self._edge_distance_m = forest.contact_edge_distance_m
        self._edge_cell_ratio = forest.contact_edge_cell_min_ratio
        self._edge_cell_share = forest.contact_edge_cell_min_share
        self._corridor_length_m = forest.exit_corridor_length_km * 1000
        self._corridor_width_m = forest.exit_corridor_width_m
        self._forested_min = forest.forested_exit_min_ratio
        self._history_radius_m = config.fire_history.radius_km * 1000

    def evaluate(self, site: FireSite) -> ExposureRecord:
        meter = self._meter
        surrounding = meter.surrounding_forest_ratio(site.footprint_wkt, self._contact_radius_m)
        near_edge = meter.forest_near_edge(
            site.footprint_wkt, self._edge_distance_m, self._edge_cell_ratio, self._edge_cell_share
        )
        count = self._detections.get(site.settlement_id, 0)
        area_km2 = meter.buffer_area_km2(site.footprint_wkt, self._history_radius_m)
        corridors = (
            ()
            if site.node_disjoint_exits is None
            else tuple(
                meter.corridor_forest_ratio(path, self._corridor_length_m, self._corridor_width_m)
                for path in site.exit_paths
            )
        )
        exits = (
            None
            if site.node_disjoint_exits is None
            else classify_exits(corridors, self._forested_min)
        )
        capacity = site.bottleneck_capacity_vph
        return ExposureRecord(
            settlement_id=site.settlement_id,
            exits=site.node_disjoint_exits,
            forest_ratio_1km=surrounding,
            forest_near_edge=near_edge,
            forest_contact=self._contact.is_contact(surrounding, near_edge),
            exit_forest_ratio=exits.best_ratio if exits else None,
            forest_exits=exits.forest_exits if exits else None,
            non_forest_exits=exits.non_forest_exits if exits else None,
            pop_per_capacity=(
                site.population / capacity
                if exits and site.population is not None and capacity
                else None
            ),
            fires_10y_count=count,
            fires_10y_density=count / area_km2 if area_km2 > 0 else 0.0,
            exit_forest_ratios=corridors,
        )


def _summary(  # noqa: PLR0913 - özetin her alanı ayrı bir girdidir
    province: str,
    records: Sequence[ExposureRecord],
    scores: Mapping[int, RiskScore],
    *,
    window: HistoryWindow,
    data_end: date,
    products: tuple[str, ...],
    data_version: str,
) -> FireSummary:
    contact = [r for r in records if r.forest_contact]
    return FireSummary(
        province=province,
        settlements=len(records),
        forest_contact=len(contact),
        scored=len(scores),
        unscored_contact=sum(1 for r in contact if r.settlement_id not in scores),
        by_class=dict(Counter(score.risk_class for score in scores.values())),
        single_exit=sum(1 for r in records if r.settlement_id in scores and r.exits == 1),
        history_window=window,
        history_data_end=data_end,
        firms_products=products,
        data_version=data_version,
    )
