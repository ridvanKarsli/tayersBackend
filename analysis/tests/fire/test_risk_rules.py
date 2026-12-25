"""Yayımlanan hesap kuralları: ``config.yaml`` ile geçiş dosyasındaki örnek ayrışmamalı."""

import json
import re
from typing import Any

from tayers_analysis.fire.application.risk_rules import published_rules
from tayers_analysis.shared.application.config import AnalysisConfig
from tayers_analysis.shared.infrastructure.config.yaml_config_loader import load_analysis_config
from tests.conftest import REPO_CONFIG_PATH, REPO_ROOT

MIGRATION = REPO_ROOT / "api/src/main/resources/db/migration/V18__sonuc_tutarliligi.sql"


def migration_example() -> dict[str, Any]:
    found = re.search(r"'(\{.*?\})'::jsonb", MIGRATION.read_text(encoding="utf-8"), re.DOTALL)
    assert found is not None
    return dict(json.loads(found.group(1)))


def test_rules_from_the_config_equal_the_example_in_the_migration() -> None:
    rules = published_rules(load_analysis_config(REPO_CONFIG_PATH))

    assert rules == migration_example()
    # Sayılar da aynı yazılır (20, 20.0 değil): API belgeyi olduğu gibi döndürür.
    assert json.dumps(rules, sort_keys=True) == json.dumps(migration_example(), sort_keys=True)


def test_rules_follow_a_changed_threshold(repo_config_dict: dict[str, Any]) -> None:
    repo_config_dict["safe_zone"]["min_distance_km"] = 2.5
    repo_config_dict["fire_history"]["lookback_years"] = 12
    repo_config_dict["risk_score"]["points"]["exit_count"] = {0: 55, 2: 28.5}

    rules = published_rules(AnalysisConfig.model_validate(repo_config_dict))

    assert rules["openArea"]["minDistanceM"] == 2500  # type: ignore[index]
    assert rules["historyYears"] == 12
    assert rules["exitPoints"] == [55, 0, 28.5]  # listede olmayan çıkış sayısı puan almaz
