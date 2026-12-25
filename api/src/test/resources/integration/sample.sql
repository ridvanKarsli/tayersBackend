-- API testlerinin küçük ülkesi: sonuçları olan Muğla ile komşusu Aydın, uzakta yerleşimi yüklenmemiş Hakkari.
-- Muğla eski ayar sürümüyle (c1), Aydın sonradan yenisiyle (c2) hesaplanmıştır.
INSERT INTO admin_areas (level, name, parent_id, geom) VALUES
    ('province', 'Muğla',   NULL, ST_Multi(ST_MakeEnvelope(27.0, 36.5, 28.5, 37.5, 4326))),
    ('province', 'Aydın',   NULL, ST_Multi(ST_MakeEnvelope(27.0, 37.5, 28.5, 38.2, 4326))),
    ('province', 'Hakkari', NULL, ST_Multi(ST_MakeEnvelope(43.0, 37.0, 45.0, 38.0, 4326)));

INSERT INTO admin_areas (level, name, parent_id, geom)
SELECT 'district', d.name, p.id, ST_Multi(d.geom)
  FROM (VALUES ('Datça', 'Muğla', ST_MakeEnvelope(27.3, 36.6, 27.9, 36.9, 4326)),
               ('Çine',  'Aydın', ST_MakeEnvelope(27.5, 37.5, 28.2, 37.8, 4326))) AS d (name, province, geom)
  JOIN admin_areas p ON p.level = 'province' AND p.name = d.province;

-- İskele ve adı Latin harfi içermeyen yer mezradır: nüfus kaydı yoktur.
INSERT INTO settlements (name, province_id, district_id, osm_id, tuik_kind, tuik_code, match_status, is_rural,
                         point, footprint, pop_registered, households_est)
SELECT s.name, d.parent_id, d.id, s.osm_id, s.kind, s.code, s.match, TRUE,
       ST_SetSRID(ST_MakePoint(s.lon, s.lat), 4326),
       ST_Multi(ST_Buffer(ST_SetSRID(ST_MakePoint(s.lon, s.lat), 4326), 0.003)), s.population, s.households
  FROM (VALUES
        ('Mesudiye', 'Datça', 1001, 'mahalle', '176305', 'exact',     27.570, 36.700, 991, 367),
        ('Yaka',     'Datça', 1002, 'mahalle', '176307', 'fuzzy',     27.660, 36.720, 120, 45),
        ('Cumalı',   'Datça', 1003, 'mahalle', '176309', 'exact',     27.450, 36.680, 300, 110),
        ('İskele',   'Datça', 1004, NULL,      NULL,     'unmatched', 27.585, 36.702, NULL, NULL),
        ('شملوان',   'Datça', 1005, NULL,      NULL,     'unmatched', 27.600, 36.850, NULL, NULL),
        ('Kabalar',  'Çine',  1006, 'köy',     '675',    'exact',     27.900, 37.600, 210, 75))
       AS s (name, district, osm_id, kind, code, match, lon, lat, population, households)
  JOIN admin_areas d ON d.level = 'district' AND d.name = s.district;

INSERT INTO road_nodes (province_id, id, geom, is_safe_zone, safe_zone_tier)
SELECT p.id, n.id, ST_SetSRID(ST_MakePoint(n.lon, n.lat), 4326), n.tier IS NOT NULL, n.tier
  FROM (VALUES (11, 27.57, 36.70, NULL), (12, 27.60, 36.70, NULL), (13, 27.65, 36.71, 'strict'),
               (14, 27.57, 36.73, NULL), (16, 27.66, 36.73, NULL), (17, 27.68, 36.74, NULL),
               (18, 27.70, 36.75, 'relaxed')) AS n (id, lon, lat, tier)
  JOIN admin_areas p ON p.level = 'province' AND p.name = 'Muğla';

-- 2 numaralı kenarın kayıtlı yönü çıkışın yönüne terstir; 3 numaralı kenar köy içi sokaktır.
INSERT INTO road_edges (province_id, id, osm_id, from_node, to_node, road_class, length_m, lanes, lanes_assumed,
                        capacity_vph, is_track, geom)
SELECT p.id, e.id, 9000 + e.id, e.from_node, e.to_node, e.road_class, e.length_m, 1, TRUE, 900, e.id = 2,
       ST_MakeLine(a.geom, b.geom)
  FROM (VALUES (1, 11, 12, 'primary', 2700),  (2, 13, 12, 'secondary', 4500), (3, 12, 13, 'residential', 500),
               (4, 11, 14, 'tertiary', 3300), (5, 14, 12, 'unclassified', 4200),
               (6, 16, 17, 'tertiary', 2100), (7, 17, 18, 'tertiary', 2200))
       AS e (id, from_node, to_node, road_class, length_m)
  JOIN admin_areas p ON p.level = 'province' AND p.name = 'Muğla'
  JOIN road_nodes a ON a.province_id = p.id AND a.id = e.from_node
  JOIN road_nodes b ON b.province_id = p.id AND b.id = e.to_node;

INSERT INTO settlement_access (settlement_id, data_version, config_version, safe_zone_status, edge_disjoint_exits,
                               node_disjoint_exits, critical_edge_ids, critical_node_ids, cova_required_exits,
                               cova_deficit, location_doubt, roads_unmapped, computed_at)
