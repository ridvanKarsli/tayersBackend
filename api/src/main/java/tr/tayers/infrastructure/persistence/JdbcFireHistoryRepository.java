package tr.tayers.infrastructure.persistence;

import java.time.LocalDate;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.function.Function;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Repository;
import tr.tayers.domain.model.FirmsSeries;
import tr.tayers.domain.model.FirmsSeries.ProductSpan;
import tr.tayers.domain.model.GeoJson;
import tr.tayers.domain.repository.FireHistoryRepository;

@Repository
public class JdbcFireHistoryRepository implements FireHistoryRepository {

    // Uzaklık analiz motorundaki gibi ölçülür: önce dizini kullanan kaba derece süzgeci, sonra metre.
    private static final String NEAR_SQL = """
            SELECT json_build_object(
                       'type', 'FeatureCollection',
                       'features', coalesce(json_agg(json_build_object(
                           'type', 'Feature',
                           'geometry', ST_AsGeoJSON(h.geom, 5)::json,
                           'properties', json_build_object('date', h.date))
                       ORDER BY h.date), '[]'::json))::text
              FROM settlements s
              JOIN historical_fires h
                ON ST_DWithin(h.geom, s.footprint,
                              :radius / (111320.0 * greatest(cos(radians(ST_Y(s.point))), 0.01)) * 1.05)
               AND ST_DWithin(h.geom::geography, s.footprint::geography, :radius)
              JOIN unnest(:products, :starts::date[], :ends::date[]) AS span (product, first_day, end_day)
                ON h.product = span.product AND h.date >= span.first_day AND h.date < span.end_day
             WHERE s.id = :id AND h.date >= :from AND h.date < :to
            """;

    private static final String FIRST_DAYS_SQL = """
            SELECT p.product, h.date
              FROM unnest(:products) AS p (product)
             CROSS JOIN LATERAL (
                SELECT date FROM historical_fires
                 WHERE product = p.product
                 ORDER BY date
                 LIMIT 1
             ) h
            """;

    private final JdbcClient jdbcClient;

    public JdbcFireHistoryRepository(JdbcClient jdbcClient) {
        this.jdbcClient = jdbcClient;
    }

    @Override
    public GeoJson findNear(
            long settlementId, double radiusM, LocalDate from, LocalDate to, FirmsSeries series) {
        List<ProductSpan> spans = series.spans(firstDays(series.products()));
        String json = jdbcClient.sql(NEAR_SQL)
                .param("id", settlementId)
                .param("radius", radiusM)
                .param("from", from)
                .param("to", to)
                .param("products", texts(spans, ProductSpan::product))
                .param("starts", texts(spans, span -> Objects.toString(span.start(), "-infinity")))
                .param("ends", texts(spans, span -> Objects.toString(span.end(), "infinity")))
                .query(String.class)
                .single();
        return new GeoJson(json);
    }

    private Map<String, LocalDate> firstDays(List<String> products) {
        Map<String, LocalDate> days = new HashMap<>();
        jdbcClient.sql(FIRST_DAYS_SQL)
                .param("products", products.toArray(String[]::new))
                .query(rs -> {
                    days.put(rs.getString("product"), rs.getObject("date", LocalDate.class));
                });
        return days;
    }

    private static String[] texts(List<ProductSpan> spans, Function<ProductSpan, String> value) {
        return spans.stream().map(value).toArray(String[]::new);
    }
}
