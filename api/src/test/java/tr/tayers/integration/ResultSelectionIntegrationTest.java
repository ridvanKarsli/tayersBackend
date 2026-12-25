package tr.tayers.integration;

import static org.hamcrest.Matchers.contains;
import static org.hamcrest.Matchers.nullValue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.test.context.jdbc.Sql;
import org.springframework.test.json.JsonCompareMode;
import org.springframework.test.web.servlet.MockMvc;

/** Hangi hesabın yayımlandığı: iller ayrı zamanlarda, erişim ve yangın sonuçları ayrı işlerde yazılır. */
@IntegrationTest
@Sql("/integration/sample.sql")
@Sql(scripts = "/integration/cleanup.sql", executionPhase = Sql.ExecutionPhase.AFTER_TEST_METHOD)
class ResultSelectionIntegrationTest {

    private static final String DATCA = "/api/v1/settlements/mugla/datca/";

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private JdbcClient jdbc;

    @Test
    void provinceComputedWithOlderSettingsKeepsItsScores() throws Exception {
        // Örnekte Aydın, Muğla'dan sonra yeni bir ayar sürümüyle hesaplanmıştır.
        mockMvc.perform(get(DATCA + "mesudiye")).andExpect(jsonPath("$.status").value("SCORED"));
        mockMvc.perform(get("/api/v1/provinces/overview")).andExpect(jsonPath("$[1].risk.high").value(1));
    }

    @Test
    void latestComputationOfASettlementIsShown() throws Exception {
        jdbc.sql("""
                INSERT INTO fire_exposure (settlement_id, data_version, config_version, scored_exits, forest_contact,
                                           history_cutoff, risk_score, risk_class, risk_components, computed_at)
                SELECT id, 'yangin-2', 'c2', 2, TRUE, '2026-11-06', 33, 'Orta', '{"exits": 28}', '2026-11-06T06:00Z'
                  FROM settlements WHERE name = 'Mesudiye'
                """).update();

        mockMvc.perform(get(DATCA + "mesudiye"))
                .andExpect(jsonPath("$.fire.riskScore").value(33.0))
                .andExpect(jsonPath("$.fire.historyCutoff").value("2026-11-06"));
    }

    @Test
    void forestShareOfAnOldRouteIsNotShownForTheNewOne() throws Exception {
        mockMvc.perform(get(DATCA + "mesudiye")).andExpect(jsonPath("$.access.exits[0].forestRatio").value(0.9));

        jdbc.sql("UPDATE settlement_access SET computed_at = '2026-11-01T03:00Z'").update();

        mockMvc.perform(get(DATCA + "mesudiye"))
                .andExpect(jsonPath("$.status").value("SCORED"))
                .andExpect(jsonPath("$.access.exits[0].forestRatio").isEmpty());
    }

    @Test
    void scoreOfAnOldExitCountIsNotPublishedAnywhere() throws Exception {
        jdbc.sql("""
                UPDATE settlement_access SET edge_disjoint_exits = 1, node_disjoint_exits = 1
                 WHERE settlement_id = (SELECT id FROM settlements WHERE name = 'Mesudiye')
                """).update();

        mockMvc.perform(get(DATCA + "mesudiye"))
                .andExpect(jsonPath("$.status").value("NOT_COMPUTED"))
                .andExpect(jsonPath("$.access.nodeDisjointExits").value(1))
                .andExpect(jsonPath("$.access.exits[*].forestRatio", contains(nullValue(), nullValue())))
                .andExpect(jsonPath("$.fire").isEmpty())
                .andExpect(jsonPath("$.nearbyFires").isEmpty())
                .andExpect(jsonPath("$.standing").isEmpty());
        mockMvc.perform(get("/api/v1/provinces/mugla/map"))
                .andExpect(jsonPath("$.settlements[?(@.slug == 'mesudiye')].status").value("NOT_COMPUTED"))
                .andExpect(jsonPath("$.settlements[?(@.slug == 'mesudiye')].riskScore", contains(nullValue())));
        mockMvc.perform(get("/api/v1/provinces/overview"))
                .andExpect(jsonPath("$[1].risk.high").value(0))
                .andExpect(jsonPath("$[1].singleExit").value(2))
                .andExpect(jsonPath("$[1].singleExitNearForest").value(1))
                .andExpect(jsonPath("$[1].peopleAtHighRisk").value(120));
        mockMvc.perform(get("/api/v1/places").param("q", "mesudiye"))
                .andExpect(jsonPath("$[0].riskClass").isEmpty());
        // Komşusunun sırası ve yakındakiler listesi de eski puanı saymaz.
        mockMvc.perform(get(DATCA + "yaka"))
                .andExpect(jsonPath("$.standing.provinceTotal").value(1))
                .andExpect(jsonPath("$.nearby[?(@.settlement.slug == 'mesudiye')].settlement.status")
                        .value("NOT_COMPUTED"));
    }

    @Test
    void unknownExitCountMatchesAFireResultComputedWithoutOne() throws Exception {
        jdbc.sql("""
                INSERT INTO fire_exposure (settlement_id, data_version, config_version, scored_exits, forest_contact,
                                           history_cutoff, computed_at)
                SELECT id, 'yangin-1', 'c1', NULL, TRUE, '2026-10-31', '2026-10-31T06:00Z'
                  FROM settlements WHERE name = 'İskele'
                """).update();

        mockMvc.perform(get(DATCA + "iskele"))
                .andExpect(jsonPath("$.status").value("NOT_EVALUATED"))
                .andExpect(jsonPath("$.fire.forestContact").value(true));
    }

    @Test
    void riskRulesAreThoseOfTheLastComputation() throws Exception {
        mockMvc.perform(get("/api/v1/risk-rules"))
                .andExpect(status().isOk())
                .andExpect(content().json("""
                        {"exitPoints": [55, 45, 28, 15, 7], "historyMax": 5, "openArea": {"minDistanceM": 2000}}
                        """, JsonCompareMode.STRICT));

        jdbc.sql("DELETE FROM fire_exposure").update();
        mockMvc.perform(get("/api/v1/risk-rules")).andExpect(status().isNotFound());
    }

    @Test
    void dataDatesDescribeTheLatestOfEachInput() throws Exception {
        mockMvc.perform(get("/api/v1/data-dates"))
                .andExpect(status().isOk())
                .andExpect(content().json("""
                        {"resultsAt": "2026-11-05T06:00:00Z", "roadsAt": "2026-11-04T02:00:00Z",
                         "firesUntil": "2026-10-31", "populationYear": 2025, "registeredPlaces": 1}
                        """, JsonCompareMode.STRICT));
    }

    @Test
    @Sql("/integration/cleanup.sql")
    void emptyDatabaseAnswersWithoutData() throws Exception {
        mockMvc.perform(get("/api/v1/data-dates"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.resultsAt").isEmpty())
                .andExpect(jsonPath("$.populationYear").isEmpty());
        mockMvc.perform(get("/api/v1/provinces/overview"))
                .andExpect(status().isOk())
                .andExpect(content().json("[]"));
        mockMvc.perform(get("/api/v1/places").param("q", "mugla")).andExpect(content().json("[]"));
        mockMvc.perform(get("/api/v1/provinces/mugla/map")).andExpect(status().isNotFound());
    }
}