SELECT s.id, 'erisim-1', 'c1', a.tier, a.edge_exits, a.node_exits, a.edges::bigint[], a.nodes::bigint[],
       a.required, a.deficit, a.doubt, a.unmapped, a.computed_at::timestamptz
  FROM (VALUES ('Mesudiye', 'strict',  3, 2, '{}',    '{}',   3,    TRUE,  FALSE, FALSE, '2026-10-31T03:00Z'),
               ('Yaka',     'relaxed', 1, 1, '{6,7}', '{17}', 1,    FALSE, FALSE, TRUE,  '2026-10-31T03:00Z'),
               ('İskele',   'none',    NULL, NULL, '{}', '{}', NULL, NULL, TRUE,  FALSE, '2026-10-31T03:00Z'),
               ('Kabalar',  'strict',  3, 3, '{}',    '{}',   2,    FALSE, FALSE, FALSE, '2026-11-05T03:00Z'))
       AS a (name, tier, edge_exits, node_exits, edges, nodes, required, deficit, doubt, unmapped, computed_at)
  JOIN settlements s ON s.name = a.name;

-- Mesudiye'nin iki çıkışı 2 numaralı kenarı ortak kullanır (yolların ayrı çizilmediği eski hesaplardaki gibi).
INSERT INTO settlement_exit_paths (settlement_id, data_version, config_version, exit_no, edge_ids, length_m,
                                   track_ratio)
SELECT s.id, 'erisim-1', 'c1', x.exit_no, x.edges::bigint[], x.length_m, x.track_ratio
  FROM (VALUES ('Mesudiye', 1, '{1,2}', 7200, 0.25), ('Mesudiye', 2, '{4,5,2}', 12000, NULL),
               ('Yaka', 1, '{6,7}', 4300, 0)) AS x (name, exit_no, edges, length_m, track_ratio)
  JOIN settlements s ON s.name = x.name;

INSERT INTO fire_exposure (settlement_id, data_version, config_version, scored_exits, forest_ratio_1km,
                           forest_contact, forest_near_edge, exit_forest_ratio, exit_forest_ratios,
                           fires_10y_count, history_cutoff, risk_score, risk_class, risk_components, computed_at)
SELECT s.id, 'yangin-1', f.config, f.exits, f.around, f.contact, f.contact, f.best, f.ratios::double precision[],
       2, '2026-10-31', f.score, f.class, f.parts::jsonb, f.computed_at::timestamptz
  FROM (VALUES
        ('Mesudiye', 'c1', 2, 0.89, TRUE,  0.4, '{0.9,0.4}', 52.53, 'Yüksek',
         '{"exits": 28, "exit_forest": 10, "capacity": 10, "surroundings": 4.45, "history": 0.08}',
         '2026-10-31T06:00Z'),
        ('Yaka',     'c1', 1, 0.50, TRUE,  0.9, '{0.9}',     70.08, 'Çok yüksek',
         '{"exits": 45, "exit_forest": 22.5, "capacity": 0, "surroundings": 2.5, "history": 0.08}',
         '2026-10-31T06:00Z'),
        ('Kabalar',  'c2', 3, 0.02, FALSE, 0.0, '{0,0,0}',   NULL, NULL, NULL, '2026-11-05T06:00Z'))
       AS f (name, config, exits, around, contact, best, ratios, score, class, parts, computed_at)
  JOIN settlements s ON s.name = f.name;

INSERT INTO risk_rules (config_version, rules) VALUES
    ('c1', '{"exitPoints": [50, 40], "historyMax": 10}'),
    ('c2', '{"exitPoints": [55, 45, 28, 15, 7], "historyMax": 5, "openArea": {"minDistanceM": 2000}}');

-- Seri S-NPP'den NOAA-20'ye 2018-04-01'de (NOAA-20'nin yüklenmiş ilk günü) geçer.
INSERT INTO historical_fires (source, product, date, geom)
SELECT 'firms', h.product, h.day::date, ST_SetSRID(ST_MakePoint(h.lon, h.lat), 4326)
  FROM (VALUES ('VIIRS_SNPP_SP',   '2017-07-01', 27.58, 36.70),
               ('VIIRS_NOAA20_SP', '2022-07-13', 27.58, 36.70),
               -- Gösterilmeyenler: devirden sonra eski uydu, serideki olmayan uydu, pencere dışı gün, uzak yer.
               ('VIIRS_SNPP_SP',   '2022-07-13', 27.58, 36.70),
               ('MODIS_SP',        '2022-07-13', 27.58, 36.70),
               ('VIIRS_SNPP_SP',   '2015-07-01', 27.58, 36.70),
               ('VIIRS_NOAA20_SP', '2018-04-01', 28.40, 37.30)) AS h (product, day, lon, lat);

INSERT INTO data_versions (source, file_path, downloaded_at, checksum, license) VALUES
    ('osm',  'raw/osm/2026-11-03/turkey.osm.pbf', '2026-11-03T02:00Z', 'a1', 'ODbL'),
    ('osm',  'raw/osm/2026-11-04/turkey.osm.pbf', '2026-11-04T02:00Z', 'a2', 'ODbL'),
    ('tuik', 'raw/tuik/2026-10-30/koy.xls',       '2026-10-30T09:00Z', 'b1', 'TÜİK kamu verisi');

INSERT INTO source_tuik_settlements (year, tuik_code, province, district, name, kind, population) VALUES
    (2024, '675', 'Aydın', 'Çine', 'Kabalar', 'köy', 215),
    (2025, '675', 'Aydın', 'Çine', 'Kabalar', 'köy', 210);
