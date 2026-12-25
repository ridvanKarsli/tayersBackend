"""Zamanlayıcı ve yayım kapısı ayarları."""

from __future__ import annotations

from typing import Annotated

from pydantic import Field

from tayers_analysis.shared.application.config.base import (
    FrozenModel,
    PositiveFloat,
    PositiveInt,
    Ratio,
)


class PublishGate(FrozenModel):
    """Otomatik güncellemenin kalite kapısı.

    Zamanlayıcının ürettiği sonuç yayımlanmış sonuçla karşılaştırılır; eşik aşılırsa yeni sonuç
    yazılmaz, eskisi kalır ve iş "bekletildi" olarak kaydedilir.
    """

    # Daha önce puanlanmış yerleşimlerden risk sınıfı değişenlerin en çok payı (il başına).
    max_class_change_ratio: Ratio
    # Puanlanan yerleşim sayısının en çok düşüş payı (il başına).
    max_scored_drop_ratio: Ratio
    # SP ürününün yüklü tespit sayısının en çok düşüş payı (eksik indirmeye karşı).
    max_detection_drop_ratio: Ratio
    # Yeniden eşleştirmede il yerleşim sayısının en çok değişim payı.
    max_settlement_change_ratio: Ratio
    # Daha önce değerlendirilmiş yerleşimlerden bağımsız çıkış sayısı değişenlerin en çok payı.
    max_exit_change_ratio: Ratio


class ScheduledJob(FrozenModel):
    interval_hours: PositiveFloat


class Automation(FrozenModel):
    tick_s: Annotated[int, Field(ge=5)]  # İşlerin vakti bu aralıkla kontrol edilir.
    retry_after_min: PositiveInt  # Hatalı ya da bekletilen iş en erken bu kadar sonra denenir.
    jobs: Annotated[dict[str, ScheduledJob], Field(min_length=1)]
    publish_gate: PublishGate
    # Sayılan yangın verisinin son günü bundan eskiyse iş hatalı kapanır (uydu durdu mu?).
    fire_data_max_age_days: PositiveInt
    # Her gün yeniden indirilen kaynakların diskte tutulan kopya sayısı (kaynak → sayı).
    keep_copies: dict[str, PositiveInt] = Field(default_factory=dict)
    # Docker diskinde ya da veri klasörünün diskinde bundan az boş yer varsa iş başlatılmaz.
    min_free_disk_gb: Annotated[float, Field(gt=0)] = 5.0
