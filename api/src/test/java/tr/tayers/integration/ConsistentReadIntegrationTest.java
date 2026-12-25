package tr.tayers.integration;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.Mockito.doAnswer;

import java.util.concurrent.CompletableFuture;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.test.context.bean.override.mockito.MockitoSpyBean;
import org.springframework.test.context.jdbc.Sql;
import tr.tayers.application.dto.SettlementDetailDto;
import tr.tayers.application.service.SettlementService;
import tr.tayers.domain.repository.SettlementRepository;

@IntegrationTest
@Sql("/integration/sample.sql")
@Sql(scripts = "/integration/cleanup.sql", executionPhase = Sql.ExecutionPhase.AFTER_TEST_METHOD)
class ConsistentReadIntegrationTest {

    @MockitoSpyBean
    private SettlementRepository settlements;

    @Autowired
    private SettlementService service;

    @Autowired
    private JdbcClient jdbc;

    @Test
    void pageReadWhileResultsAreReplacedShowsOnlyTheOldOnes() {
        doAnswer(invocation -> {
            Object profile = invocation.callRealMethod();
            // Motor, sayfanın sorguları arasında ilin sonuçlarını siler.
            CompletableFuture.runAsync(() -> jdbc.sql("DELETE FROM fire_exposure").update()).join();
            return profile;
        }).when(settlements).findProfile(anyLong());

        SettlementDetailDto page = service.getSettlement("mugla", "datca", "mesudiye");

        assertThat(page.status()).isEqualTo("SCORED");
        assertThat(page.standing()).isNotNull();
        assertThat(page.nearby().get(1).settlement().status()).isEqualTo("SCORED");
        assertThat(service.getSettlement("mugla", "datca", "mesudiye").status()).isEqualTo("NOT_COMPUTED");
    }
}
