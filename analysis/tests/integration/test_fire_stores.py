"""Yangın modülü depoları: gerçek şemayla (PostGIS)."""

from datetime import date

import psycopg
import pytest

from tayers_analysis.access.infrastructure.access_store import PostgresAccessStore
from tayers_analysis.fire.application.ports import (
    ExposureBatch,
    ExposureRecord,
    FireDetection,
    FireState,
)
from tayers_analysis.fire.domain.history import HistoryWindow
from tayers_analysis.fire.domain.risk import RiskBreakdown, RiskScore
from tayers_analysis.fire.domain.series import ProductSpan
from tayers_analysis.fire.infrastructure.fire_store import PostgresFireStore
from tayers_analysis.fire.infrastructure.history_store import PostgresFireHistoryStore
from tayers_analysis.shared.application.errors import DataStoreError, PublishHeldError
from tayers_analysis.shared.domain.geo import Coordinate
from tests.integration.conftest import TEST_DSN
from tests.integration.test_access_store import _results, _seed

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(TEST_DSN is None, reason="TAYERS_TEST_DB_DSN tanımlı değil"),
]

BREAKDOWN = RiskBreakdown(45.0, 10.0, 0.0, 3.0, 0.5)
WINDOW = HistoryWindow(date(2016, 1, 1), date(2026, 1, 1))


def _with_access(dsn: str, province: str = "Muğla", tuik_code: str = "1") -> int:
    (settlement_id,) = _seed(dsn, province, tuik_code)
    PostgresAccessStore(dsn).replace_results(_results(settlement_id, province=province))
    return settlement_id


def record(settlement_id: int, *, contact: bool = True) -> ExposureRecord:
    return ExposureRecord(
        settlement_id=settlement_id,
        exits=1,
        forest_ratio_1km=0.6,
        forest_near_edge=True,
        forest_contact=contact,
        exit_forest_ratio=0.4,
        forest_exits=1,
        non_forest_exits=0,
        pop_per_capacity=0.45,
        fires_10y_count=3,
        fires_10y_density=0.02,
        exit_forest_ratios=(0.4, None),
    )


def batch(
    settlement_id: int,
    score: RiskScore | None = None,
    *,
    version: str = "d1",
    contact: bool = True,
    rules: dict[str, object] | None = None,
) -> ExposureBatch:
    return ExposureBatch(
        records=[record(settlement_id, contact=contact)],
        scores={} if score is None else {settlement_id: score},
        rules=rules or {"exitForestMax": 25},
        history_cutoff=date(2026, 10, 30),
        data_version=version,
        config_version="c1",
    )


def stored(dsn: str, columns: str) -> list[tuple[object, ...]]:
    with psycopg.connect(dsn) as connection:
        return connection.execute(
            f"SELECT {columns} FROM fire_exposure ORDER BY settlement_id"
        ).fetchall()


def test_sites_carry_core_engine_results_and_outward_exit_paths(schema_dsn: str) -> None:
    settlement_id = _with_access(schema_dsn)
    store = PostgresFireStore(schema_dsn)

    (site,) = store.sites("Muğla", path_length_m=5000)

    assert (site.settlement_id, site.name, site.district) == (settlement_id, "Akçaalan", "Bodrum")
    assert (site.population, site.node_disjoint_exits, site.bottleneck_capacity_vph) == (
        270,
        1,
        200,
    )
    assert site.capacity_deficit is True  # çekirdek motorun Cova sonucu
    assert site.access_data_version == "v1"
    (path,) = site.exit_paths
    assert path == (
        Coordinate(28.1, 37.1),
        Coordinate(28.2, 37.1),
        Coordinate(28.25, 37.12),
        Coordinate(28.3, 37.1),
    )
    # Koridor 500 m: ikinci kenar (900 m sonra başlar) okunmaz.
    (short,) = store.sites("Muğla", path_length_m=500)[0].exit_paths
    assert short == (Coordinate(28.1, 37.1), Coordinate(28.2, 37.1))
    assert store.sites("Aydın", 5000) == []


def test_saved_result_carries_its_score_and_the_exits_it_is_based_on(schema_dsn: str) -> None:
    settlement_id = _with_access(schema_dsn)
    store = PostgresFireStore(schema_dsn)

    store.save(batch(settlement_id, RiskScore(40.0, "Yüksek", BREAKDOWN)))
    store.save(batch(settlement_id, RiskScore(61.5, "Yüksek", BREAKDOWN), version="d2"))

    # Yeniden hesap satırı değiştirir, eklemez.
    columns = (
        "data_version, risk_score, risk_class, scored_exits, history_cutoff, forest_exits, "
        "non_forest_exits, exit_forest_ratios, risk_components"
    )
    assert stored(schema_dsn, columns) == [
        (
            "d2",
            61.5,
            "Yüksek",
            1,
            date(2026, 10, 30),
            1,
            0,
            [0.4, None],
            BREAKDOWN.as_dict(),
        )
    ]
    assert store.published_classes("Muğla") == {settlement_id: "Yüksek"}
    assert store.published_classes("Aydın") == {}


def test_saving_one_province_leaves_the_others_untouched(schema_dsn: str) -> None:
    # Bir ilin kaydı bütün ülkeyi yeniden puanlıyor ve kalite kapısını atlıyordu.
    mugla, aydin = _with_access(schema_dsn), _with_access(schema_dsn, "Aydın", "2")
    store = PostgresFireStore(schema_dsn)
    store.save(batch(aydin, RiskScore(30.65, "Orta", BREAKDOWN)))
    before = stored(schema_dsn, "settlement_id, risk_score, computed_at")

    store.save(batch(mugla, RiskScore(80.0, "Çok yüksek", BREAKDOWN), version="d2"))

    after = stored(schema_dsn, "settlement_id, risk_score, computed_at")
    assert [row for row in after if row[0] == aydin] == before
    assert store.published_classes("Aydın") == {aydin: "Orta"}


