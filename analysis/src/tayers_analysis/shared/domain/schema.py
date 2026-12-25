"""Veritabanı şema sürümü ve uyumluluk kuralı.

Şemanın tek sahibi API'deki Flyway'dir. Analiz motoru yazmaya başlamadan önce veritabanının
beklediği sürümde olduğunu doğrular; yoksa olmayan ya da anlamı değişmiş sütunlara yazardı.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum, unique
from functools import total_ordering

from tayers_analysis.shared.domain.errors import InvalidSchemaVersionError

# Flyway sürümleri "1", "1.1", "2.0.3" biçimindedir.
_VERSION_PATTERN = re.compile(r"^\d+(\.\d+)*$")


@total_ordering
@dataclass(frozen=True, slots=True)
class SchemaVersion:
    """Flyway sürüm numarası.

    Sayısal parçalar olarak saklanır; böylece "1.10" > "1.9" doğru sıralanır.
    Sondaki sıfırlar anlam taşımaz: "1" ile "1.0" eşittir.
    """

    parts: tuple[int, ...]

    @classmethod
    def parse(cls, text: str) -> SchemaVersion:
        cleaned = text.strip()
        if not _VERSION_PATTERN.fullmatch(cleaned):
            raise InvalidSchemaVersionError(f"Geçersiz şema sürümü: {text!r}")
        return cls(_strip_trailing_zeros(tuple(int(part) for part in cleaned.split("."))))

    def __lt__(self, other: object) -> bool:
        if not isinstance(other, SchemaVersion):
            return NotImplemented
        return self.parts < other.parts

    def __str__(self) -> str:
        return ".".join(str(part) for part in self.parts)


def _strip_trailing_zeros(parts: tuple[int, ...]) -> tuple[int, ...]:
    """(1, 0, 0) -> (1,). Tek parça her zaman korunur: (0,) -> (0,)."""
    trimmed = list(parts)
    while len(trimmed) > 1 and trimmed[-1] == 0:
        trimmed.pop()
    return tuple(trimmed)


@unique
class SchemaCompatibility(Enum):
    COMPATIBLE = "compatible"
    DATABASE_BEHIND = "database_behind"  # API henüz yeni geçişi uygulamadı.
    DATABASE_AHEAD = "database_ahead"  # Analiz motoru güncellenmeli.

    @classmethod
    def evaluate(cls, expected: SchemaVersion, actual: SchemaVersion) -> SchemaCompatibility:
        """Beklenen ve gerçek sürümü karşılaştırır.

        Kural kesin eşitliktir: farklı her sürüm, tablo yapısının da farklı
        olabileceği anlamına gelir.
        """
        if actual == expected:
            return cls.COMPATIBLE
        return cls.DATABASE_BEHIND if actual < expected else cls.DATABASE_AHEAD
