"""Portlar: application katmanının dış dünyadan beklediği yetenekler.

Her port küçük ve tek amaçlıdır. Gerçek uygulamalar
``infrastructure`` katmanındadır; testlerde sahte (fake) uygulamalar kullanılır.
"""

from collections.abc import Callable, Sequence
from datetime import date
from pathlib import Path, PurePosixPath
from typing import Protocol

from tayers_analysis.archive.domain.archive import ArchiveEntry, PlannedFile

# İndirilen dosyayı hedef adına taşınmadan önce doğrular; uyuşmazlıkta ``IntegrityError``.
FileVerifier = Callable[[Path], None]


class FileDownloader(Protocol):
    def download(self, url: str, destination: Path, verify: FileVerifier | None = None) -> None:
        """Dosyayı ``destination`` yoluna indirir; kesilen indirmeyi sürdürür.

        Hedef adda hiçbir zaman yarım ya da doğrulanmamış dosya bulunmaz. Dosya sunucuda yoksa
        ``RemoteFileNotFoundError``, alınamadıysa ``DownloadError`` verir.
        """
        ...


class RemoteReader(Protocol):
    """Küçük uzak yanıtları (katalog JSON'u, sağlama toplamı metni, CSV parçası) okur."""

    def get_json(self, url: str) -> object: ...

    def get_text(self, url: str) -> str: ...


class RemoteProbe(Protocol):
    def exists(self, url: str) -> bool: ...


class ArchiveRegistry(Protocol):
    def find_path_by_checksum(self, source: str, checksum: str) -> str | None:
        """Aynı içerik daha önce arşivlendiyse onun yolunu döndürür."""
        ...

    def find_latest_path_by_name(self, source: str, file_name: str) -> str | None:
        """Bu adla arşivlenmiş en son dosyanın yolu (değişmeyen dosyaları atlamak için)."""
        ...

    def record(self, entry: ArchiveEntry) -> bool:
        """Kaydı ekler. Aynı içerik eşzamanlı başka bir çalıştırmayla zaten eklendiyse ``False``."""
        ...


class ArchiveStorage(Protocol):
    """Yerel arşiv klasörü (``data/raw/{kaynak}/{tarih}/``). Dosya sistemi ayrıntısını gizler."""

    def destination(self, source_id: str, day: date, file_name: str) -> Path: ...

    def exists(self, path: Path) -> bool: ...

    def checksum(self, path: Path) -> str: ...

    def relative(self, path: Path) -> PurePosixPath: ...

    def discard(self, path: Path) -> None:
        """Gereksiz kopyayı siler; klasör boş kalırsa onu da kaldırır."""
        ...

    def copy_into(self, source_file: Path, destination: Path) -> None:
        """Yerel bir dosyayı arşive kopyalar (elle indirilen kaynaklar için)."""
        ...

    def remove_stale_partials(self, source_id: str, today: date) -> None: ...


class DataSource(Protocol):
    """Bir veri kaynağı.

    ``plan`` hangi dosyaların arşive gireceğini söyler; ``fetch`` kendi planladığı tek bir
    dosyayı verilen yola eksiksiz yazar. ``PlannedFile.locator`` yalnızca planı üreten
    kaynak tarafından yorumlanır.
    """

    @property
    def source_id(self) -> str: ...

    @property
    def license(self) -> str: ...

    @property
    def description(self) -> str: ...

    def plan(self) -> Sequence[PlannedFile]: ...

    def fetch(self, planned: PlannedFile, destination: Path) -> None:
        """Dosya kaynakta yoksa ``RemoteFileNotFoundError``, alınamadıysa ``DownloadError``."""
        ...