def test_rules_of_the_config_version_are_published_with_the_scores(schema_dsn: str) -> None:
    settlement_id = _with_access(schema_dsn)
    store = PostgresFireStore(schema_dsn)

    store.save(batch(settlement_id, rules={"exitForestMax": 20}))
    store.save(batch(settlement_id, rules={"exitForestMax": 25}))

    with psycopg.connect(schema_dsn) as connection:
        rows = connection.execute("SELECT config_version, rules FROM risk_rules").fetchall()
    assert rows == [("c1", {"exitForestMax": 25})]


def test_failed_save_keeps_the_published_result_and_its_rules(schema_dsn: str) -> None:
    settlement_id = _with_access(schema_dsn)
    store = PostgresFireStore(schema_dsn)
    store.save(batch(settlement_id, RiskScore(40.0, "Yüksek", BREAKDOWN)))
    # Ormanla teması olmayan yerleşimin puanı olamaz (veritabanı kısıtı).
    invalid = batch(
        settlement_id,
        RiskScore(10.0, "Düşük", BREAKDOWN),
        version="d2",
        contact=False,
        rules={"exitForestMax": 1},
    )

    with pytest.raises(DataStoreError, match="ck_fire_scored_only_with_contact"):
        store.save(invalid)

    assert stored(schema_dsn, "data_version, risk_score") == [("d1", 40.0)]
    with psycopg.connect(schema_dsn) as connection:
        assert connection.execute("SELECT rules FROM risk_rules").fetchall() == [
            ({"exitForestMax": 25},)
        ]


def test_unscored_settlement_has_no_published_class(schema_dsn: str) -> None:
    settlement_id = _with_access(schema_dsn)
    store = PostgresFireStore(schema_dsn)

    store.save(batch(settlement_id, contact=False))

    assert stored(schema_dsn, "risk_score, risk_class, risk_components") == [(None, None, None)]
    assert store.published_classes("Muğla") == {}


def test_history_counts_detections_by_distance_window_and_product(schema_dsn: str) -> None:
    settlement_id = _with_access(schema_dsn)
    history = PostgresFireHistoryStore(schema_dsn)
    near = Coordinate(28.15, 37.09)  # alanın ~1 km güneyi
    far = Coordinate(28.15, 36.9)  # ~22 km
    written = history.replace_firms(
        "MODIS_SP",
        [
            FireDetection(date(2021, 7, 28), near),
            FireDetection(date(2021, 7, 29), near),
            FireDetection(date(2015, 7, 1), near),  # pencere dışı
            FireDetection(date(2021, 7, 28), far),
        ],
    )
    history.replace_firms("VIIRS_SNPP_SP", [FireDetection(date(2021, 7, 28), near)])

    assert written == 4
    assert history.loaded_range(["MODIS_SP"]) == (date(2015, 7, 1), date(2021, 7, 29))
    assert history.loaded_range(["VIIRS_NOAA20_SP"]) is None
    modis = [ProductSpan("MODIS_SP", None, None)]
    assert history.detections_near("Muğla", 5000, WINDOW, modis) == {settlement_id: 2}
    both = [*modis, ProductSpan("VIIRS_SNPP_SP", None, None)]
    assert history.detections_near("Muğla", 5000, WINDOW, both) == {settlement_id: 3}
    assert history.detections_near("Muğla", 500, WINDOW, modis) == {settlement_id: 0}
    # Seri: MODIS 29 Temmuz'dan itibaren VIIRS'e devreder; 28 Temmuz'u MODIS sayar.
    handover = [
        ProductSpan("MODIS_SP", None, date(2021, 7, 29)),
        ProductSpan("VIIRS_SNPP_SP", date(2021, 7, 29), None),
    ]
    assert history.detections_near("Muğla", 5000, WINDOW, handover) == {settlement_id: 1}

    history.replace_firms("MODIS_SP", [])  # ürün yeniden yüklendi
    assert history.detections_near("Muğla", 5000, WINDOW, modis) == {settlement_id: 0}


def test_state_reports_versions_and_settlements_without_fire_results(schema_dsn: str) -> None:
    settlement_id = _with_access(schema_dsn)
    store = PostgresFireStore(schema_dsn)

    assert store.computed_provinces() == ["Muğla"]
    assert store.state("Muğla") == FireState(frozenset({"v1"}), frozenset(), 1)
    store.save(batch(settlement_id))
    assert store.state("Muğla") == FireState(
        frozenset({"v1"}), frozenset({("d1", "c1", date(2026, 10, 30))}), 0
    )
    assert store.state("Aydın") == FireState(frozenset(), frozenset(), 0)


def test_history_load_version_and_minimum_count(schema_dsn: str) -> None:
    history = PostgresFireHistoryStore(schema_dsn)
    point = Coordinate(28.15, 37.09)

    assert history.loaded_version() is None
    history.replace_firms("MODIS_SP", [FireDetection(date(2021, 7, 28), point)] * 3)
    history.record_version("s1", 3)
    history.record_version("s2", 3)  # yeniden yükleme kaydı günceller

    assert history.count("MODIS_SP") == 3
    assert history.loaded_version() == "s2"
    with pytest.raises(PublishHeldError, match="MODIS_SP"):
        history.replace_firms("MODIS_SP", [FireDetection(date(2021, 7, 28), point)], minimum=3)
    assert history.count("MODIS_SP") == 3  # geri alındı
