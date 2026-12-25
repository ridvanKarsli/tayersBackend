"""Yarım dosyalar: yazma bitene kadar hedef adında görünmeyen geçici dosyalar.

Ad sürece özgüdür (``{ad}.{makine}-{süreç}.part``): aynı hedefi yazan iki süreç birbirinin
dosyasına yazmaz ve hedefin yerine her zaman tamamlanmış bir dosya geçer.
"""

from __future__ import annotations

import os
import socket
import time
from collections.abc import Iterator
from contextlib import contextmanager
from glob import escape
from pathlib import Path
from typing import Final

PARTIAL_SUFFIX: Final = ".part"
_ABANDONED_AFTER_S: Final = 24 * 3600


def partial_path(target: Path) -> Path:
    return target.with_name(f"{target.name}.{socket.gethostname()}-{os.getpid()}{PARTIAL_SUFFIX}")


def partials_of_others(target: Path) -> list[Path]:
    """Aynı hedef için başka süreçlerin (çoğunlukla yarıda kesilmiş) dosyaları."""
    found = target.parent.glob(f"{escape(target.name)}.*{PARTIAL_SUFFIX}")
    return sorted(path for path in found if path != partial_path(target))


@contextmanager
def replacing(target: Path) -> Iterator[Path]:
    """Yazılacak geçici yolu verir; blok hatasız biterse dosya hedefin yerine geçer, yoksa silinir.

    Öldürülen süreçlerden kalan, bir gündür dokunulmamış yarım dosyalar da silinir.
    """
    for leftover in partials_of_others(target):
        if time.time() - leftover.stat().st_mtime > _ABANDONED_AFTER_S:
            leftover.unlink(missing_ok=True)
    partial = partial_path(target)
    try:
        yield partial
        partial.replace(target)
    finally:
        partial.unlink(missing_ok=True)
