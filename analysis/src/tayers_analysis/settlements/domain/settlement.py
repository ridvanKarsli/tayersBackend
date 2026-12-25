"""Yerleşim kavramları: TÜİK kaydı, OpenStreetMap yer noktası ve eşleşme sonucu."""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum
from typing import Final

from tayers_analysis.shared.domain.geo import Coordinate
from tayers_analysis.sources.domain.tuik import RegisteredSettlement, SettlementKind

__all__ = [
    "LocatedPlace",
    "MatchStatus",
    "OsmElement",
    "OsmPlace",
    "RegisteredSettlement",
    "SettlementKind",
    "SettlementMatch",
]

# Adı bilinmeyen yerlere yol haritasında ad yerine yazılan türler ("mezra", "mezra / yayla").
_KIND_WORDS: Final = frozenset({"mezra", "yayla", "mahalle"})
_WORD: Final = re.compile(r"\w+")


class OsmElement(StrEnum):
    NODE = "node"
    WAY = "way"


@dataclass(frozen=True, slots=True)
class OsmPlace:
    """OpenStreetMap'te ``place=*`` etiketli bir nokta ya da alan (alanın ağırlık merkezi).

    ``name`` birincil addır (``name`` etiketi); ``aliases`` diğer ad etiketleridir
    (``alt_name``, ``old_name`` …). Yalnızca takma adla tutan eşleşme bulanık sayılır.
    """

    element: OsmElement
    element_id: int
    place_type: str
    name: str
    location: Coordinate
    aliases: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.element_id <= 0:
            raise ValueError(f"OSM kimliği pozitif olmalı: {self.element_id}")
        if not self.name.strip():
            raise ValueError(f"Adı olmayan yer eşleştirilemez: {self.element}/{self.element_id}")

    @property
    def osm_id(self) -> int:
        """Tek sütunda saklanabilen kimlik: düğümler pozitif, yollar negatif.

        Düğüm ve yol kimlikleri OSM'de ayrı sayaçlardır ve çakışabilir; işaret onları ayırır.
        """
        return self.element_id if self.element is OsmElement.NODE else -self.element_id

    @property
    def label(self) -> str:
        """Ziyaretçiye gösterilen ad; ad yerine yalnızca türü yazılmış yer "Adsız mezra" olur."""
        words = _WORD.findall(self.name.lower())
        if words and set(words) <= _KIND_WORDS:
            return f"Adsız {words[0]}"
        return self.name


class MatchStatus(StrEnum):
    EXACT = "exact"
    FUZZY = "fuzzy"
    UNMATCHED = "unmatched"


@dataclass(frozen=True, slots=True)
class SettlementMatch:
    """Bir TÜİK kaydının eşleşme sonucu.

    ``outside_district``: Ad birebir tutsa da nokta TÜİK'in bildirdiği ilçenin sınırı dışında
    kaldıysa doğrudur; bu eşleşme bulanık sayılır.
    ``alternatives``: Seçilenle aynı derecede uygun olup boşta kalan yer sayısı.
    ``rivals``: Aynı yere aynı derecede uygun öteki kayıt sayısı.
    ``via_alias``: Ad yalnızca OSM'deki takma adla (eski ad, alternatif ad) tuttu.
    """

    registered: RegisteredSettlement
    place: OsmPlace | None
    status: MatchStatus
    name_distance: int | None = None
    outside_district: bool = False
    alternatives: int = 0
    rivals: int = 0
    via_alias: bool = False

    def __post_init__(self) -> None:
        if (self.place is None) != (self.status is MatchStatus.UNMATCHED):
            raise ValueError("Eşleşmeyen kaydın yeri olmaz; eşleşenin olmak zorundadır.")


@dataclass(frozen=True, slots=True)
class LocatedPlace:
    """İlçesi belirlenmiş bir OSM yeri (ör. TÜİK'te karşılığı olmayan mezra)."""

    place: OsmPlace
    district: str
