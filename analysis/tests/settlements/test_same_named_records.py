"""Aynı ilçede aynı adı taşıyan kayıtlar: belediye çapası ve belirsiz seçimin işaretlenmesi.

Koordinatlar ve nüfuslar gerçektir (OSM noktaları, TÜİK ADNKS 2025).
"""

import pytest

from tayers_analysis.settlements.domain.matching import (
    MatchingResult,
    MatchingRules,
    SettlementMatcher,
)
from tayers_analysis.settlements.domain.settlement import (
    MatchStatus,
    OsmElement,
    OsmPlace,
    RegisteredSettlement,
    SettlementKind,
    SettlementMatch,
)
from tayers_analysis.shared.domain.geo import Coordinate

RULES = MatchingRules(
    max_name_distance=2,
    place_types=("village", "neighbourhood"),
    hamlet_types=frozenset(),
    clear_distance_ratio=2.0,
    unknown_municipality_distance_m=7000,
)


class Everywhere:
    def contains(self, point: Coordinate) -> bool:
        return True

    def is_near(self, point: Coordinate) -> bool:
        return True


def record(
    code: str, name: str, municipality: str | None, population: int = 100
) -> RegisteredSettlement:
    kind = SettlementKind.VILLAGE if municipality is None else SettlementKind.NEIGHBOURHOOD
    return RegisteredSettlement(
        code, 2025, "Adıyaman", "Merkez", name, kind, population, municipality
    )


def place(
    osm_id: int, name: str, lat: float, lon: float, *aliases: str, kind: str = "neighbourhood"
) -> OsmPlace:
    return OsmPlace(OsmElement.NODE, osm_id, kind, name, Coordinate(lon, lat), aliases)


def run(records: list[RegisteredSettlement], places: list[OsmPlace]) -> MatchingResult:
    return SettlementMatcher(RULES).match(records, places, {"Merkez": Everywhere()})


def by_population(result: MatchingResult) -> dict[int, SettlementMatch]:
    return {m.registered.population: m for m in result.matches}


def place_id(match: SettlementMatch) -> int | None:
    return match.place.osm_id if match.place else None


CENTRE = place(1, "Yeşilyurt", 37.7708, 38.2890)
TOWN = place(2, "Yeşilyurt", 37.8367, 38.4455)
SITELER = place(3, "Siteler", 37.7658, 38.2924)
YAKACIK = place(4, "Yakacık", 37.8520, 38.4366)


@pytest.mark.parametrize(("central", "town"), [("441", "468"), ("468", "441")])
def test_neighbourhoods_of_two_municipalities_are_not_swapped(central: str, town: str) -> None:
    # Adıyaman/Merkez: 18.034 kişilik Yeşilyurt kentte, 330 kişilik olan Kömür beldesinde.
    # Eşitliği TÜİK kodunun sırası bozuyordu ve nüfuslar yer değiştiriyordu.
    result = by_population(
        run(
            [
                record(central, "Yeşilyurt", "Adıyaman", 18_034),
                record(town, "Yeşilyurt", "Kömür", 330),
                record("432", "Siteler", "Adıyaman", 1),
                record("467", "Yakacık", "Kömür", 2),
            ],
            [CENTRE, TOWN, SITELER, YAKACIK],
        )
    )

    assert place_id(result[18_034]) == CENTRE.osm_id
    assert place_id(result[330]) == TOWN.osm_id
    assert result[18_034].status is result[330].status is MatchStatus.EXACT


@pytest.mark.parametrize(("central", "town"), [("10613", "10623"), ("10623", "10613")])
def test_single_place_goes_to_the_municipality_it_is_in(central: str, town: str) -> None:
    # Bilecik/Merkez: tek Ertuğrulgazi noktası kentte; Vezirhan'dakinin OSM'de noktası yok.
    result = by_population(
        run(
            [
                record(central, "Ertuğrulgazi", "Adıyaman", 12_100),
                record(town, "Ertuğrulgazi", "Vezirhan", 54),
                record("10614", "Gazipaşa", "Adıyaman", 1),
            ],
            [
                place(1, "Ertuğrulgazi", 40.1364, 29.9779),
                place(2, "Gazipaşa", 40.1414, 29.9779),
                place(3, "Vezirhan", 40.2400, 30.0300, kind="town"),
            ],
        )
    )

    assert place_id(result[12_100]) == 1
    assert result[12_100].status is MatchStatus.EXACT
    assert result[54].status is MatchStatus.UNMATCHED


