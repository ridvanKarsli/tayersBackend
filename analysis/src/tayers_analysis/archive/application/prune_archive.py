"""Kullanım senaryosu: her gün yeniden indirilen büyük dosyaların eski kopyalarını silmek.

OSM Türkiye dosyası (~650 MB) her gün değişir; her kopya saklanırsa disk ayda ~20 GB büyür.
Her dosya adının en yeni ``keep`` kopyası kalır, öncekilerin dosyası silinir. Kayıtları
(özet, tarih, lisans) silinmez, "kaldırıldı" olarak işaretlenir: hangi sonucun hangi veriden
üretildiğinin izi kaybolmaz.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from tayers_analysis.shared.application.ports import Clock


@dataclass(frozen=True, slots=True)
class StoredCopy:
    source: str
    file_path: str  # Veri klasörüne göreli.
    checksum: str
    downloaded_at: datetime

    @property
    def file_name(self) -> str:
        return self.file_path.rsplit("/", 1)[-1]


class ArchiveCopies(Protocol):
    def copies(self, source: str) -> Sequence[StoredCopy]: ...

    def mark_removed(self, source: str, checksum: str, at: datetime) -> None: ...


class ArchiveFiles(Protocol):
    def remove(self, file_path: str) -> None: ...


class PruneArchive:
    def __init__(self, copies: ArchiveCopies, files: ArchiveFiles, clock: Clock) -> None:
        self._copies = copies
        self._files = files
        self._clock = clock

    def execute(self, source: str, keep: int) -> list[StoredCopy]:
        """Her dosya adının en yeni ``keep`` kopyası dışındakileri siler; silinenleri döndürür."""
        if keep < 1:
            raise ValueError("En az bir kopya saklanmalı.")
        by_name: dict[str, list[StoredCopy]] = defaultdict(list)
        for copy in self._copies.copies(source):
            by_name[copy.file_name].append(copy)
        removed = []
        for copies in by_name.values():
            ordered = sorted(copies, key=lambda c: c.downloaded_at, reverse=True)
            for old in ordered[keep:]:
                # Önce kayıt: dosya silinip kayıt kalırsa "diskte yok" hatası doğardı.
                self._copies.mark_removed(old.source, old.checksum, self._clock.now())
                self._files.remove(old.file_path)
                removed.append(old)
        return removed
