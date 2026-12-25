"""Çıkış sayısının bağımsız denetimi.

Motorun düğüm-ayrık çıkış sayısı, ham OSM'den sayılan "yerleşim sınırını kesen yol" sayısıyla
karşılaştırılır. Sayım motorun grafiğini kullanmaz; bu yüzden graf kurma, kaynak/hedef seçimi ve
akış hesabındaki bir hata burada görünür. Kurallar Muğla'daki 617 yerleşimin elle kontrolünden
türetildi.

Konum denetimi: gerçek bir yerleşimin merkezinde ya bir yol (toprak yol dahil) ya da yerleşik alan
izi (bina, konut alanı) vardır. İkisi de yoksa nokta büyük olasılıkla yanlış yerdedir (eski köy
yeri, maden sahası, ıssız yayla). Yalnızca yolların toprak olması konum kuşkusu değildir: OSM'de
köy içi yollar sıkça ``track`` etiketlidir (Muğla: Dereköy, Çatak) ve bu durum zaten çıkış yolunun
stabilize payında görünür. Bayrak çıkış sayısından bağımsızdır.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


@dataclass(frozen=True, slots=True)
class RoadCrossings:
    """Ham OSM'de yerleşim alanının sınırını kesen yollar.

    ``boundary_crossings``: sınırın kesilme sayısı (köyün içinden geçen bir yol iki kez keser);
    ``major_ways`` / ``minor_ways``: track ve service dışı / içi yol (way) sayısı;
    ``roads_near_center``: merkez noktasının yakınından geçen yol sayısı (toprak yol dahil);
    ``built_near_center``: merkezin yakınındaki bina ve konut alanı sayısı.
    """

    boundary_crossings: int
    major_ways: int
    minor_ways: int
    roads_near_center: int
    built_near_center: int


class AuditFlag(StrEnum):
    # Mantıken olamaz: motor hatası.
    EXITS_EXCEED_CROSSINGS = "CIKIS_KESISIMDEN_FAZLA"
    # Ötekiler çelişki değildir, elle bakılmalıdır.
    FEW_EXITS_MANY_ROADS = "AZ_CIKIS_COK_YOL"  # En çok bir çıkış, ama çok sayıda ana yol.
    MANY_EXITS_FEW_ROADS = "COK_CIKIS_AZ_YOL"  # Birden çok çıkış, ama sınır en çok bir kez kesik.
    ONLY_MINOR_ROADS = "YALNIZ_TALI_YOL"  # Çıkışlar yalnızca track/service üzerinden.
    NO_OSM_ROAD = "OSM_YOL_YOK"  # Alanı kesen yol yok; kaynak en yakın düğüm.
    LOCATION_DOUBT = "KONUM_KUSKULU"  # Merkezin yakınında ne yol ne yapı var.


def audit_exits(
    node_disjoint_exits: int | None, crossings: RoadCrossings, many_roads: int
) -> tuple[AuditFlag, ...]:
    """Motor sayısı ile ham sayımı karşılaştırır; ``many_roads``: "çok yol" sayılan ana yol sayısı.

    Değerlendirilmeyen yerleşimde yalnızca konum denetimi yapılır.
    """
    deserted = crossings.roads_near_center == 0 and crossings.built_near_center == 0
    location = (AuditFlag.LOCATION_DOUBT,) if deserted else ()
    if node_disjoint_exits is None:
        return location
    exits = node_disjoint_exits
    ways = crossings.major_ways + crossings.minor_ways
    flags: list[AuditFlag] = []
    # Alanı hiçbir yol kesmiyorsa çıkış en yakın düğümden sayılmıştır: tek çıkış tasarım gereğidir,
    # çelişki değil. İki ve üstü yine çelişkidir.
    from_nearest_node = ways == 0 and exits <= 1
    if exits > crossings.boundary_crossings and not from_nearest_node:
        flags.append(AuditFlag.EXITS_EXCEED_CROSSINGS)
    if exits <= 1 and crossings.major_ways >= many_roads:
        flags.append(AuditFlag.FEW_EXITS_MANY_ROADS)
    if exits > 1 and crossings.boundary_crossings <= 1:
        flags.append(AuditFlag.MANY_EXITS_FEW_ROADS)
    if exits > 1 and crossings.major_ways == 0:
        flags.append(AuditFlag.ONLY_MINOR_ROADS)
    if ways == 0:
        flags.append(AuditFlag.NO_OSM_ROAD)
    return (*flags, *location)


def is_inconsistent(flags: tuple[AuditFlag, ...]) -> bool:
    """Motorla ham sayımın çeliştiği (elle bakılsa da açıklanamayacak) durum."""
    return AuditFlag.EXITS_EXCEED_CROSSINGS in flags
