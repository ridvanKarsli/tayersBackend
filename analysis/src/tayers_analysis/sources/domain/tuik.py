"""TÜİK ADNKS kaydı: nüfusu kayıtlı köy ya da mahalle (kaynak verisi).

TÜİK köyleri ve mahalleleri ayrı numaralandırır: 675 numaralı köy ile 675 numaralı mahalle farklı
yerlerdir (Türkiye genelinde 2.731 kod iki türde de geçer, 187'si aynı ilde). Bu yüzden kaydın
kimliği tür + koddur (``key``); yalnızca koda göre tekilleştirmek kayıt kaybettirir.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

# Kayda yeni bilgi eklenince artırılır: kaynak tablosu aynı dosyalardan yeniden yüklenir.
RECORD_FORMAT = "kayit:3"


class SettlementKind(StrEnum):
    VILLAGE = "köy"
    NEIGHBOURHOOD = "mahalle"


@dataclass(frozen=True, slots=True)
class RegisteredSettlement:
    """TÜİK ADNKS'de nüfusu kayıtlı bir köy ya da mahalle.

    ``municipality``: mahallenin bağlı olduğu belediye ("Kömür"); köyde yoktur. Aynı ilçede aynı
    adı taşıyan mahalleleri ayıran tek resmî bilgidir.
    """

    tuik_code: str
    year: int
    province: str
    district: str
    name: str
    kind: SettlementKind
    population: int
    municipality: str | None = None

    @property
    def key(self) -> str:
        return tuik_key(self.kind, self.tuik_code)

    def __post_init__(self) -> None:
        if not self.tuik_code.isdigit():
            raise ValueError(f"TÜİK kodu yalnızca rakamdan oluşmalı: {self.tuik_code!r}")
        if self.population < 0:
            raise ValueError(f"Nüfus negatif olamaz: {self.tuik_code}")
        if not (self.province and self.district and self.name):
            raise ValueError(f"İl, ilçe ve ad boş olamaz: {self.tuik_code}")


def tuik_key(kind: SettlementKind, code: str) -> str:
    return f"{kind.value}:{code}"
