"""TÜİK kayıtlarını OpenStreetMap yerleriyle eşleştirme kuralları.

Sıra:

1. **Birebir ad**: TÜİK'in bildirdiği ilçede (ve sınır çizgisindeki hatalar için küçük bir
   payla çevresinde), normalleştirilmiş adı birebir tutan yer. Nokta ilçe sınırının dışındaysa
   ya da ad yalnızca OSM'deki takma adla (eski ad, alternatif ad) tutuyorsa eşleşme *bulanık*
   sayılır ve elle kontrol örneklemine girebilir.
2. **Bulanık ad**: Birinci turda eşleşmeyen kayıtlar için, aynı bölgede Levenshtein mesafesi en
   fazla ``max_name_distance`` olan ad.
3. Kalanlar **eşleşmeyen** olarak raporlanır.

Atama küresel ve **en iyidir**: her turda (kayıt, aday) çiftleri, ortak aday üzerinden
birbirine bağlı gruplara ayrılır; her grupta önce eşleşen kayıt sayısı en büyüklenir, sonra
toplam maliyet en küçüklenir. Bir kayda ve bir yere en fazla bir atama yapılır. Maliyet, öncelik
sırasıyla: ad mesafesi, ilçe dışında olmak, niteleyici uyumu, yalnızca takma adla tutmak, yazımın
birebir olmaması, yer türü, niteleyicideki yere uzaklık, belediyeye uzaklık. Sonuç girdi sırasından
bağımsızdır.

Niteleyici: TÜİK eş adlı yerleri parantezle ayırır ("Yeniköy (Yerkesik)"); niteleyicisiz kayıt
merkezdekidir. OSM'de aynı bilgi ad etiketlerinde durur ("Yeniköy Karaova", "Merkez Yeniköy").
Uyuşan niteleyici tercih edilir, çelişen cezalandırılır; eşitlikte niteleyicinin adını taşıyan
yere (ör. Yerkesik) yakın aday seçilir.

Belediye: aynı ilçenin iki belediyesinde aynı adı taşıyan mahalleleri (Adıyaman/Merkez: "Yeşilyurt")
TÜİK yalnızca belediyeleriyle ayırır. Yer, hangi belediyenin yeri kesin bilinen mahallelerine ya da
kendi noktasına yakınsa onundur; köyler için aynı ilçenin öteki köylerine bakılır.

Seçim zorlama ise eşleşme *bulanık* sayılır: aynı derecede iyi ikinci bir yer boşta kalmışsa ya da
aynı yere aynı derecede uygun ikinci bir kayıt varsa.
"""

from __future__ import annotations

import random
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass

from tayers_analysis.settlements.domain.assignment import cheapest_assignment
from tayers_analysis.settlements.domain.settlement import (
    LocatedPlace,
    MatchStatus,
    OsmPlace,
    RegisteredSettlement,
    SettlementKind,
    SettlementMatch,
)
from tayers_analysis.shared.domain.geo import Area, Coordinate
from tayers_analysis.shared.domain.naming import (
    levenshtein,
    literal_name_key,
    name_qualifier,
    normalize_settlement_name,
    qualifier_words,
    settlement_name_keys,
)

_CENTRAL: frozenset[str] = frozenset({"merkez"})

# Maliyet, basamakları ölçütler olan tek bir sayıdır. Basamak öyle geniştir ki bir grubun metre
# cinsinden bütün uzaklıkları toplansa da bir üst ölçüte taşmaz.
_STEP = 10**9
_UNMATCHED_COST = _STEP**8  # Eşleşmemek her çiftten pahalıdır: önce eşleşme sayısı.


