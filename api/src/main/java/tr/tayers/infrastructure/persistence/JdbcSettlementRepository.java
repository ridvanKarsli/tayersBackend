package tr.tayers.infrastructure.persistence;

import static tr.tayers.infrastructure.persistence.SqlRows.decimal;
import static tr.tayers.infrastructure.persistence.SqlRows.geoJson;
import static tr.tayers.infrastructure.persistence.SqlRows.numbers;
import static tr.tayers.infrastructure.persistence.SqlRows.texts;

import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.List;
import java.util.Optional;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Repository;
import tr.tayers.domain.model.ExitRoute;
import tr.tayers.domain.model.GeoJson;
import tr.tayers.domain.model.NamedSettlement;
import tr.tayers.domain.model.SettlementMarker;
import tr.tayers.domain.model.SettlementProfile;
import tr.tayers.domain.repository.SettlementRepository;

@Repository
public class JdbcSettlementRepository implements SettlementRepository {

    private static final String MARKERS_SQL = SettlementMarkerRow.SELECT + """
             WHERE p.name = :province
             ORDER BY d.name, s.name, s.id
            """;

    private static final String NAMES_SQL = """
            SELECT s.id, s.name
              FROM settlements s
              JOIN admin_areas p ON p.id = s.province_id AND p.level = 'province'
              JOIN admin_areas d ON d.id = s.district_id
             WHERE p.name = :province AND d.name = :district
             ORDER BY s.id
            """;

    private static final String PROFILE_SQL = SettlementProfileRow.SELECT + """
             WHERE s.id = :id
            """;

    // Kenarlar sırasıyla tek çizgiye birleştirilir ve yerleşimden dışarı çevrilir. Yolun geçtiği yerler
    // ~500 m yakınındaki, ucundaki yer ~5 km yakınındaki yerleşimlerdir. Yollar orman oranından sonra yeniden
    // hesaplandıysa numaraları değişmiş olabilir; eski oran yeni yola yazılmaz.
    private static final String EXITS_SQL = """
            WITH steps AS (
                SELECT x.exit_no, x.length_m, x.track_ratio,
                       CASE WHEN f.computed_at >= a.computed_at THEN f.exit_forest_ratios[x.exit_no] END AS forest_ratio,
                       u.edge_id, u.ord, e.geom, e.length_m AS edge_m, e.is_track,
                       count(*) OVER (PARTITION BY u.edge_id) > 1 AS shared
                  FROM settlements s
            """ + LatestResultsSql.ACCESS_AND_FIRE + LatestResultsSql.EXIT_PATHS + """
                 CROSS JOIN LATERAL unnest(x.edge_ids) WITH ORDINALITY AS u(edge_id, ord)
                  JOIN road_edges e ON e.id = u.edge_id
                 WHERE s.id = :id
            ), merged AS (
                SELECT exit_no, length_m, track_ratio, forest_ratio,
                       ST_LineMerge(ST_Collect(geom ORDER BY ord)) AS line,
                       ST_LineMerge(ST_Collect(geom) FILTER (WHERE is_track)) AS track,
                       coalesce(sum(edge_m) FILTER (WHERE shared), 0) AS shared_m
                  FROM steps
                 GROUP BY exit_no, length_m, track_ratio, forest_ratio
            ), outward AS (
                SELECT m.exit_no, m.length_m, m.track_ratio, m.forest_ratio, m.shared_m, m.track,
                       s.id, s.point, s.footprint,
                       CASE WHEN ST_StartPoint(m.line) <-> s.point > ST_EndPoint(m.line) <-> s.point
                            THEN ST_Reverse(m.line) ELSE m.line END AS line
                  FROM merged m
                  JOIN settlements s ON s.id = :id
            )
            SELECT o.exit_no, o.length_m, o.track_ratio, o.forest_ratio, o.shared_m,
                   ST_AsGeoJSON(o.line, 6) AS geometry,
                   (SELECT ST_AsGeoJSON(ST_Collect(
                               CASE WHEN ST_LineLocatePoint(o.line, ST_StartPoint(part.geom))
                                       > ST_LineLocatePoint(o.line, ST_EndPoint(part.geom))
                                    THEN ST_Reverse(part.geom) ELSE part.geom END), 6)
                      FROM ST_Dump(o.track) AS part) AS track_geometry,
                   (SELECT array_agg(DISTINCT other.exit_no ORDER BY other.exit_no)
                      FROM steps own
                      JOIN steps other ON other.edge_id = own.edge_id AND other.exit_no <> own.exit_no
                     WHERE own.exit_no = o.exit_no) AS shared_with,
                   ST_Distance(o.footprint::geography, o.line::geography) AS gap_m,
                   coalesce(degrees(ST_Azimuth(o.point::geography, ST_EndPoint(o.line)::geography)), 0) AS bearing,
                   (SELECT array_agg(v.name ORDER BY v.place)
                      FROM (SELECT n.name, ST_LineLocatePoint(o.line, n.point) AS place
                              FROM settlements n
                             WHERE n.id <> o.id AND ST_DWithin(n.point, o.line, 0.005)
                             ORDER BY ST_Distance(n.point, o.line)
                             LIMIT 3) AS v) AS passes_by,
                   (SELECT n.name
                      FROM settlements n
                     WHERE n.id <> o.id AND ST_DWithin(n.point, ST_EndPoint(o.line), 0.05)
                     ORDER BY n.point <-> ST_EndPoint(o.line)
                     LIMIT 1) AS ends_near
              FROM outward o
             ORDER BY o.exit_no
            """;

    private final JdbcClient jdbcClient;

    public JdbcSettlementRepository(JdbcClient jdbcClient) {
        this.jdbcClient = jdbcClient;
    }

    @Override
    public List<SettlementMarker> findMarkers(String provinceName) {
        return jdbcClient.sql(MARKERS_SQL)
                .param("province", provinceName)
                .query((rs, row) -> SettlementMarkerRow.map(rs))
                .list();
    }

    @Override
    public List<NamedSettlement> findNamesInDistrict(String provinceName, String districtName) {
        return jdbcClient.sql(NAMES_SQL)
                .param("province", provinceName)
                .param("district", districtName)
                .query((rs, row) -> new NamedSettlement(rs.getLong("id"), rs.getString("name")))
                .list();
    }

    @Override
    public Optional<SettlementProfile> findProfile(long settlementId) {
        List<ExitRoute> exits = jdbcClient.sql(EXITS_SQL)
                .param("id", settlementId)
                .query((rs, row) -> exit(rs))
                .list();
        return jdbcClient.sql(PROFILE_SQL)
                .param("id", settlementId)
                .query((rs, row) -> SettlementProfileRow.map(rs, exits))
                .optional();
    }

    private static ExitRoute exit(ResultSet rs) throws SQLException {
        return new ExitRoute(
                rs.getInt("exit_no"),
                rs.getDouble("length_m"),
                decimal(rs, "forest_ratio"),
                decimal(rs, "track_ratio"),
                rs.getDouble("bearing"),
                texts(rs, "passes_by"),
                rs.getString("ends_near"),
                rs.getDouble("shared_m"),
                numbers(rs, "shared_with"),
                rs.getDouble("gap_m"),
                new GeoJson(rs.getString("geometry")),
                geoJson(rs, "track_geometry"));
    }
}
