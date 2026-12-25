package tr.tayers.infrastructure.persistence;

import java.util.Optional;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Repository;
import tr.tayers.domain.model.RiskRules;
import tr.tayers.domain.repository.RiskRulesRepository;

@Repository
public class JdbcRiskRulesRepository implements RiskRulesRepository {

    private static final String LATEST_SQL = """
            SELECT rules::text
              FROM risk_rules
             WHERE config_version = (SELECT config_version FROM fire_exposure ORDER BY computed_at DESC LIMIT 1)
            """;

    private final JdbcClient jdbcClient;

    public JdbcRiskRulesRepository(JdbcClient jdbcClient) {
        this.jdbcClient = jdbcClient;
    }

    @Override
    public Optional<RiskRules> findLatest() {
        return jdbcClient.sql(LATEST_SQL).query(String.class).optional().map(RiskRules::new);
    }
}
