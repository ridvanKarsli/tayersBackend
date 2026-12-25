-- Puanın hangi çıkış sayısıyla hesaplandığı. Yol ağı yenilenince çıkış sayısı hemen, puan yangın
-- modülü çalışınca değişir; ikisi uyuşmuyorsa eski puan yeni çıkış sayısının yanında gösterilmez.
ALTER TABLE fire_exposure ADD COLUMN scored_exits SMALLINT;

UPDATE fire_exposure f
   SET scored_exits = coalesce(
           f.forest_exits + f.non_forest_exits,
           (SELECT a.node_disjoint_exits
              FROM settlement_access a
             WHERE a.settlement_id = f.settlement_id
             ORDER BY a.computed_at DESC
             LIMIT 1));

-- Hesabın kuralları: sınıf aralıkları, bileşenlerin puanları ve tanımların eşikleri. Analiz motoru
-- kullandığı kuralları her hesapta yazar; API ve arayüz kendi kopyalarını tutmaz.
CREATE TABLE risk_rules (
    config_version TEXT PRIMARY KEY,
    rules          JSONB NOT NULL,
    saved_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

INSERT INTO risk_rules (config_version, rules)
SELECT DISTINCT config_version, '{
    "classes": [
        {"name": "Düşük", "min": 0, "max": 20},
        {"name": "Orta", "min": 20, "max": 40},
        {"name": "Yüksek", "min": 40, "max": 65},
        {"name": "Çok yüksek", "min": 65, "max": 100}
    ],
    "exitPoints": [55, 45, 28, 15, 7],
    "exitForestMax": 25,
    "capacityMax": 10,
    "surroundingsMax": 5,
    "historyMax": 5,
    "historySaturation": 100,
    "historyYears": 10,
    "historyRadiusM": 5000,
    "exitCorridorM": 5000,
    "maxCountedExits": 10,
    "openArea": {
        "minDistanceM": 2000,
        "forestRadiusM": 500,
        "maxForestRatio": 0.1,
        "relaxedMaxForestRatio": 0.2
    },
    "forestContact": {"edgeDistanceM": 200, "radiusM": 1000, "minRatio": 0.3},
    "requiredExits": [
        {"maxHouseholds": 50, "exits": 1},
        {"maxHouseholds": 300, "exits": 2},
        {"maxHouseholds": 600, "exits": 3},
        {"maxHouseholds": null, "exits": 4}
    ]
}'::jsonb
  FROM fire_exposure;

-- Hiç doldurulmayan ya da okunmayan sütunlar.
ALTER TABLE settlements
    DROP COLUMN pop_summer_est,
    DROP COLUMN missing_road_warning;
ALTER TABLE settlement_access
    DROP COLUMN best_path_ids,
    DROP COLUMN worst_single_closure_exits,
    DROP COLUMN evac_time_min_low,
    DROP COLUMN evac_time_min_likely,
    DROP COLUMN evac_time_min_high;
ALTER TABLE fire_exposure
    DROP COLUMN burned_ha_10y,
    DROP COLUMN uncertain,
    DROP COLUMN class_change_rate;
ALTER TABLE historical_fires DROP COLUMN area_ha;
ALTER TABLE road_edges DROP COLUMN forest_ratio;

COMMENT ON COLUMN fire_exposure.scored_exits IS 'Puanın hesaplandığı düğüm-ayrık çıkış sayısı';
COMMENT ON TABLE risk_rules IS 'Ayar sürümüne göre hesap kuralları (sınıf aralıkları, bileşen puanları, tanım eşikleri)';
