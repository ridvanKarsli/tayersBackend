package tr.tayers.integration;

import static org.assertj.core.api.Assertions.assertThat;
import static org.hamcrest.Matchers.contains;
import static org.hamcrest.Matchers.empty;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.test.context.jdbc.Sql;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.ResultActions;
import tr.tayers.domain.model.Slug;

@IntegrationTest
@Sql("/integration/sample.sql")
@Sql(scripts = "/integration/cleanup.sql", executionPhase = Sql.ExecutionPhase.AFTER_TEST_METHOD)
class PlaceSearchIntegrationTest {

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private JdbcClient jdbc;

    @Test
    void theNameItselfThenItsBeginningThenAWordThenAnyPart() throws Exception {
        addToDatca("Kuruyaka", 9000);
        addToDatca("Eski Yaka", 7000);
        addToDatca("Yakacık", 100);
        addToDatca("Yakaköy", 5000);

        search("yaka").andExpect(jsonPath("$[*].name",
                contains("Yaka", "Yakaköy", "Yakacık", "Eski Yaka", "Kuruyaka")));
    }

    @Test
    void provinceComesBeforeDistrictAndDistrictBeforeSettlement() throws Exception {
        addToDatca("Muğla", 50);
        addToDatca("Datça", 80);

        search("MUGLA").andExpect(jsonPath("$[*].kind", contains("PROVINCE", "SETTLEMENT")));
        search("datça").andExpect(jsonPath("$[*].kind", contains("DISTRICT", "SETTLEMENT")));
    }

    @ParameterizedTest
    @ValueSource(strings = {"Datça, Mesudiye", "mesudiye datca", "MESUDİYE muğla", "mesud dat mug"})
    void districtAndProvinceNamesNarrowTheSearch(String text) throws Exception {
        search(text)
                .andExpect(jsonPath("$[*].slug", contains("mesudiye")))
                .andExpect(jsonPath("$[0].districtSlug").value("datca"))
                .andExpect(jsonPath("$[0].population").value(991))
                .andExpect(jsonPath("$[0].riskClass").value("Yüksek"));
    }

    @ParameterizedTest
    @ValueSource(strings = {"mesudiye çine", "olmayan", "m", "%%", "hakkari"})
    void placesThatDoNotMatchOrHaveNoDataAreNotListed(String text) throws Exception {
        search(text).andExpect(jsonPath("$", empty()));
    }

    @Test
    void resultsAreLimited() throws Exception {
        mockMvc.perform(get("/api/v1/places").param("q", "a").param("limit", "1"))
                .andExpect(jsonPath("$", empty()));
        mockMvc.perform(get("/api/v1/places").param("q", "ka").param("limit", "1"))
                .andExpect(jsonPath("$.length()").value(1));
    }

    /** Aranan metni {@link Slug}, veritabanındaki adı {@code search_key} sadeleştirir. */
    @ParameterizedTest
    @ValueSource(strings = {
        "Yeniköy (Yerkesik)", "İKİZCE", "Kâzım Karabekir", "Hacı-Ömer'ler", "  Eski   Datça ", "Çığlı Ğüşöç", "شملوان"
    })
    void databaseSimplifiesNamesLikeTheApi(String name) {
        String key = jdbc.sql("SELECT search_key(:name)").param("name", name).query(String.class).single();

        assertThat(key).isEqualTo(Slug.tryOf(name).map(slug -> slug.value().replace('-', ' ')).orElse(""));
    }

    private ResultActions search(String text) throws Exception {
        return mockMvc.perform(get("/api/v1/places").param("q", text)).andExpect(status().isOk());
    }

    private void addToDatca(String name, int population) {
        jdbc.sql("""
                INSERT INTO settlements (name, province_id, district_id, tuik_kind, tuik_code, match_status, is_rural,
                                         point, pop_registered)
                SELECT :name, d.parent_id, d.id, 'mahalle', :population::text, 'exact', TRUE, d.label_point,
                       :population
                  FROM admin_areas d WHERE d.name = 'Datça'
                """).param("name", name).param("population", population).update();
    }
}
