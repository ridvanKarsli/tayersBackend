"""Yerleşim eşleştirmesinin dış dünyayla sözleşmeleri.

Geometriler katmanlar arasında WKT metni olarak taşınır: application katmanı geometri
kütüphanesine bağımlı olmaz, veritabanı da WKT'yi doğrudan okur.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from tayers_analysis.archive.application.catalog import ArchivedFile
from tayers_analysis.settlements.domain.location_override import AppliedOverride
from tayers_analysis.settlements.domain.matching import MatchingSummary
from tayers_analysis.settlements.domain.settlement import (
    LocatedPlace,
    MatchStatus,
    OsmPlace,
    RegisteredSettlement,
    SettlementKind,
    SettlementMatch,
)
from tayers_analysis.shared.application.ports import AdminBoundaries
from tayers_analysis.shared.domain.geo import Coordinate


class RegisteredSettlementSource(Protocol):
    def registered(self, province: str) -> Sequence[RegisteredSettlement]:
        """İlin en son yıla ait kayıtları; il yoksa boş."""
        ...


@dataclass(frozen=True, slots=True)
class OsmFeatures:
    places: Sequence[OsmPlace]
    buildings: Sequence[Coordinate]  # Bina ağırlık merkezleri.


class OsmFeatureSource(Protocol):
    """Kesilmiş OSM dosyasından yerleri ve binaları okur."""

    def read(
        self, path: Path, place_types: Sequence[str], name_tags: Sequence[str]
    ) -> OsmFeatures: ...


@dataclass(frozen=True, slots=True)
class Footprint:
    wkt: str  # MULTIPOLYGON
    buildings_count: int


@dataclass(frozen=True, slots=True)
class FootprintRules:
    building_radius_m: float
    fallback_buffer_m: float
    min_buildings: int
    hull_margin_m: float  # Zarf bina merkezlerinden geçer; bina gövdeleri için pay.
    core_buffer_m: float = 0.0  # Noktanın çevresindeki çekirdek daire; zarfla birleştirilir.


class FootprintBuilder(Protocol):
    def build(
        self, points: Sequence[Coordinate], buildings: Sequence[Coordinate], rules: FootprintRules
    ) -> Sequence[Footprint]:
        """Her nokta için (aynı sırayla) bir alan.

        Her bina en yakın yerleşime verilir; böylece iç içe geçen yarıçaplarda bina iki kez
        sayılmaz.
        """
        ...


@dataclass(frozen=True, slots=True)
class SettlementRecord:
    name: str
    district: str
    tuik_code: str | None
    tuik_kind: SettlementKind | None  # Kod ile birlikte TÜİK kimliği.
    osm_id: int
    match_status: MatchStatus
    is_rural: bool
    point: Coordinate
    footprint: Footprint
    pop_registered: int | None
    households_est: int | None


class SettlementStore(Protocol):
    """İl sınırlarını ve yerleşimleri kalıcı olarak saklar."""

    def replace_province(
        self,
        boundaries: AdminBoundaries,
        settlements: Sequence[SettlementRecord],
        version: str = "",
    ) -> int:
        """İlin sınırlarını günceller, yerleşimlerini tek işlemde yenileriyle değiştirir.

        Aynı yerleşim (TÜİK kimliği ya da mezranın OSM kimliği) aynı satırda kalır ve
        sonuçları silinmez. ``version`` ilin girdi sürümü olarak saklanır. Yazılan
        yerleşim sayısını döndürür.
        """
        ...

    def version(self, province: str) -> str | None:
        """İlin son eşleştirmesinin girdi sürümü; hiç eşleştirilmemişse ``None``."""
        ...

    def count(self, province: str) -> int: ...


@dataclass(frozen=True, slots=True)
class MatchingReport:
    """Eşleştirmenin sonucu: kabul özeti, elle kontrol listeleri ve kullanılan girdiler."""

    province: str
    summary: MatchingSummary
    min_match_rate: float
    matches: Sequence[SettlementMatch]
    hamlets: Sequence[LocatedPlace]
    unused_places: Sequence[LocatedPlace]
    review_sample: Sequence[SettlementMatch]
    urban: Sequence[SettlementMatch]  # Kentsel sayılan mahalleler (elle kontrol için).
    max_fuzzy_error_rate: float
    inputs: Sequence[ArchivedFile]
    settlements_written: int
    location_overrides: Sequence[AppliedOverride] = ()

    @property
    def accepted(self) -> bool:
        """Eşleşme oranı kabul eşiğini sağlıyor mu?

        Kabulün ikinci yarısı (bulanık eşleşmelerde hata < ``max_fuzzy_error_rate``) elle
        kontrol gerektirir; rapordaki örneklem doldurulunca değerlendirilir.
        """
        return self.summary.meets(self.min_match_rate)


class MatchingReportWriter(Protocol):
    def write(self, report: MatchingReport) -> Sequence[Path]: ...
