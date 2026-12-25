package tr.tayers.infrastructure.persistence;

import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Repository;
import tr.tayers.domain.model.SchemaVersion;
import tr.tayers.domain.repository.SchemaVersionRepository;

@Repository
public class FlywaySchemaVersionRepository implements SchemaVersionRepository {

    // Analiz motoru şema uyumunu aynı sorguyla denetler; sürümsüz (repeatable) migration'lar sayılmaz.
    private static final String LATEST_VERSION_SQL = """
            SELECT version
              FROM flyway_schema_history
             WHERE success AND version IS NOT NULL
             ORDER BY installed_rank DESC
             LIMIT 1
            """;

    private final JdbcClient jdbcClient;

    public FlywaySchemaVersionRepository(JdbcClient jdbcClient) {
        this.jdbcClient = jdbcClient;
    }

    @Override
    public SchemaVersion findCurrent() {
        return jdbcClient.sql(LATEST_VERSION_SQL)
                .query(String.class)
                .optional()
                .map(SchemaVersion::parse)
                .orElseThrow(() -> new IllegalStateException("Veritabanında uygulanmış migration yok."));
    }
}
