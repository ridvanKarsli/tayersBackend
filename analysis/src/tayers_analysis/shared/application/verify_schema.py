"""Veritabanı şeması beklenen sürümde değilse analiz motorunu durdurur."""

from dataclasses import dataclass

from tayers_analysis.shared.application.ports import SchemaVersionReader
from tayers_analysis.shared.domain.schema import SchemaCompatibility, SchemaVersion


@dataclass(frozen=True, slots=True)
class SchemaCheckResult:
    expected: SchemaVersion
    actual: SchemaVersion
    compatibility: SchemaCompatibility

    @property
    def is_compatible(self) -> bool:
        return self.compatibility is SchemaCompatibility.COMPATIBLE


class VerifySchemaCompatibility:
    def __init__(self, reader: SchemaVersionReader, expected: SchemaVersion) -> None:
        self._reader = reader
        self._expected = expected

    def execute(self) -> SchemaCheckResult:
        actual = self._reader.read_current_version()
        return SchemaCheckResult(
            expected=self._expected,
            actual=actual,
            compatibility=SchemaCompatibility.evaluate(self._expected, actual),
        )
