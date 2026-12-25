"""``load-sources`` komutu; kullanım senaryosu sahte, gerçek Container da sınanır."""

from collections.abc import Callable
from pathlib import Path

from tayers_analysis.cli.command import ExitCode
from tayers_analysis.cli.composition import Container
from tayers_analysis.shared.infrastructure.config.runtime_settings import RuntimeSettings
from tayers_analysis.sources.application.load_sources import LoadSources
from tayers_analysis.sources.application.ports import (
    LoadOutcome,
    LoadReport,
    SourceLoad,
    SourceTable,
)
from tests.cli.offline import OfflineContainer, run
from tests.conftest import EXPECTED_SCHEMA, NEWER_SCHEMA, REPO_CONFIG_PATH


def _run(
    tmp_path: Path,
    *argv: str,
    schema: str = EXPECTED_SCHEMA,
    unmatched: tuple[tuple[str, str], ...] = (),
) -> tuple[int, str, list[bool]]:
    forced: list[bool] = []

    class _UseCase:
        def __init__(self, progress: Callable[[str], None]) -> None:
            self._progress = progress

        def execute(self, *, force: bool = False) -> LoadReport:
            forced.append(force)
            self._progress("TÜİK kayıtları veritabanına yükleniyor (2 dosya)")
            loads = (
                SourceLoad(SourceTable.BOUNDARIES, LoadOutcome.CURRENT, None, 2),
                SourceLoad(SourceTable.TUIK, LoadOutcome.LOADED, 50_123, 2),
            )
            return LoadReport(loads, unmatched)

    class _TestContainer(OfflineContainer):
        schema_version = schema

        def load_sources(self, progress: Callable[[str], None]) -> LoadSources:
            return _UseCase(progress)  # type: ignore[return-value]

    environ = {"TAYERS_CONFIG_PATH": str(REPO_CONFIG_PATH), "TAYERS_DATA_DIR": str(tmp_path)}
    code, out, _ = run(_TestContainer, environ, *argv)
    return code, out, forced


def test_loads_and_reports_each_source(tmp_path: Path) -> None:
    code, out, forced = _run(tmp_path, "load-sources")

    assert code == ExitCode.OK
    assert forced == [False]
    assert "İl ve ilçe sınırları: güncel (2 dosya)" in out
    assert "TÜİK kayıtları: 50123 satır yüklendi (2 dosya)" in out
    assert "… TÜİK kayıtları veritabanına yükleniyor" in out
    assert "TÜİK ilçelerinin hepsi sınır tablosunda var." in out


def test_name_mismatches_fail_the_command(tmp_path: Path) -> None:
    code, out, _ = _run(tmp_path, "load-sources", unmatched=(("Antalya", "İbradı"),))

    assert code == ExitCode.ERROR
    assert "1 TÜİK ilçesi sınır tablosunda yok: Antalya/İbradı" in out


def test_force_is_passed_through(tmp_path: Path) -> None:
    _, _, forced = _run(tmp_path, "load-sources", "--force")

    assert forced == [True]


def test_refuses_on_incompatible_schema(tmp_path: Path) -> None:
    code, _, forced = _run(tmp_path, "load-sources", schema=NEWER_SCHEMA)

    assert code == ExitCode.SCHEMA_INCOMPATIBLE
    assert forced == []


def test_real_container_wires_the_use_case(tmp_path: Path) -> None:
    settings = RuntimeSettings.from_environment(
        {"TAYERS_CONFIG_PATH": str(REPO_CONFIG_PATH), "TAYERS_DATA_DIR": str(tmp_path)}
    )

    with Container(settings) as container:
        assert isinstance(container.load_sources(progress=print), LoadSources)
