package tr.tayers.presentation.controller;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.webmvc.test.autoconfigure.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.web.servlet.MockMvc;
import tr.tayers.application.service.PlaceService;
import tr.tayers.domain.model.Place;
import tr.tayers.domain.model.PlaceKind;
import tr.tayers.testing.FakeRepositories;

@WebMvcTest(PlaceController.class)
@Import({PlaceService.class, FakeRepositories.Places.class, FakeRepositories.Settlements.class})
class PlaceControllerTest {

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private FakeRepositories.Places places;

    @BeforeEach
    void findMugla() {
        places.requests.clear();
        places.results.clear();
        places.results.add(new Place(PlaceKind.PROVINCE, 1, "Muğla", "Muğla", null, null, null));
    }

    @Test
    void searchesWithTheDefaultLimit() throws Exception {
        mockMvc.perform(get("/api/v1/places").param("q", "Muğla"))
                .andExpect(status().isOk())
                .andExpect(header().string("Cache-Control", "max-age=300"))
                .andExpect(jsonPath("$[0].kind").value("PROVINCE"))
                .andExpect(jsonPath("$[0].slug").value("mugla"))
                .andExpect(jsonPath("$[0].districtSlug").isEmpty());

        assertThat(places.requests).containsExactly("mugla:10");
    }

    @Test
    void tooShortTextIsAnEmptyList() throws Exception {
        mockMvc.perform(get("/api/v1/places").param("q", "m"))
                .andExpect(status().isOk())
                .andExpect(content().json("[]"));
    }

    @Test
    void missingTextOrMalformedLimitIsABadRequest() throws Exception {
        mockMvc.perform(get("/api/v1/places")).andExpect(status().isBadRequest());
        mockMvc.perform(get("/api/v1/places").param("q", "yaka").param("limit", "çok"))
                .andExpect(status().isBadRequest());
    }
}
