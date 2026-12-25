package tr.tayers.infrastructure.persistence;

import static tr.tayers.infrastructure.persistence.SqlRows.instant;
import static tr.tayers.infrastructure.persistence.SqlRows.integer;

import java.time.LocalDate;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Repository;
import tr.tayers.domain.model.DataDates;
import tr.tayers.domain.repository.DataDatesRepository;

@Repository
public class JdbcDataDatesRepository implements DataDatesRepository {

    private static final String DATES_SQL = """
            SELECT (SELECT max(computed_at) FROM fire_exposure) AS results_at,
                   (SELECT max(downloaded_at) FROM data_versions WHERE source = 'osm') AS roads_at,
                   (SELECT max(history_cutoff) FROM fire_exposure) AS fires_until,
                   (SELECT max(year) FROM source_tuik_settlements) AS population_year,
                   (SELECT nullif(count(*), 0)::int FROM source_tuik_settlements
                     WHERE year = (SELECT max(year) FROM source_tuik_settlements)) AS registered_places
            """;

    private final JdbcClient jdbcClient;

    public JdbcDataDatesRepository(JdbcClient jdbcClient) {
        this.jdbcClient = jdbcClient;
    }

    @Override
    public DataDates find() {
        return jdbcClient.sql(DATES_SQL)
                .query((rs, row) -> new DataDates(
                        instant(rs, "results_at"),
                        instant(rs, "roads_at"),
                        rs.getObject("fires_until", LocalDate.class),
                        integer(rs, "population_year"),
                        integer(rs, "registered_places")))
                .single();
    }
}
