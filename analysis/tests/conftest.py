"""Testler arasında paylaşılan sabitler ve fixture'lar."""

from collections.abc import Callable
from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
REPO_CONFIG_PATH = REPO_ROOT / "analysis" / "config" / "config.yaml"

EXPECTED_SCHEMA = str(
    yaml.safe_load(REPO_CONFIG_PATH.read_text(encoding="utf-8"))["expected_schema_version"]
)
NEWER_SCHEMA = str(int(EXPECTED_SCHEMA) + 1)


def scoped_config(directory: Path, provinces: list[str] | None = None) -> str:
    """Depodaki ayarın, çalışma alanı sabitlenmiş kopyası (varsayılan: Muğla).

    Depodaki çalışma alanı kademeli açılışta değişir; il listesine bakan testler ona
    bağlı kalmaz.
    """
    content = yaml.safe_load(REPO_CONFIG_PATH.read_text(encoding="utf-8"))
    content["study_area"]["provinces"] = provinces or ["Muğla"]
    path = directory / "config.yaml"
    path.write_text(yaml.safe_dump(content, allow_unicode=True), encoding="utf-8")
    return str(path)


@pytest.fixture
def repo_config_dict() -> dict[str, Any]:
    return deepcopy(yaml.safe_load(REPO_CONFIG_PATH.read_text(encoding="utf-8")))


@pytest.fixture
def write_config(tmp_path: Path) -> Callable[[dict[str, Any]], Path]:
    """Bir sözlüğü geçici bir YAML dosyasına yazar ve yolunu döndürür."""

    def _write(content: dict[str, Any]) -> Path:
        path = tmp_path / "config.yaml"
        path.write_text(yaml.safe_dump(content, allow_unicode=True), encoding="utf-8")
        return path

    return _write
