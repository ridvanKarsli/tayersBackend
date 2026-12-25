package tr.tayers.presentation.controller;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.Optional;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.webmvc.test.autoconfigure.WebMvcTest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.test.json.JsonCompareMode;
import org.springframework.test.web.servlet.MockMvc;
import tr.tayers.application.service.RiskRulesService;
import tr.tayers.domain.model.RiskRules;
import tr.tayers.domain.repository.RiskRulesRepository;

@WebMvcTest(RiskRulesController.class)
@Import(RiskRulesService.class)
class RiskRulesControllerTest {

    private static final String RULES = "{\"classes\":[{\"name\":\"Düşük\",\"min\":0,\"max\":20}],\"historyMax\":5}";

    private static final AtomicReference<RiskRules> STORED = new AtomicReference<>();

    @Autowired
    private MockMvc mockMvc;

    @Test
    void returnsTheStoredObjectItself() throws Exception {
        STORED.set(new RiskRules(RULES));

        mockMvc.perform(get("/api/v1/risk-rules"))
                .andExpect(status().isOk())
                .andExpect(header().string("Cache-Control", "max-age=300"))
                .andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_JSON))
                .andExpect(content().json(RULES, JsonCompareMode.STRICT));
    }

    @Test
    void isNotFoundBeforeTheFirstComputation() throws Exception {
        STORED.set(null);

        mockMvc.perform(get("/api/v1/risk-rules")).andExpect(status().isNotFound());
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class StoredRules {

        @Bean
        RiskRulesRepository riskRulesRepository() {
            return () -> Optional.ofNullable(STORED.get());
        }
    }
}
