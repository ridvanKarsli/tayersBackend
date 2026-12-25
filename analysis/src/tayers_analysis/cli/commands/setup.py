"""Kurulum komutları: ayar dosyası ve veritabanı şeması kontrolleri."""

from collections.abc import Callable, Mapping
from functools import wraps

from tayers_analysis.cli.command import Command, CommandContext, ExitCode
from tayers_analysis.shared.domain.schema import SchemaCompatibility

_SCHEMA_ADVICE: Mapping[SchemaCompatibility, str] = {
    SchemaCompatibility.COMPATIBLE: "Şema uyumlu.",
    SchemaCompatibility.DATABASE_BEHIND: (
        "Veritabanı şeması geride. API'yi güncelleyip yeniden başlatın; eksik geçişleri o uygular."
    ),
    SchemaCompatibility.DATABASE_AHEAD: (
        "Veritabanı şeması analiz motorundan yeni. Analiz motorunu ve "
        "config.yaml içindeki expected_schema_version değerini güncelleyin."
    ),
}


def writes(run: Callable[[CommandContext], ExitCode]) -> Callable[[CommandContext], ExitCode]:
    """Arşive ya da tablolara yazan komut: şema uyumluysa ve başka yazan yoksa çalışır."""

    @wraps(run)
    def guarded(context: CommandContext) -> ExitCode:
        if (schema := report_schema(context)) is not ExitCode.OK:
            return schema
        with context.services.write_lock().hold(context.args.command):
            return run(context)

    return guarded


def report_schema(context: CommandContext) -> ExitCode:
    """Şema uyumunu yazdırır."""
    result = context.services.verify_schema().execute()
    context.out.write(
        f"Beklenen şema sürümü: {result.expected} | Veritabanı: {result.actual}\n"
        f"{_SCHEMA_ADVICE[result.compatibility]}\n"
    )
    return ExitCode.OK if result.is_compatible else ExitCode.SCHEMA_INCOMPATIBLE


def _validate_config(context: CommandContext) -> ExitCode:
    config = context.services.config()
    context.out.write(
        f"Ayar dosyası geçerli: {context.services.settings.config_path} "
        f"(config_version={config.config_version})\n"
    )
    return ExitCode.OK


SETUP_COMMANDS: tuple[Command, ...] = (
    Command("validate-config", "config.yaml dosyasını doğrular.", _validate_config),
    Command(
        "check-schema", "Veritabanı şemasının analiz motoruyla uyumunu doğrular.", report_schema
    ),
)
