"""Komut testlerinin ortak ``Container``'ı: ayar gerçek; ağ, şema sürümü ve yazma kilidi sahte."""

import io
from collections.abc import Callable, Mapping
from dataclasses import dataclass

import httpx

from tayers_analysis.archive.infrastructure.httpx_gateway import HttpxGateway
from tayers_analysis.automation.application.ports import WriteLock
from tayers_analysis.cli.composition import Container
from tayers_analysis.cli.main import main
from tayers_analysis.shared.application.verify_schema import VerifySchemaCompatibility
from tayers_analysis.shared.domain.schema import SchemaVersion
from tayers_analysis.shared.infrastructure.config.runtime_settings import RuntimeSettings
from tests.conftest import EXPECTED_SCHEMA
from tests.fakes import FakeWriteLock


@dataclass(frozen=True)
class SchemaAt:
    version: str

    def read_current_version(self) -> SchemaVersion:
        return SchemaVersion.parse(self.version)


class OfflineContainer(Container):
    schema_version = EXPECTED_SCHEMA

    def __init__(self, settings: RuntimeSettings) -> None:
        super().__init__(settings)
        self.lock = FakeWriteLock()

    def verify_schema(self) -> VerifySchemaCompatibility:
        return VerifySchemaCompatibility(
            SchemaAt(self.schema_version), self.config().expected_schema
        )

    def write_lock(self) -> WriteLock:
        return self.lock

    def _gateway(self, progress: Callable[[str], None] | None = None) -> HttpxGateway:
        def refuse(request: httpx.Request) -> httpx.Response:
            raise AssertionError(f"Testte ağa çıkılmaz: {request.url}")

        return HttpxGateway(httpx.Client(transport=httpx.MockTransport(refuse)))


def run(container: type[Container], environ: Mapping[str, str], *argv: str) -> tuple[int, str, str]:
    """Komutu çalıştırır; (çıkış kodu, çıktı, hata çıktısı)."""
    out, err = io.StringIO(), io.StringIO()
    code = main(list(argv), environ=environ, out=out, err=err, container_factory=container)
    return code, out.getvalue(), err.getvalue()
