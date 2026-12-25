"""``compute-access`` komutu; kullanım senaryosu sahte, gerçek Container kurulumu da sınanır."""

from collections.abc import Callable
from pathlib import Path

from tayers_analysis.access.application.compute_access import ComputeAccess
from tayers_analysis.access.application.ports import AccessReport, AccessSummary
from tayers_analysis.cli.command import ExitCode
from tayers_analysis.cli.composition import Container
from tayers_analysis.shared.infrastructure.config.runtime_settings import RuntimeSettings
from tests.cli.offline import OfflineContainer, run
from tests.conftest import EXPECTED_SCHEMA, NEWER_SCHEMA, REPO_CONFIG_PATH, scoped_config


def _run(tmp_path: Path, *argv: str, schema: str = EXPECTED_SCHEMA) -> tuple[int, str, list[str]]:
    calls: list[str] = []

    class _UseCase:
        def __init__(self, progress: Callable[[str], None]) -> None:
            self._progress = progress

        def execute(self, province: str) -> AccessReport:
            calls.append(province)
            self._progress("hesaplanıyor")
            summary = AccessSummary(province, 5, 4, {"strict": 4, "none": 1}, 2, 0, 1, "v1", 0, 1)
            return AccessReport(summary, [], [])

    class _TestContainer(OfflineContainer):
        schema_version = schema

        def compute_access(self, progress: Callable[[str], None]) -> ComputeAccess:
            return _UseCase(progress)  # type: ignore[return-value]

    environ = {"TAYERS_CONFIG_PATH": scoped_config(tmp_path), "TAYERS_DATA_DIR": str(tmp_path)}
    code, out, _ = run(_TestContainer, environ, *argv)
    return code, out, calls


def test_computes_configured_provinces_and_prints_summary(tmp_path: Path) -> None:
    code, out, calls = _run(tmp_path, "compute-access")

    assert code == ExitCode.OK
    assert calls == ["Muğla"]
    assert "Yerleşim: 5 | değerlendirilen: 4" in out
    assert "değerlendirilemedi: 1, sıkı: 4" in out
    assert "Tek çıkışlı (düğüm-ayrık 1): 2" in out
    assert "… hesaplanıyor" in out


def test_refuses_on_incompatible_schema(tmp_path: Path) -> None:
    code, _, calls = _run(tmp_path, "compute-access", "Aydın", schema=NEWER_SCHEMA)

    assert code == ExitCode.SCHEMA_INCOMPATIBLE
    assert calls == []


def test_real_container_wires_the_use_case(tmp_path: Path) -> None:
    settings = RuntimeSettings.from_environment(
        {"TAYERS_CONFIG_PATH": str(REPO_CONFIG_PATH), "TAYERS_DATA_DIR": str(tmp_path)}
    )

    with Container(settings) as container:
        assert isinstance(container.compute_access(progress=print), ComputeAccess)
