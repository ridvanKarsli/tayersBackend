"""Arşiv kataloğu: arşivlenmiş dosyaları başka özelliklere sunan port.

Eşleştirme ve çekirdek motor, girdi dosyalarını (OSM, sınırlar, TÜİK, WorldCover) bu port
üzerinden bulur; arşivin iç yapısını bilmez.
"""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True, slots=True)
class ArchivedFile:
    source: str
    file_path: str  # Veri klasörüne göre göreli.
    checksum: str
    downloaded_at: datetime

    @property
    def file_name(self) -> str:
        return self.file_path.rsplit("/", 1)[-1]


class ArchiveCatalog(Protocol):
    def latest_files(self, source: str) -> Sequence[ArchivedFile]:
        """Kaynağın her dosya adı için en son arşivlenen sürüm (ada göre sıralı)."""
        ...

    def absolute_path(self, archived: ArchivedFile) -> Path: ...


def result_version(algorithm: int, files: Sequence[ArchivedFile], *extra: str) -> str:
    """Sonucun veri sürümü: onu üreten hesabın numarası ve girdilerinin özeti (``3-1f0c…``).

    Hesap kodu sonucu değiştirecek biçimde değişince numara artırılır; kayıtlı sonuçlar "güncel
    değil" sayılır ve kendiliğinden yenilenir.
    """
    return f"{algorithm}-{files_version(files, *extra)}"


def made_by(version: str, algorithm: int) -> bool:
    return version.startswith(f"{algorithm}-")


def files_version(files: Sequence[ArchivedFile], *extra: str) -> str:
    """Girdi dosyalarının özetlerinden kısa, kararlı bir veri sürümü.

    ``extra``: dosya olmayan girdilerin sürümleri (ör. önceki adımın veri sürümü). Sıra önemsizdir.
    """
    digest = hashlib.sha256()
    for checksum in sorted(f"{f.source}:{f.checksum}" for f in files):
        digest.update(checksum.encode())
    for value in sorted(extra):
        digest.update(f"+{value}".encode())
    return digest.hexdigest()[:16]