@dataclass(frozen=True, slots=True)
class MatchingRules:
    """Eşleştirme kuralları.

    ``place_types``: Aday yer türleri, tercih sırasıyla (aynı adı taşıyan bir ``village`` ile
    bir ``hamlet`` varsa köy tercih edilir). ``hamlet_types``: TÜİK'te karşılığı yoksa
    "nüfusu bilinmeyen mezra" olarak gösterilecek türler. ``clear_distance_ratio``: öteki seçenek
    en az bu kadar kat uzaksa belediye seçimi kesin sayılır. ``unknown_municipality_distance_m``:
    belediyesinin yeri bilinmeyen kaydın varsayılan uzaklığı.
    """

    max_name_distance: int
    place_types: tuple[str, ...]
    hamlet_types: frozenset[str]
    clear_distance_ratio: float
    unknown_municipality_distance_m: int

    def __post_init__(self) -> None:
        if self.max_name_distance < 0:
            raise ValueError("max_name_distance negatif olamaz.")
        if not self.place_types:
            raise ValueError("En az bir aday yer türü gerekir.")
        if not self.hamlet_types <= set(self.place_types):
            raise ValueError("Mezra türleri aday yer türleri arasında olmalıdır.")
        if self.clear_distance_ratio < 1:
            raise ValueError("clear_distance_ratio en az 1 olmalı.")

    def rank(self, place: OsmPlace) -> int:
        return self.place_types.index(place.place_type)


@dataclass(frozen=True, slots=True)
class MatchingResult:
    matches: tuple[SettlementMatch, ...]
    hamlets: tuple[LocatedPlace, ...]
    unused_places: tuple[LocatedPlace, ...]


@dataclass(frozen=True, slots=True)
class _Candidate:
    place: OsmPlace
    primary: frozenset[str]
    aliases: frozenset[str]
    inside: bool
    literal: str  # Birincil adın ek atılmamış anahtarı.


@dataclass(frozen=True, slots=True)
class _Pool:
    """Bir ilçenin çevresindeki yerler. ``landmarks`` aday olmayan kent ve kasabaları da içerir."""

    candidates: tuple[_Candidate, ...]
    landmarks: tuple[_Candidate, ...]

    def locations_named(self, keys: frozenset[str]) -> tuple[Coordinate, ...]:
        if not keys:
            return ()
        return tuple(
            c.place.location for c in self.landmarks if c.primary & keys or c.aliases & keys
        )


@dataclass(frozen=True, slots=True)
class _Pair:
    record: RegisteredSettlement
    candidate: _Candidate
    distance: int
    via_alias: bool
    qualifier: int  # 0 uyuşuyor, 1 bilgi yok, 2 çelişiyor
    anchor_m: int | None  # Niteleyicideki yere uzaklık; niteleyici yoksa ya da yeri bilinmiyorsa.

    @property
    def cell(self) -> tuple[str, int]:
        return self.record.key, self.candidate.place.osm_id

    def standing(self) -> tuple[int, bool, bool, int]:
        return (self.distance, self.candidate.inside, self.via_alias, self.qualifier)


