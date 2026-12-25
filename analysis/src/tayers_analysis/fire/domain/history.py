"""Geçmiş yangın penceresi.

Pencere kesim tarihinden (``history_cutoff``) önceki ``years`` yıldır; kesim günü dahil değildir.
Yayın hesabında kesim tarihi bugündür; doğrulamada her olayın başlangıç tarihidir, böylece olayın
kendisi ve sonrası girdiye karışmaz.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True, slots=True)
class HistoryWindow:
    start: date
    end: date

    def __post_init__(self) -> None:
        if self.start >= self.end:
            raise ValueError("Pencere başlangıcı bitişten önce olmalı.")

    @classmethod
    def before(cls, cutoff: date, years: int) -> HistoryWindow:
        """Kesim tarihinden önceki ``years`` yıl. 29 Şubat, artık olmayan yılda 28 Şubat olur."""
        if years < 1:
            raise ValueError("years en az 1 olmalı.")
        year = cutoff.year - years
        try:
            start = cutoff.replace(year=year)
        except ValueError:  # 29 Şubat
            start = date(year, 2, 28)
        return cls(start, cutoff)
