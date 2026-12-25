"""Çekirdek motorun dış dünyayla sözleşmeleri."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Protocol

from tayers_analysis.access.domain.audit import AuditFlag, RoadCrossings
from tayers_analysis.access.domain.road_network import RoadNetwork
from tayers_analysis.access.domain.safe_zone import SafeZoneTier
from tayers_analysis.shared.application.config import RoadGraph
from tayers_analysis.shared.domain.geo import Coordinate


@dataclass(frozen=True, slots=True)
class RoadData:
    """Yol grafı ve geometrisi. Listeler düğüm/kenar indeksleriyle hizalıdır."""

    network: RoadNetwork
    coordinates: Sequence[Coordinate]  # Düğüm konumları.
    geometries: Sequence[Sequence[Coordinate]]  # Kenar çizgileri (uçlar dahil).
    towns: Mapping[str, Coordinate]  # Normalleştirilmiş ad → kasaba/şehir noktası (ilçe merkezi).


class RoadNetworkSource(Protocol):
    def read(self, path: Path, rules: RoadGraph) -> RoadData: ...


class SourceOrigin(Enum):
    """Kaynak düğümlerinin yerleşim alanına göre yeri."""

    INSIDE = "inside"
    CROSSING = "crossing"  # Alanın içinde kavşak yok: alandan geçen yolların iki ucu.
    NEAREST = "nearest"  # Alandan yol geçmiyor: en yakın kavşak.


@dataclass(frozen=True, slots=True)
class SourceNodes:
    """Akışın başladığı düğümler ve nereden seçildikleri."""

    nodes: frozenset[int]
    origin: SourceOrigin

    def __bool__(self) -> bool:
        return bool(self.nodes)


class NetworkGeometry(Protocol):
    """Yol ağı üzerinde mekânsal sorgular (metre cinsinden)."""

    def source_nodes(self, footprint_wkt: str, max_distance_m: float) -> SourceNodes:
        """Alan içindeki düğümler; yoksa alandan geçen kenarların uçları; yoksa en yakın düğüm.

        En yakın düğüm yerleşimle aynı kara parçasında aranır: denizin karşısındaki yol sayılmaz.
        """
        ...

    def nearest_node(
        self, footprint_wkt: str, max_distance_m: float, excluded: frozenset[int]
    ) -> int | None:
        """Aynı kara parçasında, ``max_distance_m`` içinde, ``excluded`` dışındaki en yakın."""
        ...

    def nodes_within(self, point: Coordinate, radius_m: float) -> dict[int, float]: ...

    def crossing_roads(self, footprint_wkt: str, buffer_m: float, excluded: frozenset[str]) -> int:
        """Yerleşim alanının ``buffer_m`` tamponunun sınırını kesen yol kenarı sayısı."""
        ...


class NetworkGeometryFactory(Protocol):
    def build(self, roads: RoadData, province_wkt: str) -> NetworkGeometry:
        """``province_wkt``: il sınırı; ayrı parçaları (adalar) ayrı kara sayılır."""
        ...


@dataclass(frozen=True, slots=True)
class SettlementSite:
    settlement_id: int
    name: str
    district: str
    point: Coordinate
    footprint_wkt: str
    population: int | None
    households: int | None
    is_rural: bool


@dataclass(frozen=True, slots=True)
class ExitPathRecord:
    """``settlement_exit_paths`` satırı: bir bağımsız çıkış yolu, yerleşimden dışarı sırayla."""

    edge_ids: tuple[int, ...]  # road_edges.id
    length_m: float
    track_ratio: float = 0.0  # Uzunluk olarak stabilize/toprak yol payı.


@dataclass(frozen=True, slots=True)
class AccessRecord:
    settlement_id: int
    safe_zone_status: SafeZoneTier
    edge_disjoint_exits: int | None
    node_disjoint_exits: int | None
    ucsb_style_exits: int | None
    critical_edge_ids: tuple[int, ...]
    critical_node_ids: tuple[int, ...]
    bottleneck_capacity_vph: int | None
    households_per_exit: float | None
    pop_per_lane: float | None
    cova_required_exits: int | None
    cova_deficit: bool | None
    exit_paths: tuple[ExitPathRecord, ...] = ()  # Düğüm-ayrık rotalar, kısadan uzuna.
    location_doubt: bool = False  # Bağımsız denetimin KONUM_KUSKULU bayrağı.
    # Alandaki yollar eksik ya da ağdan kopuk: çıkış en yakın kavşaktan sayıldı, fazlası olabilir.
    roads_unmapped: bool = False


@dataclass(frozen=True, slots=True)
class AccessResults:
    """Bir ilin yazılacak sonuçları ve hangi veri/ayar sürümünden üretildikleri."""

    province: str
    roads: RoadData
    safe_tiers: Mapping[int, SafeZoneTier]  # Düğüm → güvenli sayıldığı en sıkı kademe.
    records: Sequence[AccessRecord]
    data_version: str
    config_version: str


# Önceki ve yeni bağımsız çıkış sayıları (yerleşim kimliği → sayı; değerlendirilemeyen None).
ExitReview = Callable[[Mapping[int, int | None], Mapping[int, int | None]], None]


@dataclass(frozen=True, slots=True)
class AccessState:
    """Bir ilin kayıtlı çekirdek motor sonuçlarının sürümleri.

    ``versions``: yerleşimlerin en son sonuçlarının (veri sürümü, ayar sürümü) çiftleri.
    ``without_result``: sonucu olmayan yerleşim sayısı. ``match_version``: ilin eşleştirme sürümü.
    """

    versions: frozenset[tuple[str, str]]
    without_result: int
    match_version: str | None


class AccessStore(Protocol):
    """Yerleşimleri okur; yol ağını ve sonuçları yazar."""

    def settlements(self, province: str) -> Sequence[SettlementSite]: ...

    def replace_results(self, results: AccessResults, review: ExitReview | None = None) -> int:
        """Yol ağını ve ilin sonuçlarını tek işlemde yeniler; yazılan sonuç sayısı.

        ``review`` verilirse yazmadan önce önceki ve yeni bağımsız çıkış sayılarıyla çağrılır;
        hata verirse (kalite kapısı) işlem geri alınır, yayımlanmış sonuç yerinde kalır.
        """
        ...

    def state(self, province: str) -> AccessState:
        """İlin kayıtlı sonuçlarının sürümleri (güncel mi sorusu için)."""
        ...


def edge_record_id(index: int) -> int:
    """Kenarın ``road_edges.id`` değeri: graf indeksi + 1 (kimlikler 1'den başlar)."""
    return index + 1


def edge_index(record_id: int) -> int:
    return record_id - 1


@dataclass(frozen=True, slots=True)
class CriticalRoad:
    """Kapanınca yerleşimi güvenli bölgeden koparan yol parçası (elle denetim için)."""

    osm_way_id: int
    location: Coordinate  # Parçanın orta noktası.
    distance_m: float  # Yerleşim noktasına uzaklık.


@dataclass(frozen=True, slots=True)
class ExitAudit:
    crossings: RoadCrossings
    flags: tuple[AuditFlag, ...]
    critical_roads: tuple[CriticalRoad, ...] = ()  # Yakından uzağa.


@dataclass(frozen=True, slots=True)
class AccessSummary:
    province: str
    settlements: int
    evaluated: int
    by_tier: Mapping[str, int]
    single_exit: int  # Düğüm-ayrık çıkışı 1 olan.
    no_exit: int  # Güvenli bölgesi var ama ulaşamayan.
    cova_deficit: int
    data_version: str
    audit_inconsistent: int = 0  # Motor sayısı ham OSM kesişiminden fazla.
    audit_to_review: int = 0  # Elle bakılması önerilen (diğer bayraklar).


@dataclass(frozen=True, slots=True)
class AccessReport:
    """Sonuçlar, özet ve bağımsız denetim (raporlama için)."""

    summary: AccessSummary
    sites: Sequence[SettlementSite]
    records: Sequence[AccessRecord]
    audits: Mapping[int, ExitAudit] = field(default_factory=dict)  # yerleşim → denetim


@dataclass(frozen=True, slots=True)
class AuditArea:
    footprint_wkt: str
    center: Coordinate


class RoadCrossingCounter(Protocol):
    """Ham OSM'den yerleşim sınırını kesen yolları sayar (bağımsız denetim)."""

    def count(
        self,
        osm_extract: Path,
        areas: Sequence[AuditArea],
        excluded_classes: frozenset[str],
        center_radius_m: float,
    ) -> Sequence[RoadCrossings]: ...


class AccessReportWriter(Protocol):
    def write(self, report: AccessReport) -> Sequence[Path]: ...
