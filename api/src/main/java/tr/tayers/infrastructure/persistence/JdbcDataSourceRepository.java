package tr.tayers.infrastructure.persistence;

import java.util.List;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Repository;
import tr.tayers.domain.model.DataSourceSnapshot;
import tr.tayers.domain.repository.DataSourceRepository;

@Repository
public class JdbcDataSourceRepository implements DataSourceRepository {

    private static final String LATEST_PER_SOURCE_SQL = """
            SELECT DISTINCT ON (source) source, downloaded_at, license
              FROM data_versions
             ORDER BY source, downloaded_at DESC
            """;

    private final JdbcClient jdbcClient;

    public JdbcDataSourceRepository(JdbcClient jdbcClient) {
        this.jdbcClient = jdbcClient;
    }

    @Override
    public List<DataSourceSnapshot> findLatestPerSource() {
        return jdbcClient.sql(LATEST_PER_SOURCE_SQL)
                .query((resultSet, rowNumber) -> new DataSourceSnapshot(
                        resultSet.getString("source"),
                        resultSet.getTimestamp("downloaded_at").toInstant(),
                        resultSet.getString("license")))
                .list();
    }
}
