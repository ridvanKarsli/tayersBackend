"""Çalışma alanı, yerleşim eşleştirmesi ve hane tahmini ayarları."""

from __future__ import annotations

from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from tayers_analysis.shared.application.config.base import (
    FrozenModel,
    NonEmptyStrList,
    PositiveFloat,
    PositiveInt,
    Ratio,
)

ALL_PROVINCES = "*"


class StudyArea(FrozenModel):
    """Analizin kapsadığı iller. ``["*"]``: sınır tablosundaki bütün iller."""

    provinces: NonEmptyStrList

    @property
    def all_provinces(self) -> bool:
        return ALL_PROVINCES in self.provinces

    @model_validator(mode="after")
    def _wildcard_is_alone(self) -> Self:
        if self.all_provinces and len(self.provinces) > 1:
            raise ValueError('"*" (tüm iller) başka illerle birlikte yazılamaz.')
        return self


class MatchingAcceptance(FrozenModel):
    min_match_rate: Ratio
    max_fuzzy_error_rate: Ratio
    fuzzy_review_sample_size: PositiveInt
    fuzzy_review_seed: int  # Örneklem her çalıştırmada aynı olsun diye sabittir.


class LocationOverrideSetting(FrozenModel):
    """Elle doğrulanmış yerleşim konumu. Gerekçe ve kaynak zorunludur."""

    tuik_code: Annotated[str, Field(min_length=1)]
    tuik_kind: Literal["köy", "mahalle"]  # Köy ve mahalle kodları ayrı numaralanır.
    lat: Annotated[float, Field(ge=-90.0, le=90.0)]
    lon: Annotated[float, Field(ge=-180.0, le=180.0)]
    reason: Annotated[str, Field(min_length=10)]
    source: Annotated[str, Field(min_length=5)]


class SettlementMatching(FrozenModel):
    max_levenshtein_distance: Annotated[int, Field(ge=0)]
    place_types: NonEmptyStrList  # Tercih sırasıyla.
    rural_place_types: NonEmptyStrList
    hamlet_place_types: NonEmptyStrList
    municipality_place_types: NonEmptyStrList  # Aday değil; belediyenin yerini gösterir.
    clear_distance_ratio: Annotated[float, Field(ge=1.0)]
    unknown_municipality_distance_m: PositiveInt
    osm_name_tags: NonEmptyStrList
    district_search_buffer_m: Annotated[float, Field(ge=0.0)]
    footprint_building_radius_m: PositiveFloat
    footprint_fallback_buffer_m: PositiveFloat
    footprint_min_buildings: Annotated[int, Field(ge=3)]  # Dış sınır en az üç noktayla çizilir.
    footprint_hull_margin_m: Annotated[float, Field(ge=0.0)]
    footprint_core_buffer_m: Annotated[float, Field(ge=0.0)]  # Zarfla birleştirilen çekirdek.
    acceptance: MatchingAcceptance
    location_override_max_shift_km: PositiveFloat = 10.0
    location_overrides: tuple[LocationOverrideSetting, ...] = ()

    @model_validator(mode="after")
    def _subsets_are_candidates(self) -> Self:
        for field_name in ("rural_place_types", "hamlet_place_types"):
            extra = set(getattr(self, field_name)) - set(self.place_types)
            if extra:
                raise ValueError(f"{field_name} place_types içinde olmalı: {sorted(extra)}")
        if len(set(self.place_types)) != len(self.place_types):
            raise ValueError("place_types tekrar içermemelidir.")
        codes = [(o.tuik_kind, o.tuik_code) for o in self.location_overrides]
        if len(set(codes)) != len(codes):
            raise ValueError("location_overrides aynı TÜİK kodunu iki kez içermemelidir.")
        return self


class Households(FrozenModel):
    """Hane tahmini: kayıtlı nüfus / il ortalama hanehalkı büyüklüğü (TÜİK).

    Değerler TÜİK tablosundan (``source_household_sizes``) okunur; buradaki liste yalnızca
    tablodaki değeri bilinçli olarak geçersiz kılmak içindir.
    """

    average_size_by_province: dict[str, PositiveFloat] = Field(default_factory=dict)

    def average_size(self, province: str) -> float | None:
        return self.average_size_by_province.get(province)