class SettlementMatcher:
    """Eşleştirme kurallarını uygulayan domain servisi (G/Ç yapmaz)."""

    def __init__(self, rules: MatchingRules) -> None:
        self._rules = rules

    def match(
        self,
        registered: Iterable[RegisteredSettlement],
        places: Iterable[OsmPlace],
        districts: Mapping[str, Area],
    ) -> MatchingResult:
        """TÜİK kayıtlarını yerlerle eşleştirir.

        ``districts``: TÜİK ilçe adı → ilçe alanı. Kayıtların tüm ilçeleri burada olmalıdır.
        """
        records = sorted(registered, key=lambda r: (r.district, r.key))
        missing = sorted({r.district for r in records} - set(districts))
        if missing:
            raise ValueError(f"Sınırı bilinmeyen ilçeler: {', '.join(missing)}")
        places = list(places)
        pools = {name: self._pool(area, places) for name, area in districts.items()}

        decided: dict[str, SettlementMatch] = {}
        taken: set[int] = set()
        exact = [p for r in records for p in self._exact_pairs(r, pools[r.district])]
        municipalities = _Municipalities.known(records, pools, exact)
        self._assign(exact, municipalities, decided, taken)
        remaining = [r for r in records if r.key not in decided]
        fuzzy = [
            pair
            for r in remaining
            for pair in self._fuzzy_pairs(r, pools[r.district])
            if pair.candidate.place.osm_id not in taken
        ]
        self._assign(fuzzy, municipalities, decided, taken)

        eligible = [p for p in places if p.place_type in self._rules.place_types]
        hamlets, unused = self._leftovers(eligible, districts, taken)
        return MatchingResult(
            matches=tuple(
                decided.get(r.key)
                or SettlementMatch(registered=r, place=None, status=MatchStatus.UNMATCHED)
                for r in records
            ),
            hamlets=hamlets,
            unused_places=unused,
        )

    def _pool(self, area: Area, places: Sequence[OsmPlace]) -> _Pool:
        landmarks = _near(area, places)
        types = self._rules.place_types
        return _Pool(tuple(c for c in landmarks if c.place.place_type in types), tuple(landmarks))

    @staticmethod
    def _exact_pairs(record: RegisteredSettlement, pool: _Pool) -> list[_Pair]:
        target = settlement_name_keys(record.name)
        context = _QualifierContext.of(record, pool)
        pairs = []
        for candidate in pool.candidates:
            if target & candidate.primary:
                pairs.append(context.pair(candidate, 0, via_alias=False))
            elif target & candidate.aliases:
                pairs.append(context.pair(candidate, 0, via_alias=True))
        return pairs

    def _fuzzy_pairs(self, record: RegisteredSettlement, pool: _Pool) -> list[_Pair]:
        target = settlement_name_keys(record.name)
        limit = self._rules.max_name_distance
        context = _QualifierContext.of(record, pool)
        pairs = []
        for candidate in pool.candidates:
            primary = _distance(target, candidate.primary, limit)
            alias = _distance(target, candidate.aliases, limit)
            distance = min(primary, alias)
            if distance <= limit:
                pairs.append(context.pair(candidate, distance, via_alias=alias < primary))
        return pairs

    def _assign(
        self,
        pairs: Sequence[_Pair],
        municipalities: _Municipalities,
        decided: dict[str, SettlementMatch],
        taken: set[int],
    ) -> None:
        for group in _groups(pairs):
            for match in _Contest(group, self._rules, municipalities).matches():
                decided[match.registered.key] = match
                if match.place is not None:
                    taken.add(match.place.osm_id)

    def _leftovers(
        self, places: Sequence[OsmPlace], districts: Mapping[str, Area], taken: set[int]
    ) -> tuple[tuple[LocatedPlace, ...], tuple[LocatedPlace, ...]]:
        """Eşleşmeyen yerler: mezralar ayrı yerleşim olur, diğerleri elle kontrole gider."""
        hamlets: list[LocatedPlace] = []
        unused: list[LocatedPlace] = []
        for place in sorted(places, key=lambda p: p.osm_id):
            if place.osm_id in taken:
                continue
            district = next(
                (name for name, area in sorted(districts.items()) if area.contains(place.location)),
                None,
            )
            if district is None:
                continue  # İl dışında: başka ilin yeri.
            located = LocatedPlace(place, district)
            (hamlets if place.place_type in self._rules.hamlet_types else unused).append(located)
        return tuple(hamlets), tuple(unused)


class _Municipalities:
    """Belediyelerin bilinen yerleri: adını taşıyan yer ve yeri tartışmasız mahalleleri.

    Belediye adını taşıyan yer OSM'de her zaman bulunmaz; mahalleler ise ilçenin çoğunda birebir ve
    tek adayla eşleşir. Belediyesi olmayan kayıtlar (köyler) ilçede kendi aralarında gruptur.
    """

    def __init__(self, locations: Mapping[tuple[str, str], Sequence[Coordinate]]) -> None:
        self._locations = locations

    @classmethod
    def known(
        cls,
        records: Sequence[RegisteredSettlement],
        pools: Mapping[str, _Pool],
        exact: Sequence[_Pair],
    ) -> _Municipalities:
        locations: dict[tuple[str, str], list[Coordinate]] = defaultdict(list)
        for district, municipality in {_municipality_of(r) for r in records}:
            locations[district, municipality] += pools[district].locations_named(
                settlement_name_keys(municipality)
            )
        by_record = Counter(pair.record.key for pair in exact)
        by_place = Counter(pair.candidate.place.osm_id for pair in exact)
        for pair in exact:
            place = pair.candidate.place
            undisputed = by_record[pair.record.key] == by_place[place.osm_id] == 1
            if undisputed and pair.candidate.inside and not pair.via_alias:
                locations[_municipality_of(pair.record)].append(place.location)
        return cls(locations)

    def distance_m(self, pair: _Pair) -> int | None:
        """Yerin, kaydın belediyesinin bilinen en yakın noktasına uzaklığı; bilinmiyorsa boş."""
        return _nearest_m(
            pair.candidate.place.location, self._locations.get(_municipality_of(pair.record), ())
        )


