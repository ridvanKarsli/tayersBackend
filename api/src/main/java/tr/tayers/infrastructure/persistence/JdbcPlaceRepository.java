package tr.tayers.infrastructure.persistence;

import static tr.tayers.infrastructure.persistence.SqlRows.integer;

import java.util.List;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Repository;
import tr.tayers.domain.model.Place;
import tr.tayers.domain.model.PlaceKind;
import tr.tayers.domain.model.PlaceQuery;
import tr.tayers.domain.repository.PlaceRepository;

@Repository
public class JdbcPlaceRepository implements PlaceRepository {

    // Uzaklık: önce aranan metnin tamamı (adın kendisi, adın başı), sonra en iyi eşleşen sözcük
    // (adın kendisi, adın başı, bir sözcüğün başı, adın içi).
    private static final String SEARCH_SQL = """
            WITH matches AS (
                SELECT 'PROVINCE' AS kind, p.id, p.name, p.name AS province, NULL AS district,
                       NULL::integer AS population, p.search_name AS own, p.search_name AS path
                  FROM admin_areas p
                 WHERE p.level = 'province' AND p.search_name LIKE ANY (:patterns)
                   AND EXISTS (SELECT 1 FROM settlements s WHERE s.province_id = p.id)
                UNION ALL
                SELECT 'DISTRICT', d.id, d.name, p.name, d.name,
                       NULL, d.search_name, d.search_name || ' ' || p.search_name
                  FROM admin_areas d
                  JOIN admin_areas p ON p.id = d.parent_id
                 WHERE d.level = 'district' AND d.search_name LIKE ANY (:patterns)
                   AND EXISTS (SELECT 1 FROM settlements s WHERE s.district_id = d.id)
                UNION ALL
                SELECT 'SETTLEMENT', s.id, s.name, p.name, d.name,
                       s.pop_registered, s.search_name,
                       s.search_name || ' ' || d.search_name || ' ' || p.search_name
                  FROM settlements s
                  JOIN admin_areas d ON d.id = s.district_id
                  JOIN admin_areas p ON p.id = s.province_id
                 WHERE s.search_name LIKE ANY (:patterns)
            ), best AS (
                SELECT m.*,
                       CASE WHEN m.own = :phrase THEN 0
                            WHEN m.own LIKE :phrase || '%' THEN 1
                            ELSE (SELECT min(CASE WHEN m.own = word THEN 2
                                                  WHEN m.own LIKE word || '%' THEN 3
                                                  WHEN m.own LIKE '% ' || word || '%' THEN 4
                                                  ELSE 5 END)
                                    FROM unnest(:words) AS word
                                   WHERE m.own LIKE '%' || word || '%')
                       END AS distance
                  FROM matches m
                 WHERE m.path LIKE ALL (:patterns)
                 ORDER BY distance, array_position(ARRAY['PROVINCE', 'DISTRICT', 'SETTLEMENT'], m.kind),
                          m.population DESC NULLS LAST, m.name, m.id
                 LIMIT :limit
            )
            SELECT b.kind, b.id, b.name, b.province, b.district, b.population, f.risk_class
              FROM best b
              LEFT JOIN settlements s ON b.kind = 'SETTLEMENT' AND s.id = b.id
            """ + LatestResultsSql.ACCESS_AND_FIRE + """
             ORDER BY b.distance, array_position(ARRAY['PROVINCE', 'DISTRICT', 'SETTLEMENT'], b.kind),
                      b.population DESC NULLS LAST, b.name, b.id
            """;

    private final JdbcClient jdbcClient;

    public JdbcPlaceRepository(JdbcClient jdbcClient) {
        this.jdbcClient = jdbcClient;
    }

    @Override
    public List<Place> search(PlaceQuery query, int limit) {
        String[] words = query.words().toArray(String[]::new);
        String[] patterns = query.words().stream().map(word -> "%" + word + "%").toArray(String[]::new);
        return jdbcClient.sql(SEARCH_SQL)
                .param("phrase", query.phrase())
                .param("words", words)
                .param("patterns", patterns)
                .param("limit", limit)
                .query((rs, row) -> new Place(
                        PlaceKind.valueOf(rs.getString("kind")),
                        rs.getLong("id"),
                        rs.getString("name"),
                        rs.getString("province"),
                        rs.getString("district"),
                        integer(rs, "population"),
                        rs.getString("risk_class")))
                .list();
    }
}
