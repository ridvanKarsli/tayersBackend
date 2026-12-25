"""Tahliye risk puanı: yangın çıkarsa bu yerleşimden kaçmak ne kadar zor?

Puan **mutlak** bir ölçektir (0-100): yerleşim başka yerleşimlerle kıyaslanmaz, başka bir il
eklenince puanı değişmez ve her puan bileşenlerine ayrılarak açıklanabilir. "Yangın çıkma
olasılığı" değil, **yangın anında tahliye zorluğu** ölçülür; geçmiş yangınlar yalnızca küçük
bir bileşendir.

Beş blok toplanır; puanları ve sınıf aralıkları ayarlardan gelir (``risk_score``). En ağır blok
bağımsız çıkış sayısıdır (Cova 2005; Mati 2018 ve Paradise 2018 felaketlerinde kayıpların büyük
kısmı tek ya da az çıkışlı yerleşimlerde yolda sıkışmadan oldu):

* ``exits``: bağımsız (düğüm-ayrık) çıkış sayısı;
* ``exit_forest``: en az ormanlı çıkışın ilk 5 km koridorunun orman oranı; çıkış yoksa blok dolu;
* ``capacity``: çıkış sayısı hane sayısına göre yetersiz mi (Cova tablosu);
* ``surroundings``: yerleşimin 1 km çevresindeki orman oranı;
* ``history``: son 10 yılda 5 km çevredeki yangın tespiti, doyum sayısına kadar.

Tek çıkışlı yerleşim yalnız çıkış bloğuyla "Yüksek" sınıfına girer. Bilinmeyen bir bileşen (ör.
hanesi bilinmeyen mezra) 0 sayılır ve dökümde ``None`` olarak işaretlenir; böylece eksik veri puanı
şişirmez.

Sınıf her zaman **yuvarlanmış** puandan türetilir: saklanan puan ile sınıf hiçbir zaman çelişmez.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

_SCORE_MAX = 100.0
_TOLERANCE = 1e-9


@dataclass(frozen=True, slots=True)
class RiskInputs:
    """Bir yerleşimin puan girdileri (``None`` = bilinmiyor)."""

    exits: int
    exit_forest_ratio: float | None
    capacity_deficit: bool | None
    forest_contact_ratio: float | None
    fire_history_count: int | None

    def __post_init__(self) -> None:
        if self.exits < 0:
            raise ValueError("Çıkış sayısı negatif olamaz.")
        for ratio in (self.exit_forest_ratio, self.forest_contact_ratio):
            if ratio is not None and not 0 <= ratio <= 1:
                raise ValueError("Oranlar 0 ile 1 arasında olmalı.")
        if self.fire_history_count is not None and self.fire_history_count < 0:
            raise ValueError("Yangın tespiti sayısı negatif olamaz.")


@dataclass(frozen=True, slots=True)
class RiskPoints:
    """Blokların azami puanları ve eşikleri (ayarlardan gelir)."""

    exit_count_points: Mapping[int, float]  # çıkış sayısı → puan; listede olmayan sayı → 0
    exit_forest_max: float
    capacity_deficit: float
    surroundings_max: float
    history_max: float
    history_saturation_count: int

    def __post_init__(self) -> None:
        values = (
            *self.exit_count_points.values(),
            self.exit_forest_max,
            self.capacity_deficit,
            self.surroundings_max,
            self.history_max,
        )
        if any(v < 0 for v in values):
            raise ValueError("Puanlar negatif olamaz.")
        if any(k < 0 for k in self.exit_count_points):
            raise ValueError("Çıkış sayısı negatif olamaz.")
        counts = sorted(self.exit_count_points)
        if any(
            self.exit_count_points[a] < self.exit_count_points[b]
            for a, b in zip(counts, counts[1:], strict=False)
        ):
            raise ValueError("Çıkış puanı çıkış sayısı arttıkça azalmalı.")
        if self.history_saturation_count < 1:
            raise ValueError("history_saturation_count en az 1 olmalı.")
        if abs(self.maximum - _SCORE_MAX) > _TOLERANCE:
            raise ValueError(f"Blokların azami toplamı 100 olmalı; şu an {self.maximum}.")

    @property
    def maximum(self) -> float:
        exits = max(self.exit_count_points.values(), default=0.0)
        return (
            exits
            + self.exit_forest_max
            + self.capacity_deficit
            + self.surroundings_max
            + self.history_max
        )


@dataclass(frozen=True, slots=True)
class RiskBand:
    """Bir risk sınıfı: ``[low, high)``; son sınıf üst sınırı da içerir."""

    name: str
    low: float
    high: float


@dataclass(frozen=True, slots=True)
class RiskBreakdown:
    """Puanın blok blok dökümü; ``None`` = o blok için veri yok (0 sayıldı)."""

    exits: float
    exit_forest: float | None
    capacity: float | None
    surroundings: float | None
    history: float | None

    def total(self) -> float:
        return sum(
            part or 0.0
            for part in (
                self.exits,
                self.exit_forest,
                self.capacity,
                self.surroundings,
                self.history,
            )
        )

    def as_dict(self) -> dict[str, float | None]:
        return {
            "exits": self.exits,
            "exit_forest": self.exit_forest,
            "capacity": self.capacity,
            "surroundings": self.surroundings,
            "history": self.history,
        }


@dataclass(frozen=True, slots=True)
class RiskScore:
    score: float
    risk_class: str
    breakdown: RiskBreakdown


class RiskModel:
    """Blok puanları ve sınıflarla puanlama. Her yerleşim bağımsız puanlanır."""

    def __init__(self, points: RiskPoints, bands: Sequence[RiskBand]) -> None:
        if not bands:
            raise ValueError("En az bir risk sınıfı gerekir.")
        ordered = sorted(bands, key=lambda band: band.low)
        if (
            ordered[0].low != 0
            or ordered[-1].high != _SCORE_MAX
            or any(a.high != b.low for a, b in zip(ordered, ordered[1:], strict=False))
        ):
            raise ValueError("Risk sınıfları 0-100 aralığını boşluksuz örtmeli.")
        self._points = points
        self._bands = tuple(ordered)

    def score(self, item: RiskInputs) -> RiskScore:
        breakdown = self.breakdown(item)
        rounded = round(breakdown.total(), 2)
        return RiskScore(rounded, self.band_of(rounded), breakdown)

    def breakdown(self, item: RiskInputs) -> RiskBreakdown:
        p = self._points
        if item.exits == 0:
            exit_forest: float | None = p.exit_forest_max
        elif item.exit_forest_ratio is None:
            exit_forest = None
        else:
            exit_forest = round(p.exit_forest_max * item.exit_forest_ratio, 2)
        return RiskBreakdown(
            exits=float(p.exit_count_points.get(item.exits, 0.0)),
            exit_forest=exit_forest,
            capacity=(
                None
                if item.capacity_deficit is None
                else (p.capacity_deficit if item.capacity_deficit else 0.0)
            ),
            surroundings=(
                None
                if item.forest_contact_ratio is None
                else round(p.surroundings_max * item.forest_contact_ratio, 2)
            ),
            history=(
                None
                if item.fire_history_count is None
                else round(
                    p.history_max * min(1.0, item.fire_history_count / p.history_saturation_count),
                    2,
                )
            ),
        )

    def band_of(self, score: float) -> str:
        if not 0 <= score <= _SCORE_MAX:
            raise ValueError("Puan 0-100 arasında olmalı.")
        for band in self._bands:
            if score < band.high:
                return band.name
        return self._bands[-1].name
