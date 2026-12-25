"""Kullanım senaryosu: haritanın resim karoları.

Üç katman Türkiye geneli için karo kümesi olarak üretilir:

* ``orman``: yangına yatkın orman ve maki. Puandaki tanımla aynıdır (WorldCover orman/çalı
  pikseli × CORINE sınıf ağırlığı), ama 100 m'lik ızgara yerine 10 m'lik pikselden: köy
  ölçeğinde ağaçlık, tarla ve açıklık ayrı görünür.
* ``arazi``: yükseklik verisinden gölgeli kabartma; dağ, vadi ve ova.
* ``su``: deniz, göl ve barajlar. İl sınırları kıyıda kabadır; köy ölçeğinde kıyıyı bu çizer.

Karolar 256 piksellik Web Mercator ağındadır (yakınlık ``map_tiles.min_zoom``–``max_zoom``);
tarayıcı onları bu uygulamanın kendi adresinden alır, dış servis yoktur.
Küme, girdileri (arşiv dosyaları, ağırlıklar, çizim biçimi) değişince yeniden üretilir.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from tayers_analysis.archive.application import inputs as archive_inputs
from tayers_analysis.archive.application.catalog import ArchiveCatalog, ArchivedFile, files_version
from tayers_analysis.fire.application.ports import (
    TileArchive,
    TileRenderer,
    TileSink,
    VegetationInputs,
)
from tayers_analysis.shared.application.config import AnalysisConfig

FOREST = "orman"
RELIEF = "arazi"
WATER = "su"

# Çizim biçimi değişince artırılır: küme yeniden üretilir.
_STYLE = "1"


@dataclass(frozen=True, slots=True)
class TileReport:
    """Üretilen kümeler ve karo sayıları (güncel olanlar listede yoktur)."""

    tiles: dict[str, int]


class RenderMapTiles:
    def __init__(
        self,
        catalog: ArchiveCatalog,
        renderer: TileRenderer,
        archive: TileArchive,
        config: AnalysisConfig,
        progress: Callable[[str], None] = lambda _: None,
    ) -> None:
        self._catalog = catalog
        self._renderer = renderer
        self._archive = archive
        self._config = config
        self._progress = progress

    def is_current(self) -> bool:
        return all(
            self._archive.version(name) == version for name, version in self._versions().items()
        )

    def execute(self, *, force: bool = False) -> TileReport:
        area = self._area()
        produced: dict[str, int] = {}
        for name, version in self._versions().items():
            if not force and self._archive.version(name) == version:
                continue
            self._progress(f"{name} karoları üretiliyor")
            with self._archive.writing(name, version, area) as sink:
                produced[name] = self._render(name, area, sink)
            self._progress(f"{name}: {produced[name]} karo")
        return TileReport(produced)

    def _render(self, name: str, area: tuple[float, float, float, float], sink: TileSink) -> int:
        if name == FOREST:
            return self._renderer.vegetation(self._vegetation(), area, sink)
        if name == WATER:
            classes = self._config.map_tiles.worldcover_water_classes
            return self._renderer.water(self._worldcover(), classes, area, sink)
        dem = [self._catalog.absolute_path(tile) for tile in self._dem()]
        return self._renderer.relief(dem, area, sink)

    def _area(self) -> tuple[float, float, float, float]:
        sources = self._config.data_sources
        box = sources.worldcover.bbox or sources.study_bbox
        return box.min_lon, box.min_lat, box.max_lon, box.max_lat

    def _dem(self) -> tuple[ArchivedFile, ...]:
        return archive_inputs.dem_tiles(self._catalog, prefer_fine=True)

    def _worldcover(self) -> list[Path]:
        tiles = archive_inputs.worldcover_tiles(self._catalog)
        return [self._catalog.absolute_path(tile) for tile in tiles]

    def _vegetation(self) -> VegetationInputs:
        catalog, forest = self._catalog, self._config.forest
        corine = self._config.data_sources.corine
        weighted = bool(forest.fire_prone_weights)
        return VegetationInputs(
            worldcover=self._worldcover(),
            forest_classes=forest.worldcover_forest_classes,
            corine=[catalog.absolute_path(t) for t in archive_inputs.corine_tiles(catalog)]
            if weighted
            else [],
            class_weights=dict(forest.fire_prone_weights),
            missing_weight=forest.missing_land_cover_weight,
            corine_pixels_per_degree=corine.pixels_per_degree if corine else 1000,
        )

    def _versions(self) -> dict[str, str]:
        """Üretilecek kümeler ve beklenen sürümleri (yükseklik verisi yoksa kabartma yok)."""
        catalog, config = self._catalog, self._config
        forest, tiles = config.forest, config.map_tiles
        zooms = f"{tiles.min_zoom}-{tiles.max_zoom}-{tiles.relief_max_zoom}|{self._area()}"
        worldcover = archive_inputs.worldcover_tiles(catalog)
        vegetation_files = worldcover
        if forest.fire_prone_weights:
            vegetation_files = (*vegetation_files, *archive_inputs.corine_tiles(catalog))
        settings = (
            f"{sorted(forest.worldcover_forest_classes)}|{sorted(forest.fire_prone_weights.items())}"
            f"|{forest.missing_land_cover_weight}"
        )
        versions = {
            FOREST: files_version(vegetation_files, f"orman:{_STYLE}:{zooms}:{settings}"),
            WATER: files_version(
                worldcover, f"su:{_STYLE}:{zooms}:{sorted(tiles.worldcover_water_classes)}"
            ),
        }
        if dem := archive_inputs.dem_tiles(catalog, prefer_fine=True):
            versions[RELIEF] = files_version(dem, f"arazi:{_STYLE}:{zooms}")
        return versions
