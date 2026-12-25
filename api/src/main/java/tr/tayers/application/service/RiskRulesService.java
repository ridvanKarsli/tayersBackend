package tr.tayers.application.service;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tr.tayers.application.dto.RawJson;
import tr.tayers.application.exception.ResourceNotFoundException;
import tr.tayers.domain.repository.RiskRulesRepository;

@Service
@Transactional(readOnly = true)
public class RiskRulesService {

    private final RiskRulesRepository riskRulesRepository;

    public RiskRulesService(RiskRulesRepository riskRulesRepository) {
        this.riskRulesRepository = riskRulesRepository;
    }

    /** @throws ResourceNotFoundException hiç hesap yapılmadıysa */
    public RawJson getRules() {
        return riskRulesRepository.findLatest()
                .map(rules -> new RawJson(rules.json()))
                .orElseThrow(() -> new ResourceNotFoundException("Risk puanları henüz hesaplanmadı."));
    }
}
