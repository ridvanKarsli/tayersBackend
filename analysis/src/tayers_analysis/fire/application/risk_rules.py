"""Hesapta kullanılan kuralların API'ye verilen belgesi (``risk_rules.rules``).

API ve arayüz sınıf aralıklarının, puanların ve eşiklerin kendi kopyasını tutmaz; buradan okur.
"""

from __future__ import annotations

from tayers_analysis.shared.application.config import AnalysisConfig


def published_rules(config: AnalysisConfig) -> dict[str, object]:
    points = config.risk_score.points
    zone, forest, history = config.safe_zone, config.forest, config.fire_history
    return {
        "classes": [
            {"name": c.name, "min": _plain(c.min), "max": _plain(c.max)}
            for c in config.risk_score.classes
        ],
        # Dizin çıkış sayısıdır; listeden fazla çıkışı olan yerleşim puan almaz.
        "exitPoints": [
            _plain(points.exit_count.get(exits, 0)) for exits in range(max(points.exit_count) + 1)
        ],
        "exitForestMax": _plain(points.exit_forest_max),
        "capacityMax": _plain(points.capacity_deficit),
        "surroundingsMax": _plain(points.surroundings_max),
        "historyMax": _plain(points.history_max),
        "historySaturation": points.history_saturation_count,
        "historyYears": history.lookback_years,
        "historyRadiusM": _meters(history.radius_km),
        "exitCorridorM": _meters(forest.exit_corridor_length_km),
        "maxCountedExits": config.road_graph.max_counted_exits,
        "openArea": {
            "minDistanceM": _meters(zone.min_distance_km),
            "forestRadiusM": _plain(zone.forest_check_radius_m),
            "maxForestRatio": zone.max_forest_ratio,
            "relaxedMaxForestRatio": zone.relaxed_max_forest_ratio,
        },
        "forestContact": {
            "edgeDistanceM": _plain(forest.contact_edge_distance_m),
            "radiusM": _meters(forest.contact_radius_km),
            "minRatio": forest.contact_min_ratio,
        },
        "requiredExits": [
            {"maxHouseholds": rule.max_households, "exits": rule.min_exits}
            for rule in config.cova_min_exits
        ],
    }


def _meters(kilometers: float) -> int | float:
    return _plain(kilometers * 1000)


def _plain(value: float) -> int | float:
    """Tam sayı değer ondalıksız yazılır (``20.0`` → ``20``)."""
    return int(value) if value == int(value) else value