def _municipality_of(record: RegisteredSettlement) -> tuple[str, str]:
    return record.district, record.municipality or ""


def _nearest_m(location: Coordinate, others: Iterable[Coordinate]) -> int | None:
    return min((round(location.distance_m(other)) for other in others), default=None)


class _Contest:
    """Birbirine bağlı kayıtlar ve yerler: kim hangi yeri alır, seçim ne kadar kesindir."""

    def __init__(
        self, pairs: Sequence[_Pair], rules: MatchingRules, municipalities: _Municipalities
    ) -> None:
        self._pairs = {pair.cell: pair for pair in pairs}
        self._rules = rules
        self._municipalities = municipalities
        self._chosen = self._cheapest()
        self._taken = {pair.candidate.place.osm_id for pair in self._chosen.values()}

    def matches(self) -> Iterator[SettlementMatch]:
        for pair in self._chosen.values():
            alternatives, rivals = self._spare_places(pair), self._rival_records(pair)
            certain = pair.distance == 0 and pair.candidate.inside and not pair.via_alias
            yield SettlementMatch(
                registered=pair.record,
                place=pair.candidate.place,
                status=(
                    MatchStatus.EXACT
                    if certain and alternatives == rivals == 0
                    else MatchStatus.FUZZY
                ),
                name_distance=pair.distance,
                outside_district=not pair.candidate.inside,
                alternatives=alternatives,
                rivals=rivals,
                via_alias=pair.via_alias,
            )

    def _cheapest(self) -> dict[str, _Pair]:
        """En iyi atama: önce eşleşme sayısı, sonra toplam maliyet."""
        if len(self._pairs) == 1:
            return {pair.record.key: pair for pair in self._pairs.values()}
        records = sorted({record for record, _ in self._pairs})
        places = sorted({place for _, place in self._pairs})
        # Her kaydın kendine ait bir "eşleşmeme" sütunu vardır; ötekiler ona kapalıdır.
        closed = _UNMATCHED_COST * 10
        costs = []
        for row, record in enumerate(records):
            pairs = [self._pairs.get((record, place)) for place in places]
            costs.append(
                [closed if pair is None else self._cost(pair) for pair in pairs]
                + [_UNMATCHED_COST if row == column else closed for column in range(len(records))]
            )
        return {
            record: self._pairs[record, places[column]]
            for record, column in zip(records, cheapest_assignment(costs), strict=True)
            if column < len(places)
        }

    def _cost(self, pair: _Pair) -> int:
        municipality_m = self._municipalities.distance_m(pair)
        if municipality_m is None:
            municipality_m = self._rules.unknown_municipality_distance_m
        digits = (
            pair.distance,
            not pair.candidate.inside,
            pair.qualifier,
            pair.via_alias,
            pair.candidate.literal != literal_name_key(pair.record.name),
            self._rules.rank(pair.candidate.place),
            pair.anchor_m or 0,
            municipality_m,
        )
        cost = 0
        for digit in digits:
            cost = cost * _STEP + int(digit)
        return cost

    def _spare_places(self, pair: _Pair) -> int:
        """Kayda aynı derecede uygun olup kimseye verilmemiş yerler."""
        return sum(
            1
            for other in self._pairs.values()
            if other.record is pair.record
            and other.standing() == pair.standing()
            and other.candidate.place.osm_id not in self._taken
        )

    def _rival_records(self, pair: _Pair) -> int:
        """Yere aynı derecede uygun öteki kayıtlar."""
        return sum(
            1
            for other in self._pairs.values()
            if other.candidate.place is pair.candidate.place
            and other.record is not pair.record
            and self._interchangeable(pair, other)
        )

    def _interchangeable(self, pair: _Pair, other: _Pair) -> bool:
        """Yer ``other`` kaydına verilse sonuç aynı derecede iyi olur muydu?

        Öteki kayıt başka bir yer aldıysa iki yerin değiş tokuşuna bakılır. Seçilen eşleşme
        belediyelere belirgin biçimde daha yakınsa eşitlik yoktur.
        """
        kept, swapped = [pair], [other]
        theirs = self._chosen.get(other.record.key)
        if theirs is not None:
            exchanged = self._pairs.get((pair.record.key, theirs.candidate.place.osm_id))
            if exchanged is None:
                return False
            kept.append(theirs)
            swapped.append(exchanged)
        if sorted(p.standing() for p in kept) != sorted(p.standing() for p in swapped):
            return False
        near, far = self._separation_m(kept), self._separation_m(swapped)
        if near is None or far is None:
            return True
        return far <= near or far < near * self._rules.clear_distance_ratio

    def _separation_m(self, pairs: Sequence[_Pair]) -> int | None:
        """Yerlerin, kayıtların niteleyicisindeki yere ya da belediyesine toplam uzaklığı."""
        total = 0
        for pair in pairs:
            known = (
                pair.anchor_m
                if pair.anchor_m is not None
                else self._municipalities.distance_m(pair)
            )
            if known is None:
                return None
            total += known
        return total