def test_villages_of_the_district_stand_for_a_village() -> None:
    # Artvin/Murgul: 64 kişilik Küre köyü ile 3.794 kişilik Küre mahallesi.
    result = by_population(
        run(
            [
                record("3992", "Küre", None, 64),
                record("10010", "Küre", "Murgul", 3_794),
                record("389171", "Soğuksu", None, 1),
                record("3988", "Damar", "Murgul", 2),
            ],
            [
                place(1, "Küre", 41.2953, 41.5667),
                place(2, "Soğuksu", 41.2832, 41.5490),
                place(3, "Damar", 41.2528, 41.5887),
            ],
        )
    )

    assert place_id(result[64]) == 1
    assert result[64].status is MatchStatus.EXACT
    assert result[3_794].status is MatchStatus.UNMATCHED


@pytest.mark.parametrize("municipality", ["Adıyaman", "Kömür"])
def test_place_with_two_equal_claims_is_marked_uncertain(municipality: str) -> None:
    # Belediyelerin yeri bilinmiyor ya da ikisi aynı belediyede: yer birine verilir ama kesin değil.
    result = run(
        [record("1", "Yeşilyurt", "Adıyaman"), record("2", "Yeşilyurt", municipality)], [CENTRE]
    )

    given, left = sorted(result.matches, key=lambda m: m.place is None)
    assert (given.status, given.rivals) == (MatchStatus.FUZZY, 1)
    assert left.status is MatchStatus.UNMATCHED


def test_swap_that_is_almost_as_good_is_marked_uncertain() -> None:
    # İki yer de iki belediyeye benzer uzaklıkta: takas, seçilenin iki katı uzak değil.
    records = [
        record("1", "Yeşilyurt", "Adıyaman", 1),
        record("2", "Yeşilyurt", "Kömür", 2),
        record("3", "Siteler", "Adıyaman", 3),
        record("4", "Yakacık", "Kömür", 4),
    ]
    towns = [place(3, "Siteler", 37.80, 38.30), place(4, "Yakacık", 37.80, 38.40)]
    near = [place(1, "Yeşilyurt", 37.80, 38.34), place(2, "Yeşilyurt", 37.80, 38.36)]
    apart = [place(1, "Yeşilyurt", 37.80, 38.32), place(2, "Yeşilyurt", 37.80, 38.38)]

    unclear, clear = (
        by_population(run(records, near + towns)),
        by_population(run(records, apart + towns)),
    )

    assert [place_id(unclear[n]) for n in (1, 2)] == [place_id(clear[n]) for n in (1, 2)] == [1, 2]
    assert [(unclear[n].status, unclear[n].rivals) for n in (1, 2)] == [(MatchStatus.FUZZY, 1)] * 2
    assert [(clear[n].status, clear[n].rivals) for n in (1, 2)] == [(MatchStatus.EXACT, 0)] * 2


@pytest.mark.parametrize(("lat", "owner"), [(37.7958, 1), (37.8558, 2)])
def test_municipality_without_known_location_is_assumed_to_be_seven_km_away(
    lat: float, owner: int
) -> None:
    # Siteler 37,7658 enleminde; yerler ona 3,3 ve 10 km uzakta.
    result = by_population(
        run(
            [
                record("1", "Yeşilyurt", "Adıyaman", 1),
                record("2", "Yeşilyurt", "Kömür", 2),
                record("3", "Siteler", "Adıyaman", 3),
            ],
            [place(1, "Yeşilyurt", lat, 38.2924), SITELER],
        )
    )

    assert place_id(result[owner]) == 1
    assert (result[owner].status, result[owner].rivals) == (MatchStatus.FUZZY, 1)


@pytest.mark.parametrize(("alias", "owner"), [("Merkez Yeşilyurt", 1), ("Kömür Yeşilyurt", 2)])
def test_municipality_named_in_osm_decides_without_distances(alias: str, owner: int) -> None:
    result = by_population(
        run(
            [record("1", "Yeşilyurt", "Adıyaman", 1), record("2", "Yeşilyurt", "Kömür", 2)],
            [place(1, "Yeşilyurt", 37.80, 38.30, alias)],
        )
    )

    assert place_id(result[owner]) == 1
    assert result[owner].status is MatchStatus.EXACT


def test_municipality_node_is_a_landmark_but_never_a_settlement() -> None:
    result = run([record("1", "Kömür", "Kömür")], [place(1, "Kömür", 37.85, 38.44, kind="town")])

    assert [m.status for m in result.matches] == [MatchStatus.UNMATCHED]
    assert result.hamlets == result.unused_places == ()
