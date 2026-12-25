"""Yol ağı, güvenli bölge ve çıkış yeterliliği ayarları."""

from __future__ import annotations

from typing import Self

from pydantic import Field, model_validator

from tayers_analysis.shared.application.config.base import (
    FrozenModel,
    NonEmptyStrList,
    PositiveFloat,
    PositiveInt,
    Ratio,
)


class RoadClassCapacity(FrozenModel):
    """Bir yol sınıfı için varsayılan şerit sayısı ve kapasite."""

    lanes: PositiveInt
    capacity_vph: PositiveInt


class RoadGraph(FrozenModel):
    """Yol ağı grafı ayarları.

    Grafa yalnızca ``capacity_by_class`` içindeki sınıflar (ve ``class_aliases`` ile onlara
    eşlenenler) girer; ``excluded_highway_classes`` bilinçli dışlamaları belgeler ve
    kapasite tablosuyla kesişemez.
    """

    excluded_highway_classes: list[str]
    subgraph_radius_km: PositiveFloat
    capacity_by_class: dict[str, RoadClassCapacity] = Field(min_length=1)
    class_aliases: dict[str, str]
    unpaved_surfaces: list[str]
    max_source_distance_m: PositiveFloat
    max_counted_exits: PositiveInt
    # Bağımsız denetim (access_check raporu).
    audit_center_radius_m: PositiveFloat
    audit_many_roads: PositiveInt

    @model_validator(mode="after")
    def _classes_are_consistent(self) -> Self:
        unknown = sorted(set(self.class_aliases.values()) - set(self.capacity_by_class))
        if unknown:
            raise ValueError(f"class_aliases bilinmeyen sınıfa eşliyor: {unknown}")
        clash = sorted(
            set(self.excluded_highway_classes)
            & (set(self.capacity_by_class) | set(self.class_aliases))
        )
        if clash:
            raise ValueError(f"Dışlanan sınıflar kapasite tablosunda olamaz: {clash}")
        return self

    def road_class(self, highway: str) -> str | None:
        """OSM ``highway`` değerinin grafta kullanılan sınıfı; grafa girmiyorsa ``None``."""
        resolved = self.class_aliases.get(highway, highway)
        return resolved if resolved in self.capacity_by_class else None


class SafeZone(FrozenModel):
    min_distance_km: PositiveFloat
    forest_check_radius_m: PositiveFloat
    max_forest_ratio: Ratio
    relaxed_max_forest_ratio: Ratio
    connecting_road_classes: NonEmptyStrList
    district_fallback_road_classes: NonEmptyStrList
    district_center_radius_m: PositiveFloat

    @model_validator(mode="after")
    def _relaxed_is_looser(self) -> Self:
        if self.relaxed_max_forest_ratio < self.max_forest_ratio:
            raise ValueError("relaxed_max_forest_ratio, max_forest_ratio değerinden küçük olamaz.")
        return self


class CovaRule(FrozenModel):
    """Cova (2005) tablosunun bir satırı. ``max_households`` boşsa üst sınır yoktur."""

    min_households: PositiveInt
    max_households: PositiveInt | None
    min_exits: PositiveInt
    max_households_per_exit: PositiveInt | None

    @model_validator(mode="after")
    def _range_is_ordered(self) -> Self:
        if self.max_households is not None and self.max_households < self.min_households:
            raise ValueError("max_households, min_households değerinden küçük olamaz.")
        return self


class UcsbComparison(FrozenModel):
    """UCSB tarzı çıkış sayımı (yalnızca karşılaştırma için)."""

    footprint_buffer_km: PositiveFloat
    excluded_road_classes: list[str]


def require_contiguous_cova(rules: list[CovaRule]) -> None:
    """Cova satırları 1 haneden başlar, boşluksuz ilerler, son satır açık uçludur."""
    if rules[0].min_households != 1:
        raise ValueError("Cova tablosu 1 haneden başlamalıdır.")
    for current, following in zip(rules, rules[1:], strict=False):
        if current.max_households is None or following.min_households != current.max_households + 1:
            raise ValueError("Cova tablosunun hane aralıkları boşluksuz ve çakışmasız olmalıdır.")
        if following.min_exits <= current.min_exits:
            raise ValueError("Cova tablosunda asgari çıkış sayısı artarak ilerlemelidir.")
    if rules[-1].max_households is not None:
        raise ValueError("Cova tablosunun son satırının üst sınırı olmamalıdır (null).")
