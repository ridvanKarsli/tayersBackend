package tr.tayers.domain.repository;

import java.util.Optional;
import tr.tayers.domain.model.RiskRules;

public interface RiskRulesRepository {

    /** Son hesapta kullanılan kurallar; hiç hesap yapılmadıysa boş. */
    Optional<RiskRules> findLatest();
}
