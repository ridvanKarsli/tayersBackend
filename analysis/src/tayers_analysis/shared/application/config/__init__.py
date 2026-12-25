"""``config.yaml`` şeması.

Bilinmeyen alanlar reddedilir, modeller değişmezdir. Birden çok alanı ilgilendiren kurallar
model doğrulayıcılarında denetlenir; dosyayı okumak altyapı katmanının işidir.
"""

from tayers_analysis.shared.application.config.access import (
    CovaRule,
    RoadClassCapacity,
    RoadGraph,
    SafeZone,
    UcsbComparison,
)
from tayers_analysis.shared.application.config.analysis import AnalysisConfig
from tayers_analysis.shared.application.config.automation import (
    Automation,
    PublishGate,
    ScheduledJob,
)
from tayers_analysis.shared.application.config.base import BoundingBoxConfig
from tayers_analysis.shared.application.config.data_sources import (
    CopernicusDemConfig,
    CorineConfig,
    DataSourcesConfig,
    DistrictAlias,
    FirmsArea,
    FirmsConfig,
    FirmsProduct,
    GeoBoundariesConfig,
    OsmSourceConfig,
    WorldCoverConfig,
)
from tayers_analysis.shared.application.config.fire import (
    FireHistory,
    Forest,
    MapTiles,
    RiskClass,
    RiskPoints,
    RiskScore,
)
from tayers_analysis.shared.application.config.settlements import (
    ALL_PROVINCES,
    Households,
    LocationOverrideSetting,
    MatchingAcceptance,
    SettlementMatching,
    StudyArea,
)

__all__ = [
    "ALL_PROVINCES",
    "AnalysisConfig",
    "Automation",
    "BoundingBoxConfig",
    "CopernicusDemConfig",
    "CorineConfig",
    "CovaRule",
    "DataSourcesConfig",
    "DistrictAlias",
    "FireHistory",
    "FirmsArea",
    "FirmsConfig",
    "FirmsProduct",
    "Forest",
    "GeoBoundariesConfig",
    "Households",
    "LocationOverrideSetting",
    "MapTiles",
    "MatchingAcceptance",
    "OsmSourceConfig",
    "PublishGate",
    "RiskClass",
    "RiskPoints",
    "RiskScore",
    "RoadClassCapacity",
    "RoadGraph",
    "SafeZone",
    "ScheduledJob",
    "SettlementMatching",
    "StudyArea",
    "UcsbComparison",
    "WorldCoverConfig",
]
