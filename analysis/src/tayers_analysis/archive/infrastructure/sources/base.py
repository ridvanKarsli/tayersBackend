"""Tek URL'den indirilen kaynakların ortak tabanı.

Alt sınıflar ``plan`` yazar (hangi dosya, hangi adresten; ``locator`` = URL). İndirme, devam
ettirme ve yeniden deneme indiricinin işidir. Doğrulama gereken kaynaklar ``_verifier``'ı yazar;
doğrulama dosya hedef adına taşınmadan önce çalışır.
"""

from abc import ABC, abstractmethod
from collections.abc import Sequence
from pathlib import Path

from tayers_analysis.archive.application.ports import FileDownloader, FileVerifier
from tayers_analysis.archive.domain.archive import PlannedFile


class DownloadingSource(ABC):
    source_id: str
    license: str
    description: str

    def __init__(self, downloader: FileDownloader) -> None:
        self._downloader = downloader

    @abstractmethod
    def plan(self) -> Sequence[PlannedFile]: ...

    def fetch(self, planned: PlannedFile, destination: Path) -> None:
        self._downloader.download(planned.locator, destination, self._verifier(planned))

    def _verifier(self, planned: PlannedFile) -> FileVerifier | None:  # noqa: ARG002
        return None


def tile_label(lat: int, lon: int, *, lat_digits: int, lon_digits: int, suffix: str = "") -> str:
    """Karo etiketi: ``N36E027`` ya da ``suffix='_00'`` ile ``N36_00_E027_00``."""
    lat_part = f"{'N' if lat >= 0 else 'S'}{abs(lat):0{lat_digits}d}{suffix}"
    lon_part = f"{'E' if lon >= 0 else 'W'}{abs(lon):0{lon_digits}d}{suffix}"
    separator = "_" if suffix else ""
    return f"{lat_part}{separator}{lon_part}"
