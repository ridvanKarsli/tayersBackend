package tr.tayers.presentation.controller;

import static org.hamcrest.Matchers.containsString;
import static org.hamcrest.Matchers.not;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.sql.SQLException;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.stream.Stream;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.webmvc.test.autoconfigure.WebMvcTest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.dao.DataAccessResourceFailureException;
import org.springframework.dao.QueryTimeoutException;
import org.springframework.http.MediaType;
import org.springframework.jdbc.BadSqlGrammarException;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.transaction.CannotCreateTransactionException;
import tr.tayers.application.service.SystemStatusService;
import tr.tayers.domain.model.DataSourceSnapshot;
import tr.tayers.domain.model.SchemaVersion;
import tr.tayers.domain.repository.DataSourceRepository;
import tr.tayers.domain.repository.SchemaVersionRepository;
import tr.tayers.presentation.ApiPaths;

// Hata testlerinin beklenen yığın izleri çıktıyı doldurmasın.
@WebMvcTest(
        controllers = SystemStatusController.class,
        properties = "logging.level.tr.tayers.presentation.exception.GlobalExceptionHandler=OFF")
@Import(SystemStatusService.class)
class SystemStatusControllerTest {

    private static final Instant NOW = Instant.parse("2026-10-30T12:00:00Z");

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private BreakableSchema schema;

    @BeforeEach
    void repair() {
        schema.failure = null;
    }

    @Test
    void returnsStatusAsJson() throws Exception {
        mockMvc.perform(get(ApiPaths.SYSTEM_STATUS))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_JSON))
                .andExpect(jsonPath("$.schemaVersion").value("19"))
                .andExpect(jsonPath("$.dataLoaded").value(true))
                .andExpect(jsonPath("$.dataSources[0].source").value("osm"))
                .andExpect(jsonPath("$.dataSources[0].license").value("ODbL"))
                .andExpect(jsonPath("$.checkedAt").value("2026-10-30T12:00:00Z"));
    }

    @ParameterizedTest
    @MethodSource("temporaryFailures")
    void temporaryDatabaseFailureAsksToTryAgainWithoutInternals(RuntimeException failure) throws Exception {
        schema.failure = failure;

        mockMvc.perform(get(ApiPaths.SYSTEM_STATUS))
                .andExpect(status().isServiceUnavailable())
                .andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_PROBLEM_JSON))
                .andExpect(jsonPath("$.title").value("Veri geçici olarak alınamıyor"))
                .andExpect(content().string(not(containsString("gizli_tablo"))));
    }

    static Stream<RuntimeException> temporaryFailures() {
        return Stream.of(
                new DataAccessResourceFailureException("connection refused: gizli_tablo"),
                new CannotCreateTransactionException("havuz dolu: gizli_tablo"),
                new QueryTimeoutException("statement timeout: SELECT * FROM gizli_tablo"));
    }

    @ParameterizedTest
    @MethodSource("permanentFailures")
    void softwareErrorIsAnInternalErrorNotATemporaryOutage(RuntimeException failure) throws Exception {
        schema.failure = failure;

        mockMvc.perform(get(ApiPaths.SYSTEM_STATUS))
                .andExpect(status().isInternalServerError())
                .andExpect(jsonPath("$.title").value("Beklenmeyen hata"))
                .andExpect(content().string(not(containsString("gizli_sutun"))));
    }

    static Stream<RuntimeException> permanentFailures() {
        return Stream.of(
                new IllegalStateException("gizli_sutun boş"),
                new BadSqlGrammarException("durum", "SELECT gizli_sutun", new SQLException("bozuk")));
    }

    @Test
    void unknownPathStaysNotFoundAndIsNotSwallowedByTheCatchAllHandler() throws Exception {
        mockMvc.perform(get(ApiPaths.API_V1 + "/olmayan")).andExpect(status().isNotFound());
    }

    static final class BreakableSchema implements SchemaVersionRepository {

        private RuntimeException failure;

        @Override
        public SchemaVersion findCurrent() {
            if (failure != null) {
                throw failure;
            }
            return SchemaVersion.parse("19");
        }
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class Repositories {

        @Bean
        BreakableSchema schemaVersionRepository() {
            return new BreakableSchema();
        }

        @Bean
        DataSourceRepository dataSourceRepository() {
            return () -> List.of(new DataSourceSnapshot("osm", NOW, "ODbL"));
        }

        @Bean
        Clock clock() {
            return Clock.fixed(NOW, ZoneOffset.UTC);
        }
    }
}
