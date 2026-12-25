package tr.tayers.infrastructure.persistence;

import static tr.tayers.infrastructure.persistence.SqlRows.instant;

import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Types;
import java.time.Instant;
import java.util.List;
import java.util.Optional;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Repository;
import tr.tayers.domain.model.Bounds;
import tr.tayers.domain.model.Coordinate;
import tr.tayers.domain.model.District;
import tr.tayers.domain.model.GeoJson;
import tr.tayers.domain.model.NeighborProvince;
import tr.tayers.domain.model.Province;
import tr.tayers.domain.model.ProvinceOverview;
import tr.tayers.domain.model.ProvinceOverview.RiskCounts;
import tr.tayers.domain.repository.ProvinceRepository;

@Repository
public class JdbcProvinceRepository implements ProvinceRepository {

    // Sayı kayıtlı köy ve mahalleleri kapsar; mezra ve yaylalar yerleşim listesinde ayrıca gelir.
    private static final String PROVINCES_SQL = """
            SELECT p.name, count(s.tuik_code) AS settlements,
                   ST_XMin(p.geom) AS west, ST_YMin(p.geom) AS south,
                   ST_XMax(p.geom) AS east, ST_YMax(p.geom) AS north
              FROM admin_areas p
              JOIN settlements s ON s.province_id = p.id
             WHERE p.level = 'province' AND (:name::text IS NULL OR p.name = :name)
             GROUP BY p.id, p.name
             ORDER BY p.name
            """;

    private static final String NAMES_SQL = """
            SELECT p.name
              FROM admin_areas p
             WHERE p.level = 'province' AND EXISTS (SELECT 1 FROM settlements s WHERE s.province_id = p.id)
             ORDER BY p.name
            """;

    // İlin dış çizgisi ~100 m'de sadeleştirilir.
    private static final String BOUNDARY_SQL = """
            SELECT ST_AsGeoJSON(ST_Multi(ST_SimplifyPreserveTopology(geom, 0.001)), 4)
              FROM admin_areas
             WHERE level = 'province' AND name = :province
            """;

    private static final String LAST_UPDATE_SQL = """
            SELECT max(f.computed_at) AS updated_at
              FROM fire_exposure f
              JOIN settlements s ON s.id = f.settlement_id
              JOIN admin_areas p ON p.id = s.province_id AND p.level = 'province'
             WHERE p.name = :province
            """;

    private static final String OVERVIEW_SQL = """
            WITH counts AS (
                SELECT s.province_id,
                       count(s.tuik_code) AS settlements,
                       count(*) FILTER (WHERE s.tuik_code IS NULL) AS hamlets,
                       count(s.tuik_code) FILTER (WHERE a.node_disjoint_exits = 1) AS single_exit,
                       count(s.tuik_code) FILTER (WHERE a.node_disjoint_exits = 1 AND f.forest_contact)
                           AS single_exit_near_forest,
                       count(s.tuik_code) FILTER (WHERE a.node_disjoint_exits IS NULL) AS not_evaluated,
                       count(s.tuik_code) FILTER (WHERE f.risk_class = 'Düşük') AS low,
                       count(s.tuik_code) FILTER (WHERE f.risk_class = 'Orta') AS medium,
                       count(s.tuik_code) FILTER (WHERE f.risk_class = 'Yüksek') AS high,
                       count(s.tuik_code) FILTER (WHERE f.risk_class = 'Çok yüksek') AS very_high,
                       coalesce(sum(s.pop_registered)
                           FILTER (WHERE f.risk_class IN ('Yüksek', 'Çok yüksek')), 0) AS people
                  FROM settlements s
            """ + LatestResultsSql.ACCESS_AND_FIRE + """
                 GROUP BY s.province_id
            )
            SELECT p.name, c.*, ST_AsGeoJSON(ST_Multi(p.outline), 3) AS boundary,
                   ST_X(p.label_point) AS label_lon, ST_Y(p.label_point) AS label_lat
              FROM counts c
              JOIN admin_areas p ON p.id = c.province_id AND p.level = 'province'
             ORDER BY p.name
            """;

    private static final String DISTRICT_NAMES_SQL = """
            SELECT d.name
              FROM admin_areas d
              JOIN admin_areas p ON p.id = d.parent_id AND p.level = 'province'
             WHERE d.level = 'district' AND p.name = :province
             ORDER BY d.name
            """;

    // Sınırlar ~50 m'de sadeleştirilir: il haritası için yeterli, yükü onda birine indirir.
    private static final String DISTRICTS_SQL = """
            SELECT d.name, ST_AsGeoJSON(ST_Multi(ST_SimplifyPreserveTopology(d.geom, 0.0005)), 5) AS boundary,
                   ST_X(d.label_point) AS label_lon, ST_Y(d.label_point) AS label_lat
              FROM admin_areas d
              JOIN admin_areas p ON p.id = d.parent_id AND p.level = 'province'
             WHERE d.level = 'district' AND p.name = :province
             ORDER BY d.name
            """;

