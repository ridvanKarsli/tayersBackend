from __future__ import annotations

from typing import Annotated, Self

from pydantic import Field, field_validator, model_validator

from tayers_analysis.shared.application.config.access import (
    CovaRule,
    RoadGraph,
    SafeZone,
    UcsbComparison,
    require_contiguous_cova,
)
from tayers_analysis.shared.application.config.automation import Automation
from tayers_analysis.shared.application.config.base import FrozenModel
from tayers_analysis.shared.application.config.data_sources import DataSourcesConfig
from tayers_analysis.shared.application.config.fire import (
    FireHistory,
    Forest,
    MapTiles,
    RiskScore,
)
from tayers_analysis.shared.application.config.settlements import (
    Households,
    SettlementMatching,
    StudyArea,
)
from tayers_analysis.shared.domain.errors import InvalidSchemaVersionError
from tayers_analysis.shared.domain.schema import SchemaVersion


class AnalysisConfig(FrozenModel):
    config_version: Annotated[str, Field(min_length=1)]
    expected_schema_version: str
    study_area: StudyArea
    settlement_matching: SettlementMatching
    households: Households
    road_graph: RoadGraph
    safe_zone: SafeZone
    forest: Forest
    fire_history: FireHistory
    cova_min_exits: list[CovaRule] = Field(min_length=1)
    ucsb_comparison: UcsbComparison
    risk_score: RiskScore
    automation: Automation
    data_sources: DataSourcesConfig
    map_tiles: MapTiles = MapTiles()

    @field_validator("expected_schema_version")
    @classmethod
    def _schema_version_is_valid(cls, value: str) -> str:
        # Pydantic yalnızca ValueError'ı alan adıyla raporlar; domain hatası çevrilir.
        try:
            SchemaVersion.parse(value)
        except InvalidSchemaVersionError as error:
            raise ValueError(str(error)) from error
        return value

    @field_validator("cova_min_exits")
    @classmethod
    def _cova_table_is_contiguous(cls, rules: list[CovaRule]) -> list[CovaRule]:
        require_contiguous_cova(rules)
        return rules

    @model_validator(mode="after")
    def _fire_products_are_downloaded(self) -> Self:
        known = {product.id for product in self.data_sources.firms.products}
        unknown = sorted(set(self.fire_history.firms_products) - known)
        if unknown:
            raise ValueError(
                f"fire_history.firms_products indirilmeyen ürün içeriyor: {', '.join(unknown)} "
                f"(data_sources.firms.products: {', '.join(sorted(known))})"
            )
        return self

    @property
    def expected_schema(self) -> SchemaVersion:
        return SchemaVersion.parse(self.expected_schema_version)
