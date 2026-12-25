"""Birden çok özelliğin kullandığı portlar.

Şema sürümü, saat, iş kaydı, il/ilçe sınırları, OSM kesiti ve orman oranı ızgarası hem
eşleştirme hem çekirdek motor hem de yangın modülü tarafından
kullanılır; bu yüzden ortak katmandadır.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Protocol

from tayers_analysis.shared.domain.geo import Area, BoundingBox, Coordinate
from tayers_analysis.shared.domain.schema import SchemaVersion


class ForestGrid(Protocol):
    def ratio_around(self, point: Coordinate, radius_m: float) -> float | None:
        """Noktanın çevresindeki orman oranı (0-1); veri yoksa ``None``."""
        ...

    def cells_within(self, area_wkt: str) -> Sequence[tuple[float, float]]:
        """Alanla (WGS84 WKT) kesişen hücreler: ``(orman oranı, hücrenin alana düşen payı)``.

        Verisi olmayan hücreler dahil edilmez. Pay 0-1 arasıdır; alanın ortalama orman oranı
        ``Σ oran·pay / Σ pay``'dır (hücreden ince koridorlar da doğru ölçülür).
        """
        ...


@dataclass(frozen=True, slots=True)
class LandCoverWeights:
    """Orman pikselini yangına yatkınlığa göre tartan arazi örtüsü (CORINE).

    Alanlar:
        tiles: Karolar; her biri adındaki güneybatı köşesinden ``tile_degrees`` kaplar.
        class_weights: Sınıf kodu → ağırlık (0–1); listede olmayan sınıf 0'dır.
        missing_weight: Verisi olmayan hücrenin ağırlığı.
        pixels_per_degree: Karoların çözünürlüğü; orman ızgarasının hücresiyle aynı olmalı.
        tile_degrees: Karo boyu (derece).
    """

    tiles: Sequence[Path]
    class_weights: Mapping[int, float]
    missing_weight: float
    pixels_per_degree: int
    tile_degrees: int


class ForestGridSource(Protocol):
    """WorldCover karolarından orman oranı ızgarası üretir (önbellekli)."""

    def load(  # noqa: PLR0913 - ızgarayı belirleyen girdiler
        self,
        tiles: Sequence[Path],
        area: BoundingBox,
        forest_classes: Sequence[int],
        aggregation_pixels: int,
        cache_key: str,
        *,
        land_cover: LandCoverWeights | None = None,
    ) -> ForestGrid:
        """Izgara; ``land_cover`` verilirse her hücre arazi örtüsü ağırlığıyla çarpılır."""
        ...


class SchemaVersionReader(Protocol):
    """Veritabanında uygulanmış en son şema sürümünü okur."""

    def read_current_version(self) -> SchemaVersion:
        """En son başarılı migration'ın sürümünü döndürür.

        Raises:
            SchemaNotInitializedError: Hiç migration uygulanmamışsa.
            DataStoreUnavailableError: Veritabanına ulaşılamıyorsa.
        """
        ...


class Clock(Protocol):
    """Şimdiki zaman. Testlerde sabit bir saatle değiştirilir."""

    def now(self) -> datetime: ...


class Boundary(Area, Protocol):
    @property
    def bounds(self) -> BoundingBox: ...

    @property
    def wkt(self) -> str: ...

    @property
    def center(self) -> Coordinate: ...


@dataclass(frozen=True, slots=True)
class AdminBoundaries:
    province: str
    province_boundary: Boundary
    districts: dict[str, Boundary]


class BoundarySource(Protocol):
    """İl ve ilçe sınırlarını okur (kaynak tablosundan)."""

    def read_province(self, province: str, search_buffer_m: float) -> AdminBoundaries: ...


class SourceGuard(Protocol):
    """Kaynak tablolarının arşivle eşit olmasını sağlar.

    Eşleştirme ve hesap kullanım senaryoları başlarken çağırır: arşivde yüklenmemiş dosya varsa
    kaynak tablosu yenilenir; böylece sonuçlar her zaman arşivdeki son dosyalardan üretilir.
    """

    def ensure_current(self) -> None: ...


class OsmExtractor(Protocol):
    """Büyük OSM dosyasından bir bölgeyi keser (sonuç önbelleğe alınır)."""

    def extract(self, source: Path, source_checksum: str, area: BoundingBox) -> Path: ...


class HouseholdSizes(Protocol):
    """İl başına ortalama hanehalkı büyüklüğü (hane tahmini için)."""

    def average_size(self, province: str) -> float | None: ...


class JobLog(Protocol):
    def start(self, job_name: str, province: str | None = None) -> int: ...

    def succeed(self, job_id: int, items: int) -> None: ...

    def fail(self, job_id: int, error: str) -> None: ...

    def hold(self, job_id: int, reason: str) -> None:
        """İşi "bekletildi" olarak kapatır: sonuç kalite kapısını geçemedi."""
        ...