    // Haritada kaydırılabilen alan ilin kutusundan ~1,5° taşar; komşular ~300 m'de sadeleştirilir.
    private static final String NEIGHBORS_SQL = """
            SELECT n.name, ST_AsGeoJSON(ST_Multi(ST_SimplifyPreserveTopology(n.geom, 0.003)), 4) AS boundary,
                   ST_X(n.label_point) AS label_lon, ST_Y(n.label_point) AS label_lat
              FROM admin_areas p
              JOIN admin_areas n ON n.level = 'province' AND n.id <> p.id
                                AND n.geom && ST_Expand(p.geom, 1.5)
             WHERE p.level = 'province' AND p.name = :province
             ORDER BY n.name
            """;

    // İlin yol ağı komşu illere taşar; yollar sınırın ~4 km dışında kesilir. Her sınıf tek bir
    // çoklu çizgi olur (~20 m'de sadeleştirilmiş).
    private static final String MAIN_ROADS_SQL = """
            WITH area AS MATERIALIZED (
                SELECT id, ST_Buffer(ST_Simplify(geom, 0.01), 0.04, 'quad_segs=2') AS geom
                  FROM admin_areas
                 WHERE level = 'province' AND name = :province
            )
            SELECT json_build_object(
                       'type', 'FeatureCollection',
                       'features', coalesce(json_agg(feature ORDER BY road_class), '[]'::json))::text
              FROM (
                SELECT e.road_class,
                       json_build_object(
                           'type', 'Feature',
                           'properties', json_build_object('roadClass', e.road_class),
                           'geometry', ST_AsGeoJSON(ST_Simplify(ST_Collect(e.geom), 0.0002), 4)::json
                       ) AS feature
                  FROM road_edges e
                  JOIN area ON area.id = e.province_id
                 WHERE e.road_class = ANY (:classes) AND ST_Intersects(area.geom, e.geom)
                 GROUP BY e.road_class
              ) roads
            """;

    private final JdbcClient jdbcClient;

    public JdbcProvinceRepository(JdbcClient jdbcClient) {
        this.jdbcClient = jdbcClient;
    }

    @Override
    public List<Province> findAll() {
        return provinces(null);
    }

    @Override
    public Optional<Province> findByName(String name) {
        return provinces(name).stream().findFirst();
    }

    private List<Province> provinces(String name) {
        return jdbcClient.sql(PROVINCES_SQL)
                .param("name", name, Types.VARCHAR)
                .query((rs, row) -> new Province(
                        rs.getString("name"),
                        rs.getInt("settlements"),
                        new Bounds(rs.getDouble("west"), rs.getDouble("south"), rs.getDouble("east"),
                                rs.getDouble("north"))))
                .list();
    }

    @Override
    public List<String> findNames() {
        return jdbcClient.sql(NAMES_SQL).query(String.class).list();
    }

    @Override
    public GeoJson findBoundary(String provinceName) {
        return new GeoJson(
                jdbcClient.sql(BOUNDARY_SQL).param("province", provinceName).query(String.class).single());
    }

    @Override
    public Optional<Instant> findLastUpdate(String provinceName) {
        return jdbcClient.sql(LAST_UPDATE_SQL)
                .param("province", provinceName)
                .query((rs, row) -> Optional.ofNullable(instant(rs, "updated_at")))
                .single();
    }

    @Override
    public List<ProvinceOverview> findOverview() {
        return jdbcClient.sql(OVERVIEW_SQL)
                .query((rs, row) -> new ProvinceOverview(
                        rs.getString("name"),
                        rs.getInt("settlements"),
                        rs.getInt("hamlets"),
                        rs.getInt("single_exit"),
                        rs.getInt("single_exit_near_forest"),
                        rs.getInt("not_evaluated"),
                        new RiskCounts(rs.getInt("low"), rs.getInt("medium"), rs.getInt("high"),
                                rs.getInt("very_high")),
                        rs.getLong("people"),
                        new GeoJson(rs.getString("boundary")),
                        labelPoint(rs)))
                .list();
    }

    @Override
    public List<String> findDistrictNames(String provinceName) {
        return jdbcClient.sql(DISTRICT_NAMES_SQL).param("province", provinceName).query(String.class).list();
    }

    @Override
    public List<District> findDistricts(String provinceName) {
        return jdbcClient.sql(DISTRICTS_SQL)
                .param("province", provinceName)
                .query((rs, row) -> new District(
                        rs.getString("name"), new GeoJson(rs.getString("boundary")), labelPoint(rs)))
                .list();
    }

    @Override
    public List<NeighborProvince> findNeighbors(String provinceName) {
        return jdbcClient.sql(NEIGHBORS_SQL)
                .param("province", provinceName)
                .query((rs, row) -> new NeighborProvince(
                        rs.getString("name"), new GeoJson(rs.getString("boundary")), labelPoint(rs)))
                .list();
    }

    @Override
    public GeoJson findMainRoads(String provinceName, List<String> roadClasses) {
        String json = jdbcClient.sql(MAIN_ROADS_SQL)
                .param("province", provinceName)
                .param("classes", roadClasses.toArray(String[]::new))
                .query(String.class)
                .single();
        return new GeoJson(json);
    }

    private static Coordinate labelPoint(ResultSet rs) throws SQLException {
        return new Coordinate(rs.getDouble("label_lon"), rs.getDouble("label_lat"));
    }
}
