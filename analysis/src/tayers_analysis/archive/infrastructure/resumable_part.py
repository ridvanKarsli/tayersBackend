"""Kesilince kaldığı yerden süren yarım dosya (büyük indirmeler, FIRMS dönemleri).

Verinin yanındaki işaret neyin indirildiğini ya da nerede kalındığını söyler; işareti olmayan yarım
dosyaya güvenilmez. Önceki süreç yarıda kaldıysa dosyası kopyalanarak devralınır: taşınsaydı, hâlâ
çalışan bir süreç aynı dosyaya yazmayı sürdürürdü. Kopyası alınan yarım dosyayı arşiv ertesi gün
temizler (``LocalArchiveStorage.remove_stale_partials``).
"""

from __future__ import annotations

import shutil
from contextlib import suppress
from pathlib import Path

from tayers_analysis.shared.infrastructure.partial_file import partial_path, partials_of_others


class ResumablePart:
    def __init__(self, target: Path, marker_suffix: str) -> None:
        self._target = target
        self._marker_suffix = marker_suffix
        self.path = partial_path(target)
        if self.marker() is None:
            self._take_over()

    def marker(self) -> str | None:
        return _marker(self.path, self._marker_suffix)

    def mark(self, text: str) -> None:
        self._marker_path.write_text(text, encoding="utf-8")

    def unmark(self) -> None:
        self._marker_path.unlink(missing_ok=True)

    def size(self) -> int:
        return self.path.stat().st_size

    def complete(self) -> None:
        self.path.replace(self._target)
        self.unmark()

    def discard(self) -> None:
        self.path.unlink(missing_ok=True)
        self.unmark()

    @property
    def _marker_path(self) -> Path:
        return _beside(self.path, self._marker_suffix)

    def _take_over(self) -> None:
        """En çok ilerlemiş yarım dosyayı kopyalar.

        İşaret veriden önce okunur: dosya büyümeyi sürdürse de işaretin anlattığı kısım kopyada
        vardır. Sahibi o anda işini bitirip dosyayı taşırsa baştan başlanır.
        """
        with suppress(FileNotFoundError):
            marked = {
                path: marker
                for path in partials_of_others(self._target)
                if (marker := _marker(path, self._marker_suffix)) is not None
            }
            if marked:
                furthest = max(marked, key=lambda path: path.stat().st_size)
                shutil.copyfile(furthest, self.path)
                self.mark(marked[furthest])


def _marker(part: Path, suffix: str) -> str | None:
    marker = _beside(part, suffix)
    if not (part.exists() and marker.exists()):
        return None
    return marker.read_text(encoding="utf-8")


def _beside(part: Path, suffix: str) -> Path:
    return part.with_name(part.name + suffix)
