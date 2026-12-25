package tr.tayers.application.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.Optional;
import org.junit.jupiter.api.Test;
import tr.tayers.application.dto.RawJson;
import tr.tayers.application.exception.ResourceNotFoundException;
import tr.tayers.domain.model.RiskRules;

class RiskRulesServiceTest {

    @Test
    void passesTheRulesOnUntouched() {
        RiskRulesService service = new RiskRulesService(() -> Optional.of(new RiskRules("{\"yeniKural\": 1}")));

        assertThat(service.getRules()).isEqualTo(new RawJson("{\"yeniKural\": 1}"));
    }

    @Test
    void thereAreNoRulesBeforeTheFirstComputation() {
        RiskRulesService service = new RiskRulesService(Optional::empty);

        assertThatThrownBy(service::getRules)
                .isInstanceOf(ResourceNotFoundException.class)
                .hasMessage("Risk puanları henüz hesaplanmadı.");
    }
}
