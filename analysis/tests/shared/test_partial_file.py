"""Yarım dosyalar: hedef adı yalnızca tamamlanmış dosyaya verilir, süreçler çakışmaz."""

import os
import time
from pathlib import Path

import pytest

from tayers_analysis.shared.infrastructure.partial_file import partial_path, replacing


def test_two_processes_never_share_a_partial_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "orman.pmtiles"
    ours = partial_path(target)
    monkeypatch.setattr(os, "getpid", lambda: 4242)

    assert partial_path(target) != ours
    assert partial_path(target).name.endswith("-4242.part")


def test_other_process_finishing_meanwhile_does_not_disturb_ours(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "izgara.npz"

    with replacing(target) as ours:
        ours.write_bytes(b"bizim ilk yarim")
        with monkeypatch.context() as other_process:
            other_process.setattr(os, "getpid", lambda: 4242)
            with replacing(target) as theirs:
                theirs.write_bytes(b"onlarin tamami")
        assert target.read_bytes() == b"onlarin tamami"
        ours.write_bytes(b"bizim tamami")

    assert target.read_bytes() == b"bizim tamami"
    assert list(tmp_path.iterdir()) == [target]


def test_failed_write_keeps_the_previous_file(tmp_path: Path) -> None:
    target = tmp_path / "izgara.npz"
    target.write_bytes(b"eski")

    def interrupted_write() -> None:
        with replacing(target) as partial:
            partial.write_bytes(b"yar")
            raise ZeroDivisionError

    with pytest.raises(ZeroDivisionError):
        interrupted_write()

    assert target.read_bytes() == b"eski"
    assert list(tmp_path.iterdir()) == [target]


def test_only_long_abandoned_partials_are_swept(tmp_path: Path) -> None:
    target = tmp_path / "orman.pmtiles"
    abandoned, active = (tmp_path / f"orman.pmtiles.{owner}.part" for owner in ("eski-1", "is-7"))
    for path in (abandoned, active):
        path.write_bytes(b"yarim")
    two_days_ago = time.time() - 2 * 24 * 3600
    os.utime(abandoned, (two_days_ago, two_days_ago))

    with replacing(target) as partial:
        partial.write_bytes(b"yeni")

    assert sorted(tmp_path.iterdir()) == [target, active]
