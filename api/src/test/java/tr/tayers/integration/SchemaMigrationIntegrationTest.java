package tr.tayers.integration;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.List;
import org.flywaydb.core.Flyway;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.test.context.jdbc.Sql;
import org.springframework.test.web.servlet.MockMvc;
import tr.tayers.presentation.ApiPaths;

/** Boş bir veritabanına bütün migration'lar uygulanınca oluşan şema. */
@IntegrationTest
class SchemaMigrationIntegrationTest {

    @Autowired
    private JdbcClient jdbc;

    @Autowired
    private Flyway flyway;

    @Autowired
    private MockMvc mockMvc;

    @Test
    void createsTheTablesTheAnalysisEngineWritesTo() {
        List<String> tables = jdbc.sql("""
                SELECT table_name FROM information_schema.tables
                 WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
                """).query(String.class).list();

        assertThat(tables).contains(
                "admin_areas", "settlements", "road_nodes", "road_edges", "settlement_access",
                "settlement_exit_paths", "fire_exposure", "risk_rules", "historical_fires", "data_versions",
                "job_runs", "source_boundaries", "source_tuik_settlements", "province_results");
    }

    @Test
    void unusedColumnsAreGone() {
        List<String> columns = jdbc.sql("""
                SELECT table_name || '.' || column_name FROM information_schema.columns WHERE table_schema = 'public'
                """).query(String.class).list();

        assertThat(columns)
                .contains("fire_exposure.scored_exits", "settlements.search_name", "admin_areas.label_point")
                .doesNotContain(
                        "settlement_access.worst_single_closure_exits", "settlement_access.best_path_ids",
                        "fire_exposure.burned_ha_10y", "historical_fires.area_ha", "road_edges.forest_ratio");
    }

    @Test
    void enforcesItsRulesEvenWithoutTheApplication() {
        assertThatThrownBy(() -> jdbc.sql("""
                INSERT INTO admin_areas (level, name, parent_id, geom)
                VALUES ('district', 'Datça', NULL, ST_Multi(ST_MakeEnvelope(27, 36, 28, 37, 4326)))
                """).update())
                .as("ilçe bir ile bağlıdır")
                .isInstanceOf(DataIntegrityViolationException.class);
    }

    @Test
    void requestsAreCutOffAfterAWhileButMigrationsAreNot() {
        assertThat(jdbc.sql("SHOW statement_timeout").query(String.class).single()).isEqualTo("15s");
        assertThat(jdbc.sql("SHOW jit").query(String.class).single()).isEqualTo("off");

        JdbcClient migrations = JdbcClient.create(flyway.getConfiguration().getDataSource());
        assertThat(migrations.sql("SHOW statement_timeout").query(String.class).single()).isEqualTo("0");
    }

    @Test
    @Sql("/integration/sample.sql")
    @Sql(scripts = "/integration/cleanup.sql", executionPhase = Sql.ExecutionPhase.AFTER_TEST_METHOD)
    void statusReportsSchemaVersionAndLatestCopyOfEachSource() throws Exception {
        mockMvc.perform(get(ApiPaths.SYSTEM_STATUS))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.schemaVersion").value("19"))
                .andExpect(jsonPath("$.dataLoaded").value(true))
                .andExpect(jsonPath("$.dataSources.length()").value(2))
                .andExpect(jsonPath("$.dataSources[0].source").value("osm"))
                .andExpect(jsonPath("$.dataSources[0].downloadedAt").value("2026-11-04T02:00:00Z"));
    }
}
