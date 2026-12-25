package tr.tayers.presentation.controller;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.webmvc.test.autoconfigure.WebMvcTest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.test.web.servlet.MockMvc;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;
import tr.tayers.application.service.SettlementService;
import tr.tayers.domain.model.FireHistoryPolicy;
import tr.tayers.domain.model.FirmsSeries;
import tr.tayers.testing.FakeRepositories;

@WebMvcTest(SettlementController.class)
@Import({
    SettlementService.class, FakeRepositories.Provinces.class, FakeRepositories.Settlements.class,
    FakeRepositories.SettlementContexts.class, FakeRepositories.FireHistory.class
})
class SettlementControllerTest {

    private static final String MESUDIYE = "/api/v1/settlements/mugla/datca/mesudiye";

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private JsonMapper json;

    /** Arayüzün şeması bu alanlara bağlıdır; eklenen ya da çıkan alan orada da değişmelidir. */
    @Test
    void pageHasExactlyTheAgreedFields() throws Exception {
        JsonNode page = json.readTree(mockMvc.perform(get(MESUDIYE))
                .andExpect(status().isOk())
                .andExpect(header().string("Cache-Control", "max-age=300"))
                .andReturn().getResponse().getContentAsString(StandardCharsets.UTF_8));

        assertThat(page.propertyNames()).containsExactlyInAnyOrder(
                "settlement", "status", "access", "fire", "nearbyFires", "standing", "nearby");
        assertThat(page.path("settlement").propertyNames()).containsExactlyInAnyOrder(
                "id", "name", "kind", "slug", "provinceName", "provinceSlug", "districtName", "districtSlug",
                "approximateMatch", "population", "households", "lon", "lat", "footprint");
        assertThat(page.path("access").propertyNames()).containsExactlyInAnyOrder(
                "nodeDisjointExits", "edgeDisjointExits", "covaRequiredExits", "covaDeficit", "exits",
                "criticalNodes", "criticalEdges", "computedAt", "locationDoubt", "roadsUnmapped");
        assertThat(page.at("/access/exits/0").propertyNames()).containsExactlyInAnyOrder(
                "number", "lengthM", "forestRatio", "trackRatio", "bearingDeg", "passesBy", "endsNear",
                "sharedLengthM", "sharedWith", "gapM", "geometry", "trackGeometry");
        assertThat(page.path("fire").propertyNames()).containsExactlyInAnyOrder(
                "forestRatio1km", "forestNearEdge", "forestContact", "exitForestRatio", "fires10yCount",
                "historyStart", "historyCutoff", "riskScore", "riskClass", "riskBreakdown", "computedAt");
        assertThat(page.at("/fire/riskBreakdown").propertyNames()).containsExactlyInAnyOrder(
                "exits", "exitForest", "capacity", "surroundings", "history");
        assertThat(page.path("standing").propertyNames()).containsExactlyInAnyOrder(
                "provinceRank", "provinceTotal", "districtRank", "districtTotal", "binPoints", "distribution");
        assertThat(page.at("/nearby/0").propertyNames()).containsExactlyInAnyOrder(
                "settlement", "provinceSlug", "distanceM");
    }

    @Test
    void geometriesAreObjectsAndDatesAreIsoText() throws Exception {
        mockMvc.perform(get(MESUDIYE))
                .andExpect(jsonPath("$.settlement.footprint.type").value("MultiPolygon"))
                .andExpect(jsonPath("$.settlement.approximateMatch").value(true))
                .andExpect(jsonPath("$.access.exits[0].geometry.type").value("LineString"))
                .andExpect(jsonPath("$.access.criticalNodes.type").value("MultiPoint"))
                .andExpect(jsonPath("$.access.criticalEdges").isEmpty())
                .andExpect(jsonPath("$.access.computedAt").value("2026-10-31T06:00:00Z"))
                .andExpect(jsonPath("$.access.roadsUnmapped").value(true))
                .andExpect(jsonPath("$.fire.historyStart").value("2016-10-31"))
                .andExpect(jsonPath("$.nearbyFires.type").value("FeatureCollection"));
    }

    @Test
    void settlementWithoutResultsHasNullSections() throws Exception {
        mockMvc.perform(get("/api/v1/settlements/mugla/mentese/ikizce-3"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("NOT_COMPUTED"))
                .andExpect(jsonPath("$.access").isEmpty())
                .andExpect(jsonPath("$.fire").isEmpty())
                .andExpect(jsonPath("$.nearbyFires").isEmpty())
                .andExpect(jsonPath("$.standing").isEmpty());
    }

    @Test
    void surroundingsEmbedTheRoads() throws Exception {
        mockMvc.perform(get(MESUDIYE + "/surroundings"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.area.west").value(27.4))
                .andExpect(jsonPath("$.settlements.length()").value(2))
                .andExpect(jsonPath("$.roads.type").value("FeatureCollection"));
    }

    @Test
    void unknownSettlementIsNotFound() throws Exception {
        mockMvc.perform(get("/api/v1/settlements/mugla/datca/yok"))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.detail").value("Datça ilçesinde yerleşim bulunamadı: yok"));
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class PolicyConfiguration {

        @Bean
        FireHistoryPolicy fireHistoryPolicy() {
            return new FireHistoryPolicy(5000, 10, new FirmsSeries(List.of("VIIRS_SNPP_SP"), Map.of()));
        }
    }
}
