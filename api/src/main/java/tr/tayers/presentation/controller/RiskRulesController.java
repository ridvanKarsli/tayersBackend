package tr.tayers.presentation.controller;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import tr.tayers.application.dto.RawJson;
import tr.tayers.application.service.RiskRulesService;
import tr.tayers.presentation.ApiPaths;

@RestController
public class RiskRulesController {

    private final RiskRulesService riskRulesService;

    public RiskRulesController(RiskRulesService riskRulesService) {
        this.riskRulesService = riskRulesService;
    }

    @GetMapping(ApiPaths.RISK_RULES)
    public ResponseEntity<RawJson> getRules() {
        return CachedResponse.of(riskRulesService.getRules());
    }
}
