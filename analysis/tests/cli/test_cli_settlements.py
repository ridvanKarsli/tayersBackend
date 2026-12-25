"""``match-settlements`` komutu; kullanım senaryosu sahte, gerçek Container kurulumu da sınanır."""

from collections.abc import Callable
from pathlib import Path

from tayers_analysis.cli.command import ExitCode
from tayers_analysis.cli.composition import Container
from tayers_analysis.settlements.application.match_settlements import MatchSettlements
from tayers_analysis.settlements.application.ports import MatchingReport
from tayers_analysis.settlements.domain.matching import MatchingSummary
from tayers_analysis.shared.infrastructure.config.runtime_settings import RuntimeSettings
from tests.cli.offline import OfflineContainer, run
from tests.conftest import EXPECTED_SCHEMA, NEWER_SCHEMA, REPO_CONFIG_PATH, scoped_config


def _report(province: str, matched: int, total: int) -> MatchingReport:
    return MatchingReport(
        province=province,
        summary=MatchingSummary(total, matched, 0, total - matched, total, matched),
        min_match_rate=0.9,
        matches=[],
        hamlets=[],
        unused_places=[],
        review_sample=[],
        urban=[],
        max_fuzzy_error_rate=0.05,
        inputs=[],
        settlements_written=matched,
    )


class _UseCase:
    def __init__(self, reports: dict[str, MatchingReport], progress: Callable[[str], None]) -> None:
        self.provinces: list[str] = []
        self._reports = reports
        self._progress = progress

    def execute(self, province: str) -> MatchingReport:
        self._progress("çalışıyor")
        self.provinces.append(province)
        return self._reports[province]


def _run(
    tmp_path: Path, reports: dict[str, MatchingReport], *argv: str, schema: str = EXPECTED_SCHEMA
) -> tuple[int, str, list[str]]:
    calls: list[str] = []

    class _TestContainer(OfflineContainer):
        schema_version = schema

        def match_settlements(self, progress: Callable[[str], None]) -> MatchSettlements:
            use_case = _UseCase(reports, progress)
            original = use_case.execute

            def execute(province: str) -> MatchingReport:
                calls.append(province)
                return original(province)

            use_case.execute = execute  # type: ignore[method-assign]
            return use_case  # type: ignore[return-value]

    environ = {
        "TAYERS_CONFIG_PATH": scoped_config(tmp_path),
        "TAYERS_DATA_DIR": str(tmp_path),
        "TAYERS_REPORTS_DIR": str(tmp_path / "raporlar"),
    }
    code, out, _ = run(_TestContainer, environ, *argv)
    return code, out, calls


def test_matches_provinces_from_config_by_default(tmp_path: Path) -> None:
    code, out, calls = _run(tmp_path, {"Muğla": _report("Muğla", 95, 100)}, "match-settlements")

    assert code == ExitCode.OK
    assert calls == ["Muğla"]
    assert "Kırsal birimlerde eşleşme: 95/100 (%95.0; eşik %90)" in out
    assert "✓" in out
    assert "… çalışıyor" in out
    assert "raporlar" in out


def test_below_threshold_returns_error_code(tmp_path: Path) -> None:
    reports = {"Muğla": _report("Muğla", 99, 100), "Aydın": _report("Aydın", 50, 100)}

    code, out, calls = _run(tmp_path, reports, "match-settlements", "Muğla", "Aydın")

    assert code == ExitCode.ERROR
    assert calls == ["Muğla", "Aydın"]
    assert "✗" in out


def test_refuses_to_run_on_incompatible_schema(tmp_path: Path) -> None:
    code, _, calls = _run(tmp_path, {}, "match-settlements", schema=NEWER_SCHEMA)

    assert code == ExitCode.SCHEMA_INCOMPATIBLE
    assert calls == []


def test_real_container_wires_the_use_case(tmp_path: Path) -> None:
    settings = RuntimeSettings.from_environment(
        {"TAYERS_CONFIG_PATH": str(REPO_CONFIG_PATH), "TAYERS_DATA_DIR": str(tmp_path)}
    )

    with Container(settings) as container:
        assert isinstance(container.match_settlements(progress=print), MatchSettlements)
