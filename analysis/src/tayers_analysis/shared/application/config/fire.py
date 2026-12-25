"""Orman, geçmiş yangın, risk puanı ve harita karosu ayarları."""

from __future__ import annotations

import math
from typing import Annotated, Self

from pydantic import Field, field_validator, model_validator

from tayers_analysis.shared.application.config.base import (
    FrozenModel,
    PositiveFloat,
    PositiveInt,
    Ratio,
)

# CORINE Land Cover sınıf kodları üç basamaklıdır (111 kentsel doku … 523 deniz).
_CORINE_MIN = 100
_CORINE_MAX = 999

_SCORE_MIN = 0.0
_SCORE_MAX = 100.0
_WEIGHT_SUM_TOLERANCE = 1e-9


class Forest(FrozenModel):
    """Ormanla temas ve ormandan geçen çıkış ayarları."""

    worldcover_forest_classes: list[int] = Field(min_length=1)
    # Orman oranı ızgarası: WorldCover pikselleri (10 m) bu sayıda birleştirilir (~100 m).
    grid_aggregation_pixels: PositiveInt
    contact_radius_km: PositiveFloat
    contact_min_ratio: Ratio
    contact_edge_distance_m: PositiveFloat
    # Sınıra yakın "orman var" sayılması için ~1 ha'lık ızgara hücresinde gereken orman oranı.
    contact_edge_cell_min_ratio: Ratio
    # Hücrenin en az bu payı sınırdan ``contact_edge_distance_m`` içinde olmalı.
    contact_edge_cell_min_share: Ratio
    exit_corridor_length_km: PositiveFloat
    exit_corridor_width_m: PositiveFloat
    forested_exit_min_ratio: Ratio
    # Yangına yatkınlık: CORINE sınıfı → ağırlık (0–1). WorldCover'ın ağaç/çalı pikseli
    # bu ağırlıkla sayılır; listede olmayan sınıf (ör. 222 meyve-çay-fındık bahçesi) 0'dır. Boşsa
    # ağırlık uygulanmaz (yalnızca WorldCover).
    fire_prone_weights: dict[int, Ratio] = Field(default_factory=dict)
    # CORINE verisi olmayan hücrenin ağırlığı (deniz kıyısı, kapsam dışı): temkinli olarak 1.
    missing_land_cover_weight: Ratio = 1.0

    @field_validator("fire_prone_weights")
    @classmethod
    def _corine_codes(cls, weights: dict[int, float]) -> dict[int, float]:
        wrong = sorted(code for code in weights if not _CORINE_MIN <= code <= _CORINE_MAX)
        if wrong:
            raise ValueError(f"CORINE sınıf kodu üç basamaklı olmalı: {wrong}")
        return weights


class FireHistory(FrozenModel):
    lookback_years: PositiveInt
    radius_km: PositiveFloat
    firms_vegetation_type: Annotated[int, Field(ge=0)]
    # Yoğunluk hesabına giren FIRMS uydu serisi, eskiden yeniye. Uydular
    # toplanmaz: her ürün sıradakinin ilk gününe kadar sayılır, son ürün bugüne kadar.
    firms_products: Annotated[
        list[Annotated[str, Field(pattern=r"^[A-Z0-9_]+_SP$")]], Field(min_length=1)
    ]
    # NRT ürününde sabit kaynak (sanayi) sütunu yoktur; SP'nin bitki örtüsü dışı sınıfladığı
    # kalıcı noktalara (yarıçap içinde en az ``static_source_min_detections`` tespit) bu
    # mesafeden yakın NRT tespitleri sayılmaz (gaz bacası, fabrika).
    static_source_radius_m: PositiveFloat
    static_source_min_detections: PositiveInt


class RiskPoints(FrozenModel):
    """Tahliye risk puanının blok puanları; azami toplamları 100 olmalıdır."""

    exit_count: dict[Annotated[int, Field(ge=0)], Annotated[float, Field(ge=0)]] = Field(
        min_length=1
    )
    exit_forest_max: Annotated[float, Field(ge=0)]
    capacity_deficit: Annotated[float, Field(ge=0)]
    surroundings_max: Annotated[float, Field(ge=0)]
    history_max: Annotated[float, Field(ge=0)]
    history_saturation_count: Annotated[int, Field(ge=1)]

    @model_validator(mode="after")
    def _sum_to_hundred(self) -> Self:
        total = math.fsum(
            (
                max(self.exit_count.values()),
                self.exit_forest_max,
                self.capacity_deficit,
                self.surroundings_max,
                self.history_max,
            )
        )
        if not math.isclose(total, _SCORE_MAX, abs_tol=_WEIGHT_SUM_TOLERANCE):
            raise ValueError(f"Risk bloklarının azami toplamı 100 olmalı; şu an {total}.")
        counts = sorted(self.exit_count)
        if any(
            self.exit_count[a] < self.exit_count[b]
            for a, b in zip(counts, counts[1:], strict=False)
        ):
            raise ValueError("exit_count puanı çıkış sayısı arttıkça azalmalı.")
        return self


class RiskClass(FrozenModel):
    """Risk puanının bir aralığı: ``min`` dahil, ``max`` hariç (son sınıfta dahil)."""

    name: Annotated[str, Field(min_length=1)]
    min: Annotated[float, Field(ge=_SCORE_MIN, le=_SCORE_MAX)]
    max: Annotated[float, Field(ge=_SCORE_MIN, le=_SCORE_MAX)]


class RiskScore(FrozenModel):
    points: RiskPoints
    classes: list[RiskClass] = Field(min_length=1)

    @model_validator(mode="after")
    def _classes_cover_scale(self) -> Self:
        _require_contiguous_classes(self.classes)
        names = [risk_class.name for risk_class in self.classes]
        if len(set(names)) != len(names):
            raise ValueError("Risk sınıfı adları tekrar edemez.")
        return self


def _require_contiguous_classes(classes: list[RiskClass]) -> None:
    if classes[0].min != _SCORE_MIN or classes[-1].max != _SCORE_MAX:
        raise ValueError("Risk sınıfları 0'dan başlayıp 100'de bitmelidir.")
    for current, following in zip(classes, classes[1:], strict=False):
        if current.max != following.min:
            raise ValueError(f"Risk sınıfları arasında boşluk veya çakışma var: {current.name}.")
    for risk_class in classes:
        if risk_class.max <= risk_class.min:
            raise ValueError(f"Risk sınıfı aralığı geçersiz: {risk_class.name}.")


class MapTiles(FrozenModel):
    """Haritanın resim karoları: orman, su ve arazi kabartması, Web Mercator ağında.

    ``max_zoom`` 13 ≈ 15 m'lik piksel (Türkiye enlemlerinde); harita bunun üstünde büyütür.
    ``relief_max_zoom`` kabartmayı daha aşağıda kesmek içindir (karo sayısı her yakınlıkta 4'e
    bölünür); ama büyütülen kabartma karolarının kenarında ince dikişler görünür. Alan
    ``data_sources.worldcover.bbox`` (yoksa ``study_bbox``).
    """

    min_zoom: Annotated[int, Field(ge=0, le=20)] = 6
    max_zoom: Annotated[int, Field(ge=0, le=20)] = 13
    relief_max_zoom: Annotated[int, Field(ge=0, le=20)] = 13
    worldcover_water_classes: list[int] = [80]

    @model_validator(mode="after")
    def _zooms_are_ordered(self) -> Self:
        if self.min_zoom > self.max_zoom:
            raise ValueError("map_tiles.min_zoom, max_zoom'dan büyük olamaz.")
        return self
