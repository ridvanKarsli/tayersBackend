package tr.tayers.integration;

import static org.hamcrest.Matchers.contains;
import static org.hamcrest.Matchers.containsInAnyOrder;
import static org.hamcrest.Matchers.matchesPattern;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.jdbc.Sql;
import org.springframework.test.web.servlet.MockMvc;

@IntegrationTest
@Sql("/integration/sample.sql")
@Sql(scripts = "/integration/cleanup.sql", executionPhase = Sql.ExecutionPhase.AFTER_TEST_METHOD)
class ProvinceApiIntegrationTest {

    @Autowired
    private MockMvc mockMvc;

    @Test
    void listsOnlyProvincesWithSettlements() throws Exception {
        mockMvc.perform(get("/api/v1/provinces"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$[*].slug", contains("aydin", "mugla")))
                .andExpect(jsonPath("$[1].settlementCount").value(3))
                .andExpect(jsonPath("$[1].bounds.west").value(27.0))
                .andExpect(jsonPath("$[1].bounds.north").value(37.5));
    }

    @Test
    void overviewCountsRegisteredSettlementsAndHamletsSeparately() throws Exception {
        mockMvc.perform(get("/api/v1/provinces/overview"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$[*].slug", contains("aydin", "mugla")))
                .andExpect(jsonPath("$[0].settlementCount").value(1))
                .andExpect(jsonPath("$[0].peopleAtHighRisk").value(0))
                .andExpect(jsonPath("$[1].settlementCount").value(3))
                .andExpect(jsonPath("$[1].hamletCount").value(2))
                .andExpect(jsonPath("$[1].singleExit").value(1))
                .andExpect(jsonPath("$[1].singleExitNearForest").value(1))
                .andExpect(jsonPath("$[1].notEvaluated").value(1))
                .andExpect(jsonPath("$[1].risk.low").value(0))
                .andExpect(jsonPath("$[1].risk.medium").value(0))
                .andExpect(jsonPath("$[1].risk.high").value(1))
                .andExpect(jsonPath("$[1].risk.veryHigh").value(1))
                .andExpect(jsonPath("$[1].peopleAtHighRisk").value(1111))
                .andExpect(jsonPath("$[1].labelPoint.lat").value(37.0))
                .andExpect(jsonPath("$[1].boundary.type").value("MultiPolygon"));
    }

    @Test
    void mapCarriesBoundariesAndEverySettlement() throws Exception {
        mockMvc.perform(get("/api/v1/provinces/mugla/map"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.updatedAt").value("2026-10-31T06:00:00Z"))
                .andExpect(jsonPath("$.boundary.type").value("MultiPolygon"))
                .andExpect(jsonPath("$.boundary.coordinates[0][0][0]", contains(27, 36.5)))
                .andExpect(jsonPath("$.districts[*].slug", contains("datca")))
                .andExpect(jsonPath("$.districts[0].boundary.type").value("MultiPolygon"))
                .andExpect(jsonPath("$.districts[0].labelPoint.lat").value(36.75))
                .andExpect(jsonPath("$.settlements.length()").value(5))
                .andExpect(jsonPath("$.settlements[?(@.slug == 'yaka')].status").value("SCORED"))
                .andExpect(jsonPath("$.settlements[?(@.slug == 'yaka')].kind").value("NEIGHBORHOOD"))
                .andExpect(jsonPath("$.settlements[?(@.slug == 'cumali')].status").value("NOT_COMPUTED"))
                .andExpect(jsonPath("$.settlements[?(@.slug == 'iskele')].status").value("NOT_EVALUATED"))
                .andExpect(jsonPath("$.settlements[?(@.slug == 'iskele')].kind").value("HAMLET"));
        mockMvc.perform(get("/api/v1/provinces/aydin/map"))
                .andExpect(jsonPath("$.settlements[0].kind").value("VILLAGE"))
                .andExpect(jsonPath("$.settlements[0].status").value("NO_FOREST_CONTACT"));
    }

    @Test
    void nameWithoutLatinLettersDoesNotCloseTheProvince() throws Exception {
        mockMvc.perform(get("/api/v1/provinces/mugla/map"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.settlements[?(@.name == 'شملوان')].slug",
                        contains(matchesPattern("yerlesim-\\d+"))));
    }

    @Test
    void neighborsAreTheProvincesAroundTheMap() throws Exception {
        mockMvc.perform(get("/api/v1/provinces/mugla/neighbors"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$[*].slug", contains("aydin")))
                .andExpect(jsonPath("$[0].name").value("Aydın"))
                .andExpect(jsonPath("$[0].labelPoint.lon").isNumber())
                .andExpect(jsonPath("$[0].boundary.type").value("MultiPolygon"));
    }

    @Test
    void mainRoadsLeaveOutVillageRoads() throws Exception {
        mockMvc.perform(get("/api/v1/provinces/mugla/roads"))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith("application/geo+json"))
                .andExpect(jsonPath("$.features[*].properties.roadClass",
                        containsInAnyOrder("primary", "secondary", "tertiary")));
        mockMvc.perform(get("/api/v1/provinces/aydin/roads"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.features.length()").value(0));
    }
}