def _near(area: Area, places: Sequence[OsmPlace]) -> list[_Candidate]:
    pool = []
    for place in places:
        if not area.is_near(place.location):
            continue
        primary = settlement_name_keys(place.name)
        aliases = frozenset(k for alias in place.aliases for k in settlement_name_keys(alias))
        if primary or aliases:
            pool.append(
                _Candidate(
                    place,
                    primary,
                    aliases - primary,
                    inside=area.contains(place.location),
                    literal=literal_name_key(place.name),
                )
            )
    return pool


@dataclass(frozen=True, slots=True)
class _QualifierContext:
    """Bir kaydın niteleyicisi ve niteleyicinin adını taşıyan yerler."""

    record: RegisteredSettlement
    base_keys: frozenset[str]
    expected: frozenset[str]
    anchors: tuple[Coordinate, ...]

    @classmethod
    def of(cls, record: RegisteredSettlement, pool: _Pool) -> _QualifierContext:
        qualifier = name_qualifier(record.name)
        keys = frozenset(k for word in qualifier for k in settlement_name_keys(word))
        return cls(
            record,
            settlement_name_keys(record.name),
            qualifier or _home_words(record),
            pool.locations_named(keys),
        )

    def pair(self, candidate: _Candidate, distance: int, *, via_alias: bool) -> _Pair:
        place = candidate.place
        found = frozenset(
            word
            for name in (place.name, *place.aliases)
            for word in qualifier_words(name, self.base_keys)
        )
        if not found:
            qualifier = 1
        elif found & self.expected:
            qualifier = 0
        else:
            qualifier = 2
        anchor_m = _nearest_m(place.location, self.anchors)
        return _Pair(self.record, candidate, distance, via_alias, qualifier, anchor_m)


def _home_words(record: RegisteredSettlement) -> frozenset[str]:
    """Parantezli niteleyicisi olmayan kaydın OSM'de anılabileceği yer: belediyesi ya da merkez."""
    if record.municipality is None:
        return _CENTRAL
    town = frozenset(normalize_settlement_name(record.municipality).split())
    central = record.municipality in (record.district, record.province)
    return town | _CENTRAL if central else town


def _groups(pairs: Sequence[_Pair]) -> list[list[_Pair]]:
    """Ortak kayıt ya da aday üzerinden birbirine bağlı çift grupları (birleşim-bul)."""
    parent: dict[tuple[str, str | int], tuple[str, str | int]] = {}

    def root(node: tuple[str, str | int]) -> tuple[str, str | int]:
        parent.setdefault(node, node)
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    for pair in pairs:
        a = root(("r", pair.record.key))
        b = root(("p", pair.candidate.place.osm_id))
        if a != b:
            parent[max(a, b)] = min(a, b)
    groups: dict[tuple[str, str | int], list[_Pair]] = defaultdict(list)
    for pair in pairs:
        groups[root(("r", pair.record.key))].append(pair)
    return [groups[key] for key in sorted(groups, key=str)]


