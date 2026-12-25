"""İndirilen veri kaynaklarının adresleri ve kapsamları."""

from __future__ import annotations

from typing import Annotated, Self

from pydantic import Field, model_validator

from tayers_analysis.shared.application.config.base import (
    BoundingBoxConfig,
    FrozenModel,
    HttpsUrl,
    PositiveInt,
)


class OsmSourceConfig(FrozenModel):
    """OpenStreetMap (Geofabrik). Adres, Geofabrik'in resmî kataloğundan çözülür."""

    index_url: HttpsUrl
    region_id: Annotated[str, Field(min_length=1)]


class DistrictAlias(FrozenModel):
    province: Annotated[str, Field(min_length=1)]  # TÜİK il adı
    geo: Annotated[str, Field(min_length=1)]
    tuik: Annotated[str, Field(min_length=1)]


class GeoBoundariesConfig(FrozenModel):
    """geoBoundaries il (ADM1) ve ilçe (ADM2) sınırları."""

    api_url: HttpsUrl
    iso3: Annotated[str, Field(pattern=r"^[A-Z]{3}$")]
    levels: Annotated[list[Annotated[str, Field(pattern=r"^ADM[0-5]$")]], Field(min_length=1)]
    province_aliases: dict[str, str] = Field(default_factory=dict)  # geo adı → TÜİK adı
    district_aliases: tuple[DistrictAlias, ...] = ()

    @model_validator(mode="after")
    def _aliases_are_unique(self) -> Self:
        keys = [(a.province, a.geo) for a in self.district_aliases]
        if len(set(keys)) != len(keys):
            raise ValueError("district_aliases aynı (il, ad) çiftini iki kez içermemelidir.")
        return self


class WorldCoverConfig(FrozenModel):
    """ESA WorldCover 10 m arazi örtüsü karoları.

    ``bbox`` boşsa ``study_bbox`` kullanılır; Türkiye geneli için ayrı alan verilir.
    """

    base_url: HttpsUrl
    tile_degrees: PositiveInt
    file_template: Annotated[str, Field(pattern=r"\{tile\}")]
    bbox: BoundingBoxConfig | None = None


class CorineConfig(FrozenModel):
    """CORINE Land Cover 2018 (100 m) karoları; EEA'nın görüntü servisinden derece derece.

    Her karo ``tile_degrees`` × ``tile_degrees`` derecedir ve ``pixels_per_degree`` çözünürlükte
    istenir: orman ızgarasının hücresiyle (WorldCover 12 piksel = 0,001°) aynı ağa oturur.
    """

    image_service_url: HttpsUrl
    tile_degrees: PositiveInt
    pixels_per_degree: PositiveInt
    bbox: BoundingBoxConfig


class CopernicusDemConfig(FrozenModel):
    """Copernicus DEM karoları; GLO-30 karosu yoksa GLO-90 denenir.

    ``prefer_glo90``: önce GLO-90 denenir (Türkiye geneli ~0,6 GB; GLO-30 ~5 GB). Haritanın
    kabartma karoları köy ölçeğinde 30 m ister; varsayılan GLO-30'dur. ``bbox`` boşsa
    ``study_bbox`` kullanılır.
    """

    glo30_base_url: HttpsUrl
    glo90_base_url: HttpsUrl
    prefer_glo90: bool = False
    bbox: BoundingBoxConfig | None = None


class FirmsProduct(FrozenModel):
    """Bir FIRMS standart (SP) ürünü, indirilecek ilk yıl ve SP'nin ardını dolduran hızlı ürün.

    ``near_real_time``: SP'nin bittiği günden bugüne kadarki boşluğu dolduran NRT ürünü (ör.
    ``MODIS_SP`` için ``MODIS_NRT``). Boşsa yalnızca SP indirilir.
    """

    id: Annotated[str, Field(pattern=r"^[A-Z0-9_]+_SP$")]
    first_year: Annotated[int, Field(ge=2000)]
    near_real_time: Annotated[str, Field(pattern=r"^[A-Z0-9_]+_NRT$")] | None = None


class FirmsArea(FrozenModel):
    """FIRMS'in indirileceği alan.

    Etiket dosya adına girer (ör. ``MODIS_SP_TUR_2021.csv``): alan değişince eski alanın
    dosyaları "zaten arşivde" sayılmaz.
    """

    label: Annotated[str, Field(pattern=r"^[A-Z0-9]+$")]
    bbox: BoundingBoxConfig


class FirmsConfig(FrozenModel):
    """NASA FIRMS alan API'si (ücretsiz MAP_KEY gerekir)."""

    api_url: HttpsUrl
    availability_url: HttpsUrl  # Ürün başına veri kapsamı (ilk ve son gün).
    area: FirmsArea
    products: Annotated[list[FirmsProduct], Field(min_length=1)]
    day_range: Annotated[int, Field(ge=1, le=5)]  # API sınırı: istek başına en fazla 5 gün.
    request_pause_s: Annotated[float, Field(ge=0)]
    rate_limit_wait_s: Annotated[float, Field(ge=0)]  # Sınır penceresi 10 dakikadır.
    rate_limit_retries: Annotated[int, Field(ge=0)]

    @model_validator(mode="after")
    def _products_are_unique(self) -> Self:
        ids = [p.id for p in self.products] + [
            p.near_real_time for p in self.products if p.near_real_time
        ]
        if len(ids) != len(set(ids)):
            raise ValueError("FIRMS ürünleri tekrarlanamaz.")
        return self

    def near_real_time_of(self, product: str) -> str | None:
        return next((p.near_real_time for p in self.products if p.id == product), None)


class DataSourcesConfig(FrozenModel):
    study_bbox: BoundingBoxConfig
    osm: OsmSourceConfig
    geoboundaries: GeoBoundariesConfig
    worldcover: WorldCoverConfig
    corine: CorineConfig | None = None
    copernicus_dem: CopernicusDemConfig
    firms: FirmsConfig
