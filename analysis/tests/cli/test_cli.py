"""Komut satırının ortak davranışı: ayar, şema denetimi, yazma kilidi ve çıkış kodları."""

from collections.abc import Callable
from pathlib import Path

import pytest

from tayers_analysis.cli.command import ExitCode
from tayers_analysis.cli.composition import Container
from tayers_analysis.cli.main import COMMANDS
from tayers_analysis.shared.application.errors import DataStoreUnavailableError
from tayers_analysis.shared.application.verify_schema import VerifySchemaCompatibility
from tayers_analysis.shared.domain.schema import SchemaVersion
from tayers_analysis.shared.infrastructure.config.runtime_settings import RuntimeSettings
from tayers_analysis.sources.application.load_sources import LoadSources
from tests.cli.offline import OfflineContainer, SchemaAt, run
from tests.conftest import EXPECTED_SCHEMA, NEWER_SCHEMA, REPO_CONFIG_PATH
from tests.fakes import FakeWriteLock

REPO_ENV = {"TAYERS_CONFIG_PATH": str(REPO_CONFIG_PATH)}


class _UnreachableReader:
    def read_current_version(self) -> SchemaVersion:
        raise DataStoreUnavailableError("bağlantı reddedildi")


def _container_with_reader(reader: object) -> type[Container]:
    """Gerçek veritabanı yerine verilen okuyucuyu kullanan bir Container türetir."""

    class _TestContainer(Container):
        def verify_schema(self) -> VerifySchemaCompatibility:
            return VerifySchemaCompatibility(
                reader=reader,  # type: ignore[arg-type]
                expected=self.config().expected_schema,
            )

    return _TestContainer


def _run(
    *argv: str,
    environ: dict[str, str] | None = None,
    container: type[Container] = Container,
) -> tuple[int, str, str]:
    return run(container, REPO_ENV if environ is None else environ, *argv)


def test_validate_config_succeeds_for_repository_config() -> None:
    code, out, _ = _run("validate-config")

    assert code == ExitCode.OK
    assert "Ayar dosyası geçerli" in out


def test_validate_config_reports_missing_file(tmp_path: Path) -> None:
    code, _, err = _run("validate-config", environ={"TAYERS_CONFIG_PATH": str(tmp_path / "x.yaml")})

    assert code == ExitCode.ERROR
    assert err.startswith("HATA: Ayar dosyası bulunamadı")


def test_check_schema_succeeds_when_versions_match() -> None:
    code, out, _ = _run("check-schema", container=_container_with_reader(SchemaAt(EXPECTED_SCHEMA)))

    assert code == ExitCode.OK
    assert "Şema uyumlu" in out


def test_check_schema_fails_and_advises_when_database_is_behind() -> None:
    code, out, _ = _run("check-schema", container=_container_with_reader(SchemaAt("0.9")))

    assert code == ExitCode.SCHEMA_INCOMPATIBLE
    assert "API'yi güncelleyip yeniden başlatın" in out


def test_check_schema_fails_and_advises_when_database_is_ahead() -> None:
    code, out, _ = _run("check-schema", container=_container_with_reader(SchemaAt(NEWER_SCHEMA)))

    assert code == ExitCode.SCHEMA_INCOMPATIBLE
    assert "Analiz motorunu" in out


def test_check_schema_reports_unreachable_database() -> None:
    code, _, err = _run("check-schema", container=_container_with_reader(_UnreachableReader()))

    assert code == ExitCode.ERROR
    assert "bağlantı reddedildi" in err


class _BuggyReader:
    def read_current_version(self) -> SchemaVersion:
        raise ZeroDivisionError("yazılım hatası")


def test_unexpected_error_has_its_own_exit_code_and_keeps_traceback() -> None:
    code, _, err = _run("check-schema", container=_container_with_reader(_BuggyReader()))

    assert code == ExitCode.UNEXPECTED_ERROR
    assert "BEKLENMEYEN HATA" in err
    assert "ZeroDivisionError" in err


def test_folder_without_permission_is_explained() -> None:
    class _ReadOnlyFolder(OfflineContainer):
        def load_sources(self, progress: Callable[[str], None]) -> LoadSources:
            raise PermissionError(13, "Permission denied", "/workspace/data/raw")

    code, _, err = run(_ReadOnlyFolder, REPO_ENV, "load-sources")

    assert code == ExitCode.ERROR
    assert "'/workspace/data/raw' için izin yok" in err
    assert "TAYERS_UID" in err


WRITING_COMMANDS = {
    "fetch": ("osm",),
    "import": ("tuik", "nufus.xls"),
    "load-sources": (),
    "match-settlements": (),
    "compute-access": (),
    "import-fires": (),
    "compute-fire": (),
    "render-tiles": (),
}


@pytest.mark.parametrize(("command", "arguments"), WRITING_COMMANDS.items())
def test_writing_commands_step_back_while_something_else_is_writing(
    command: str, arguments: tuple[str, ...]
) -> None:
    lock = FakeWriteLock(owner="osm-update")

    class _Busy(OfflineContainer):
        def write_lock(self) -> FakeWriteLock:
            return lock

    code, _, err = run(_Busy, REPO_ENV, command, *arguments)

    assert code == ExitCode.BUSY
    assert err == "Şu anda osm-update yazıyor\n"
    assert lock.asked == [command]


def test_every_command_is_known_to_write_or_not() -> None:
    # Yeni eklenen ve yazan bir komut yukarıdaki listeye girmeden bu test geçmez. ``run-job`` ve
    # ``scheduler`` kilidi her iş için zamanlayıcıda alır.
    reading = {"validate-config", "check-schema", "sources", "jobs", "run-job", "scheduler"}

    assert {command.name for command in COMMANDS} == reading | set(WRITING_COMMANDS)


def test_exit_codes_are_distinct_from_argparse_usage_error() -> None:
    assert len({int(code) for code in ExitCode} | {2}) == len(ExitCode) + 1


def test_unknown_command_exits_with_usage_error() -> None:
    with pytest.raises(SystemExit) as exit_info:
        _run("bilinmeyen")

    assert exit_info.value.code == 2


def test_container_reads_config_only_once() -> None:
    container = Container(RuntimeSettings.from_environment(REPO_ENV))

    assert container.config() is container.config()