def _distance(targets: frozenset[str], names: frozenset[str], limit: int) -> int:
    return min(
        (levenshtein(target, name, limit) for target in targets for name in names),
        default=limit + 1,
    )


def is_rural(match: SettlementMatch, rural_place_types: frozenset[str]) -> bool:
    """Kayıt kırsal mı?

    TÜİK köyleri kırsaldır. Büyükşehirlerde eski köyler 2014'ten beri "mahalle" olarak kayıtlı
    olduğundan TÜİK türü yetmez; mahalle, OSM'de köy/mezra olarak işaretli bir yerle
    eşleşmişse kırsal sayılır.
    """
    if match.registered.kind is SettlementKind.VILLAGE:
        return True
    return match.place is not None and match.place.place_type in rural_place_types


@dataclass(frozen=True, slots=True)
class MatchingSummary:
    """Kabul ölçütü için sayımlar.

    Kırsal payda temkinlidir: eşleşmeyen köyler her zaman paydadadır. Eşleşmeyen mahallenin
    kırsal olup olmadığı OSM türünden anlaşılamaz:

    * Büyükşehirlerde (TÜİK'te hiç köy kaydı yok) eski köyler de mahalledir; eşleşmeyen mahalle
      kırsal paydaya eklenir, oran olduğundan yüksek görünemez.
    * Diğer illerde kırsal birimler köydür; mahalleler belediye sınırı içindedir (ilçe ve belde
      merkezleri). Eşleşmeyen mahalle kırsal paydaya eklenmez.
    """

    total: int
    exact: int
    fuzzy: int
    unmatched: int
    rural_total: int
    rural_matched: int

    @classmethod
    def of(
        cls, matches: Sequence[SettlementMatch], rural_place_types: frozenset[str]
    ) -> MatchingSummary:
        has_villages = any(m.registered.kind is SettlementKind.VILLAGE for m in matches)

        def counts(match: SettlementMatch) -> bool:
            if match.status is not MatchStatus.UNMATCHED:
                return is_rural(match, rural_place_types)
            return match.registered.kind is SettlementKind.VILLAGE or not has_villages

        rural = [m for m in matches if counts(m)]
        return cls(
            total=len(matches),
            exact=sum(1 for m in matches if m.status is MatchStatus.EXACT),
            fuzzy=sum(1 for m in matches if m.status is MatchStatus.FUZZY),
            unmatched=sum(1 for m in matches if m.status is MatchStatus.UNMATCHED),
            rural_total=len(rural),
            rural_matched=sum(1 for m in rural if m.status is not MatchStatus.UNMATCHED),
        )

    @property
    def rural_match_rate(self) -> float:
        return self.rural_matched / self.rural_total if self.rural_total else 0.0

    def meets(self, min_match_rate: float) -> bool:
        """Kabul eşiğinin eşleşme oranı kısmı sağlanıyor mu?

        Bulanık eşleşmelerin hata oranı ancak elle kontrolle bilinebilir; o kısım rapordaki
        örneklem doldurulunca değerlendirilir.
        """
        return self.rural_total > 0 and self.rural_match_rate >= min_match_rate


def review_sample(
    matches: Sequence[SettlementMatch], size: int, seed: int
) -> list[SettlementMatch]:
    """Elle kontrol için bulanık eşleşmelerden tekrarlanabilir rastgele örneklem."""
    fuzzy = sorted((m for m in matches if m.status is MatchStatus.FUZZY), key=_review_order)
    if len(fuzzy) <= size:
        return fuzzy
    return sorted(random.Random(seed).sample(fuzzy, size), key=_review_order)


def _review_order(match: SettlementMatch) -> tuple[str, str]:
    """Kontrol örnekleminin sırası: TÜİK kodu, sonra tür (köy ve mahalle aynı kodu taşıyabilir)."""
    return (match.registered.tuik_code, match.registered.kind.value)
