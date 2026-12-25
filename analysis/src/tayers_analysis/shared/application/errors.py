"""Application katmanı hataları.

Port uygulamaları kendi teknik hatalarını (ör. psycopg) bunlara çevirir; üst katmanlar hangi
sürücünün kullanıldığını bilmek zorunda kalmaz.
"""

from tayers_analysis.shared.domain.errors import TayersError


class DataStoreError(TayersError):
    """Veri deposu okuma ya da yazmayı reddetti (ör. yetki, kısıt)."""


class DataStoreUnavailableError(DataStoreError):
    """Veri deposuna ulaşılamıyor."""


class SchemaNotInitializedError(TayersError):
    """Veritabanında henüz hiçbir Flyway geçişi uygulanmamış."""


class ConfigurationError(TayersError):
    """Ayar dosyası, ortam ya da ön koşul eksik ya da hatalı; ileti ne yapılacağını söyler."""


class DownloadError(TayersError):
    pass


class UnexpectedResponseError(DownloadError):
    """Sunucu başarısız bir durum koduyla yanıt verdi; açıklamasının ilk satırı saklanır."""

    def __init__(self, message: str, status: int, explanation: str) -> None:
        super().__init__(message)
        self.status = status
        self.explanation = explanation


class RateLimitedError(DownloadError):
    """İstek sınırı aşıldı (HTTP 429); bir süre beklemek gerekir."""


class RemoteFileNotFoundError(DownloadError):
    """HTTP 404."""


class IntegrityError(DownloadError):
    """İndirilen dosya yayıncının sağlama toplamıyla uyuşmuyor."""


class UnknownDataSourceError(TayersError):
    pass


class InputDataError(TayersError):
    """Girdi dosyası beklenen biçimde değil (ör. TÜİK tablosu, sınır dosyası, OSM kesiti)."""


class OutputWriteError(TayersError):
    """Rapor ya da ara dosya diske yazılamadı."""


class WriteInProgressError(TayersError):
    """Yazma kilidi başka bir süreçte: iki süreç aynı anda arşive ya da tablolara yazamaz."""


class PublishHeldError(TayersError):
    """Yeni sonuç kalite kapısını geçemedi: yazılmadı, yayımlanmış sonuç yerinde kaldı."""

    def __init__(self, reasons: list[str]) -> None:
        super().__init__("Kalite kapısı: " + "; ".join(reasons))
        self.reasons = tuple(reasons)
