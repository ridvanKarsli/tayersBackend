package tr.tayers.infrastructure.persistence;

import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Arrays;
import java.util.List;
import java.util.Optional;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Repository;
import tr.tayers.domain.model.Bounds;
import tr.tayers.domain.model.GeoJson;
import tr.tayers.domain.model.NearbySettlement;
import tr.tayers.domain.model.RiskStanding;
import tr.tayers.domain.repository.SettlementContextRepository;

@Repository
public class JdbcSettlementContextRepository implements SettlementContextRepository {

    private static final String STANDING_SQL = """
            WITH scored AS (
                SELECT s.id, s.district_id, f.risk_score AS score
                  FROM settlements s
            """ + LatestResultsSql.ACCESS_AND_FIRE + """
                 WHERE s.province_id = (SELECT province_id FROM settlements WHERE id = :id)
                   AND f.risk_score IS NOT NULL
                   AND (s.tuik_code IS NOT NULL OR s.id = :id)
            ), bins AS (
                SELECT bin, (SELECT count(*) FROM scored
                              WHERE least(floor(score / :width), :bins - 1) = bin) AS amount
                  FROM generate_series(0, :bins - 1) AS bin
            )
            SELECT (SELECT count(*) FROM scored WHERE score > own.score) + 1 AS province_rank,
                   (SELECT count(*) FROM scored) AS province_total,
                   (SELECT count(*) FROM scored
                     WHERE district_id = own.district_id AND score > own.score) + 1 AS district_rank,
                   (SELECT count(*) FROM scored WHERE district_id = own.district_id) AS district_total,
                   (SELECT array_agg(amount::integer ORDER BY bin) FROM bins) AS distribution
              FROM scored own
             WHERE own.id = :id
            """;

    private static final String NEAREST_SQL = """
            WITH own AS (SELECT id, point FROM settlements WHERE id = :id),
            near AS (
                SELECT n.id FROM settlements n, own
                 WHERE n.id <> own.id
                 ORDER BY n.point <-> own.point
                 LIMIT :limit
            )
            """ + SettlementMarkerRow.SELECT_WITH_DISTANCE + """
             WHERE s.id IN (SELECT id FROM near)
             ORDER BY distance_m, s.id
            """;

    // Çıkış yollarının kutusu, geniş ve dar ekranların ikisini de dolduracak kadar büyütülür.
    private static final String MAP_AREA_SQL = """
            WITH content AS (
                SELECT ST_Extent(ST_Collect(coalesce(s.footprint, s.point), e.geom)) AS box
                  FROM settlements s
            """ + LatestResultsSql.ACCESS + LatestResultsSql.EXIT_PATHS + """
                  LEFT JOIN road_edges e ON e.id = ANY (x.edge_ids)
                 WHERE s.id = :id
            ), frame AS (
                SELECT (ST_XMin(box) + ST_XMax(box)) / 2 AS lon, (ST_YMin(box) + ST_YMax(box)) / 2 AS lat,
                       ST_XMax(box) - ST_XMin(box) AS width, ST_YMax(box) - ST_YMin(box) AS height
                  FROM content
            )
            SELECT lon - half_width AS west, lat - half_height AS south,
                   lon + half_width AS east, lat + half_height AS north
              FROM (SELECT lon, lat, 0.02 + greatest(width * 0.8, height * 1.6) AS half_width,
                           0.02 + greatest(height * 0.8, width * 0.8) AS half_height
                      FROM frame) AS sized
            """;

    private static final String IN_AREA_SQL = """
            WITH own AS (SELECT id, point FROM settlements WHERE id = :id)
            """ + SettlementMarkerRow.SELECT_WITH_DISTANCE + """
             WHERE s.id <> :id
               AND s.point && ST_MakeEnvelope(:west, :south, :east, :north, 4326)
             ORDER BY distance_m, s.id
            """;

    // Çizgiler ~10 m'de sadeleştirilir: köy ölçeğinde görünmez, yükü azaltır.
    private static final String ROADS_SQL = """
            SELECT json_build_object(
                       'type', 'FeatureCollection',
                       'features', coalesce(json_agg(feature ORDER BY road_class), '[]'::json))::text
              FROM (
                SELECT e.road_class,
                       json_build_object(
                           'type', 'Feature',
                           'properties', json_build_object('roadClass', e.road_class),
                           'geometry', ST_AsGeoJSON(ST_Simplify(ST_Collect(e.geom), 0.0001), 5)::json
                       ) AS feature
                  FROM road_edges e
                 WHERE e.province_id = (SELECT province_id FROM settlements WHERE id = :id)
                   AND e.road_class = ANY (:classes)
                   AND e.geom && ST_MakeEnvelope(:west, :south, :east, :north, 4326)
                 GROUP BY e.road_class
              ) roads
            """;

    private final JdbcClient jdbcClient;

    public JdbcSettlementContextRepository(JdbcClient jdbcClient) {
        this.jdbcClient = jdbcClient;
    }

    @Override
    public Optional<RiskStanding> findStanding(long settlementId) {
        return jdbcClient.sql(STANDING_SQL)
                .param("id", settlementId)
                .param("width", RiskStanding.BIN_POINTS)
                .param("bins", RiskStanding.BINS)
                .query((rs, row) -> new RiskStanding(
                        rs.getInt("province_rank"),
                        rs.getInt("province_total"),
                        rs.getInt("district_rank"),
                        rs.getInt("district_total"),
                        Arrays.asList((Integer[]) rs.getArray("distribution").getArray())))
                .optional();
    }

    @Override
    public List<NearbySettlement> findNearest(long settlementId, int limit) {
        return jdbcClient.sql(NEAREST_SQL)
                .param("id", settlementId)
                .param("limit", limit)
                .query((rs, row) -> nearby(rs))
                .list();
    }

    @Override
    public Bounds findMapArea(long settlementId) {
        return jdbcClient.sql(MAP_AREA_SQL)
                .param("id", settlementId)
                .query((rs, row) -> new Bounds(
                        rs.getDouble("west"), rs.getDouble("south"), rs.getDouble("east"), rs.getDouble("north")))
                .single();
    }

    @Override
    public List<NearbySettlement> findSettlementsIn(Bounds area, long settlementId) {
        return within(jdbcClient.sql(IN_AREA_SQL), area)
                .param("id", settlementId)
                .query((rs, row) -> nearby(rs))
                .list();
    }

    @Override
    public GeoJson findRoadsIn(Bounds area, long settlementId, List<String> roadClasses) {
        String json = within(jdbcClient.sql(ROADS_SQL), area)
                .param("id", settlementId)
                .param("classes", roadClasses.toArray(String[]::new))
                .query(String.class)
                .single();
        return new GeoJson(json);
    }

    private static JdbcClient.StatementSpec within(JdbcClient.StatementSpec statement, Bounds area) {
        return statement
                .param("west", area.west())
                .param("south", area.south())
                .param("east", area.east())
                .param("north", area.north());
    }

    private static NearbySettlement nearby(ResultSet rs) throws SQLException {
        return new NearbySettlement(
                SettlementMarkerRow.map(rs), rs.getString("province"), rs.getDouble("distance_m"));
    }
}
