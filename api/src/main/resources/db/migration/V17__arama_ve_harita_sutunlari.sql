-- Yer araması ve haritaların hızlı açılması.
--
-- Yeni sütunlar satır yazılırken hesaplanır (GENERATED): analiz motoru onları bilmez, sınır ya da
-- ad değişince kendiliğinden tazelenirler.

CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- Aramada karşılaştırılan ad: aksansız, küçük harfli, sözcük arası tek boşluklu
-- ("Çamlı (Ula)" → "camli ula"). Kural, adres adı üreten Slug.of ile aynıdır.
CREATE FUNCTION search_key(name TEXT) RETURNS TEXT
    LANGUAGE sql IMMUTABLE STRICT PARALLEL SAFE
    RETURN btrim(regexp_replace(
        lower(translate(regexp_replace(normalize(name, NFD), '[\u0300-\u036f]', '', 'g'), 'Iı', 'ii')),
        '[^a-z0-9]+', ' ', 'g'));

ALTER TABLE settlements
    ADD COLUMN search_name TEXT GENERATED ALWAYS AS (search_key(name)) STORED;

ALTER TABLE admin_areas
    ADD COLUMN search_name TEXT GENERATED ALWAYS AS (search_key(name)) STORED,
    ADD COLUMN outline geometry(Geometry, 4326)
        GENERATED ALWAYS AS (ST_SimplifyPreserveTopology(geom, 0.01)) STORED,
    ADD COLUMN label_point geometry(Point, 4326)
        GENERATED ALWAYS AS (
            (ST_MaximumInscribedCircle(ST_SimplifyPreserveTopology(geom, 0.005))).center) STORED;

-- Yol haritasında adı bilinmeyen yerlere ad yerine türü yazılmış ("mezra", "mezra ?", "yayla").
-- Bundan sonra eşleştirme bu adı kendisi verir; var olan kayıtlar burada düzeltilir.
UPDATE settlements
   SET name = 'Adsız ' || split_part(search_key(name), ' ', 1)
 WHERE tuik_code IS NULL AND search_key(name) ~ '^(mezra|yayla|mahalle)( (mezra|yayla|mahalle))*$';

CREATE INDEX ix_settlements_search ON settlements USING gin (search_name gin_trgm_ops);
CREATE INDEX ix_settlements_province ON settlements (province_id);

-- Son ayar sürümü her sonuç sorgusunda okunur.
CREATE INDEX ix_fire_exposure_computed ON fire_exposure (computed_at DESC);

COMMENT ON COLUMN settlements.search_name IS 'Aramada karşılaştırılan ad (search_key)';
COMMENT ON COLUMN admin_areas.search_name IS 'Aramada karşılaştırılan ad (search_key)';
COMMENT ON COLUMN admin_areas.outline IS 'Türkiye haritası için ~1 km''de sadeleştirilmiş sınır';
COMMENT ON COLUMN admin_areas.label_point IS 'Adın haritada yazılacağı yer: sınırın en geniş yerinin ortası';
