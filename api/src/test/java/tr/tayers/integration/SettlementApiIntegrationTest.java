package tr.tayers.integration;

import static org.hamcrest.Matchers.closeTo;
import static org.hamcrest.Matchers.contains;
import static org.hamcrest.Matchers.empty;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.test.context.jdbc.Sql;
import org.springframework.test.web.servlet.MockMvc;

@IntegrationTest
@Sql("/integration/sample.sql")
@Sql(scripts = "/integration/cleanup.sql", executionPhase = Sql.ExecutionPhase.AFTER_TEST_METHOD)
class SettlementApiIntegrationTest {

    private static final String DATCA = "/api/v1/settlements/mugla/datca/";

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private JdbcClient jdbc;

    @Test
    void exitsRunOutwardAsOneLineAndKnowWhatTheyPass() throws Exception {
        mockMvc.perform(get(DATCA + "mesudiye"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.access.exits.length()").value(2))
                // Ters yönde kayıtlı kenar da çıkışın yönüne çevrilir.
                .andExpect(jsonPath("$.access.exits[0].geometry.type").value("LineString"))
                .andExpect(jsonPath("$.access.exits[0].geometry.coordinates",
                        contains(contains(27.57, 36.7), contains(27.6, 36.7), contains(27.65, 36.71))))
                .andExpect(jsonPath("$.access.exits[0].lengthM").value(7200.0))
                .andExpect(jsonPath("$.access.exits[0].trackRatio").value(0.25))
                // Stabilize kesim de ters kayıtlıdır; çizgisi çıkışın yönündedir.
                .andExpect(jsonPath("$.access.exits[0].trackGeometry.type").value("MultiLineString"))
                .andExpect(jsonPath("$.access.exits[0].trackGeometry.coordinates[0]",
                        contains(contains(27.6, 36.7), contains(27.65, 36.71))))
                .andExpect(jsonPath("$.access.exits[0].bearingDeg", closeTo(81.1, 0.2)))
                .andExpect(jsonPath("$.access.exits[0].gapM").value(0.0))
                .andExpect(jsonPath("$.access.exits[0].passesBy", contains("İskele")))
                .andExpect(jsonPath("$.access.exits[0].endsNear").value("Yaka"))
                .andExpect(jsonPath("$.access.exits[1].passesBy", empty()))
                .andExpect(jsonPath("$.access.exits[1].trackRatio").isEmpty());
    }

    @Test
    void exitsRunOutwardWhicheverWayTheirRoadsWereRecorded() throws Exception {
        jdbc.sql("UPDATE road_edges SET geom = ST_Reverse(geom)").update();

        mockMvc.perform(get(DATCA + "mesudiye"))
                .andExpect(jsonPath("$.access.exits[0].geometry.coordinates",
                        contains(contains(27.57, 36.7), contains(27.6, 36.7), contains(27.65, 36.71))));
        mockMvc.perform(get(DATCA + "yaka"))
                .andExpect(jsonPath("$.access.exits[0].geometry.coordinates[0]", contains(27.66, 36.73)));
    }

    @Test
    void exitsSharingARoadNameEachOther() throws Exception {
        mockMvc.perform(get(DATCA + "mesudiye"))
                .andExpect(jsonPath("$.access.exits[0].sharedLengthM").value(4500.0))
                .andExpect(jsonPath("$.access.exits[0].sharedWith", contains(2)))
                .andExpect(jsonPath("$.access.exits[1].sharedLengthM").value(4500.0))
                .andExpect(jsonPath("$.access.exits[1].sharedWith", contains(1)));
        mockMvc.perform(get(DATCA + "yaka"))
                .andExpect(jsonPath("$.access.exits[0].sharedLengthM").value(0.0))
                .andExpect(jsonPath("$.access.exits[0].sharedWith", empty()));
    }

    @Test
    void singleExitShowsItsCriticalPoints() throws Exception {
        mockMvc.perform(get(DATCA + "yaka"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.settlement.approximateMatch").value(true))
                .andExpect(jsonPath("$.access.nodeDisjointExits").value(1))
                .andExpect(jsonPath("$.access.criticalNodes.type").value("MultiPoint"))
                .andExpect(jsonPath("$.access.criticalEdges.type").value("MultiLineString"))
                .andExpect(jsonPath("$.access.roadsUnmapped").value(true))
                .andExpect(jsonPath("$.access.exits[0].gapM", closeTo(777, 5)));
        mockMvc.perform(get(DATCA + "mesudiye"))
                .andExpect(jsonPath("$.settlement.approximateMatch").value(false))
                .andExpect(jsonPath("$.access.criticalNodes").isEmpty())
                .andExpect(jsonPath("$.access.criticalEdges").isEmpty());
    }

    @Test
    void scoreComesWithItsPartsAndPlaceInTheProvince() throws Exception {
        mockMvc.perform(get(DATCA + "mesudiye"))
                .andExpect(jsonPath("$.status").value("SCORED"))
                .andExpect(jsonPath("$.settlement.footprint.type").value("MultiPolygon"))
                .andExpect(jsonPath("$.fire.riskScore").value(52.53))
                .andExpect(jsonPath("$.fire.riskClass").value("Yüksek"))
                .andExpect(jsonPath("$.fire.riskBreakdown.exits").value(28.0))
                .andExpect(jsonPath("$.fire.riskBreakdown.history").value(0.08))
                .andExpect(jsonPath("$.access.exits[*].forestRatio", contains(0.9, 0.4)))
                .andExpect(jsonPath("$.standing.provinceRank").value(2))
                .andExpect(jsonPath("$.standing.provinceTotal").value(2))
                .andExpect(jsonPath("$.standing.districtRank").value(2))
                .andExpect(jsonPath("$.standing.distribution[10]").value(1))
                .andExpect(jsonPath("$.standing.distribution[14]").value(1));
    }

    @Test
    void showsOnlyTheFiresCountedInTheScore() throws Exception {
        mockMvc.perform(get(DATCA + "mesudiye"))
                .andExpect(jsonPath("$.fire.historyStart").value("2016-10-31"))
                .andExpect(jsonPath("$.nearbyFires.features[*].properties",
                        contains(Map.of("date", "2017-07-01"), Map.of("date", "2022-07-13"))))
                .andExpect(jsonPath("$.nearbyFires.features[0].geometry.type").value("Point"));
    }

    @Test
    void nearestSettlementsMayBeInAnotherProvince() throws Exception {
        mockMvc.perform(get(DATCA + "mesudiye"))
                .andExpect(jsonPath("$.nearby.length()").value(5))
                .andExpect(jsonPath("$.nearby[0].settlement.name").value("İskele"))
                .andExpect(jsonPath("$.nearby[0].distanceM", closeTo(1356, 10)))
                .andExpect(jsonPath("$.nearby[1].settlement.riskClass").value("Çok yüksek"))
                .andExpect(jsonPath("$.nearby[4].provinceSlug").value("aydin"))
                .andExpect(jsonPath("$.nearby[4].settlement.slug").value("kabalar"));
    }

    @Test
    void settlementWithoutLatinNameOpensAtTheAddressOnTheMap() throws Exception {
        long id = jdbc.sql("SELECT id FROM settlements WHERE name = 'شملوان'").query(Long.class).single();

        mockMvc.perform(get(DATCA + "yerlesim-" + id))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.settlement.name").value("شملوان"))
                .andExpect(jsonPath("$.settlement.kind").value("HAMLET"))
                .andExpect(jsonPath("$.status").value("NOT_COMPUTED"))
                .andExpect(jsonPath("$.access").isEmpty())
                .andExpect(jsonPath("$.standing").isEmpty());
    }

    @Test
    void surroundingsCoverTheExitsAndLeaveOutStreets() throws Exception {
        mockMvc.perform(get(DATCA + "mesudiye/surroundings"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.area.west", closeTo(27.522, 0.001)))
                .andExpect(jsonPath("$.area.east", closeTo(27.695, 0.001)))
                .andExpect(jsonPath("$.settlements[*].settlement.name", contains("İskele", "Yaka")))
                .andExpect(jsonPath("$.roads.features[*].properties.roadClass",
                        contains("primary", "secondary", "tertiary", "unclassified")));
        // Çıkışı hesaplanmamış yerleşimin haritası kendi çevresini gösterir.
        mockMvc.perform(get(DATCA + "cumali/surroundings"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.area.south", closeTo(36.65, 0.01)))
                .andExpect(jsonPath("$.roads.features", empty()));
    }

    @Test
    void unknownSettlementIsNotFound() throws Exception {
        mockMvc.perform(get(DATCA + "olmayan")).andExpect(status().isNotFound());
        mockMvc.perform(get("/api/v1/settlements/aydin/datca/mesudiye")).andExpect(status().isNotFound());
        mockMvc.perform(get(DATCA + "olmayan/surroundings")).andExpect(status().isNotFound());
    }
}
