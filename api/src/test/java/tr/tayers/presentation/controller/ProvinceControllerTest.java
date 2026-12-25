package tr.tayers.presentation.controller;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.webmvc.test.autoconfigure.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import tr.tayers.application.service.ProvinceService;
import tr.tayers.testing.FakeRepositories;

@WebMvcTest(ProvinceController.class)
@Import({ProvinceService.class, FakeRepositories.Provinces.class, FakeRepositories.Settlements.class})
class ProvinceControllerTest {

    @Autowired
    private MockMvc mockMvc;

    @Test
    void listsProvinces() throws Exception {
        mockMvc.perform(get("/api/v1/provinces"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$[1].slug").value("mugla"))
                .andExpect(jsonPath("$[1].bounds.north").value(37.5));
    }

    @Test
    void overviewEmbedsBoundariesAsGeoJsonObjects() throws Exception {
        mockMvc.perform(get("/api/v1/provinces/overview"))
                .andExpect(status().isOk())
                .andExpect(header().string("Cache-Control", "max-age=300"))
                .andExpect(jsonPath("$[0].slug").value("mugla"))
                .andExpect(jsonPath("$[0].risk.veryHigh").value(1))
                .andExpect(jsonPath("$[0].labelPoint.lon").value(27.57))
                .andExpect(jsonPath("$[0].boundary.type").value("MultiPolygon"));
    }

    @Test
    void mapEmbedsProvinceAndDistrictBoundaries() throws Exception {
        mockMvc.perform(get("/api/v1/provinces/mugla/map"))
                .andExpect(status().isOk())
                .andExpect(header().string("Cache-Control", "max-age=300"))
                .andExpect(jsonPath("$.province.name").value("Muğla"))
                .andExpect(jsonPath("$.updatedAt").value("2026-10-31T06:00:00Z"))
                .andExpect(jsonPath("$.boundary.type").value("MultiPolygon"))
                .andExpect(jsonPath("$.districts[0].boundary.type").value("MultiPolygon"))
                .andExpect(jsonPath("$.settlements[0].slug").value("mesudiye"))
                .andExpect(jsonPath("$.settlements[0].riskClass").value("Çok yüksek"));
    }

    @Test
    void neighborsEmbedTheirBoundaries() throws Exception {
        mockMvc.perform(get("/api/v1/provinces/mugla/neighbors"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.length()").value(1))
                .andExpect(jsonPath("$[0].slug").value("aydin"))
                .andExpect(jsonPath("$[0].boundary.type").value("MultiPolygon"));
    }

    @Test
    void roadsAreServedAsGeoJson() throws Exception {
        mockMvc.perform(get("/api/v1/provinces/mugla/roads"))
                .andExpect(status().isOk())
                .andExpect(header().string("Cache-Control", "max-age=300"))
                .andExpect(content().contentTypeCompatibleWith("application/geo+json"))
                .andExpect(content().json("{\"type\":\"FeatureCollection\",\"features\":[]}"));
    }

    @Test
    void unknownProvinceIsATurkishNotFoundProblem() throws Exception {
        mockMvc.perform(get("/api/v1/provinces/denizli/map"))
                .andExpect(status().isNotFound())
                .andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_PROBLEM_JSON))
                .andExpect(jsonPath("$.title").value("Bulunamadı"))
                .andExpect(jsonPath("$.detail").value("İl bulunamadı: denizli"));
    }
}
