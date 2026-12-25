package tr.tayers.application.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.assertj.core.api.Assertions.tuple;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import tr.tayers.application.dto.BoundsDto;
import tr.tayers.application.dto.NearbySettlementDto;
import tr.tayers.application.dto.RawJson;
import tr.tayers.application.dto.SettlementDetailDto;
import tr.tayers.application.dto.SettlementSurroundingsDto;
import tr.tayers.application.exception.ResourceNotFoundException;
import tr.tayers.domain.model.FireHistoryPolicy;
import tr.tayers.domain.model.FirmsSeries;
import tr.tayers.testing.FakeRepositories;

class SettlementServiceTest {

    private final FakeRepositories.Settlements settlements = new FakeRepositories.Settlements();
    private final FakeRepositories.SettlementContexts contexts = new FakeRepositories.SettlementContexts();
    private final FakeRepositories.FireHistory history = new FakeRepositories.FireHistory();
    private final SettlementService service = new SettlementService(
            new FakeRepositories.Provinces(),
            settlements,
            contexts,
            history,
            new FireHistoryPolicy(5000, 10, new FirmsSeries(List.of("MODIS_SP"), Map.of())));

    @Test
    void resolvesTheAddressAndReturnsAllResults() {
        SettlementDetailDto page = service.getSettlement("mugla", "datca", "mesudiye");

        assertThat(page.status()).isEqualTo("SCORED");
        assertThat(page.settlement().provinceSlug()).isEqualTo("mugla");
        assertThat(page.settlement().districtSlug()).isEqualTo("datca");
        assertThat(page.settlement().approximateMatch()).isTrue();
        assertThat(page.access().nodeDisjointExits()).isEqualTo(1);
        assertThat(page.access().exits()).singleElement().satisfies(exit -> {
            assertThat(exit.passesBy()).containsExactly("İskele");
            assertThat(exit.endsNear()).isEqualTo("Yaka");
            assertThat(exit.geometry()).isEqualTo(RawJson.of(FakeRepositories.LINE));
        });
        assertThat(page.fire().riskBreakdown().exitForest()).isEqualTo(22.5);
        assertThat(page.standing().distribution()).hasSize(20);
    }

    @Test
    void shownFiresAreTheOnesCountedInTheScore() {
        SettlementDetailDto page = service.getSettlement("mugla", "datca", "mesudiye");

        assertThat(page.nearbyFires()).isEqualTo(RawJson.of(FakeRepositories.FEATURES));
        assertThat(page.fire().historyStart()).hasToString("2016-10-31");
        assertThat(history.requests).containsExactly("1:5000.0:2016-10-31:2026-10-31:[MODIS_SP]");
    }

    @Test
    void nearbySettlementsCarryTheirOwnAddresses() {
        assertThat(service.getSettlement("mugla", "datca", "mesudiye").nearby())
                .extracting(NearbySettlementDto::provinceSlug, near -> near.settlement().districtSlug(),
                        near -> near.settlement().slug(), NearbySettlementDto::distanceM)
                .containsExactly(
                        tuple("mugla", "mentese", "ikizce-3", 1200.0),
                        tuple("aydin", "cine", "kabalar", 4300.5));
    }

    @Test
    void settlementWithoutResultsHasEmptySectionsAndAsksNoFireHistory() {
        SettlementDetailDto page = service.getSettlement("mugla", "mentese", "yerlesim-26178");

        assertThat(page.status()).isEqualTo("NOT_COMPUTED");
        assertThat(page.settlement().slug()).isEqualTo("yerlesim-26178");
        assertThat(page.access()).isNull();
        assertThat(page.fire()).isNull();
        assertThat(page.nearbyFires()).isNull();
        assertThat(page.standing()).isNull();
        assertThat(history.requests).isEmpty();
    }

    @Test
    void surroundingsShowVillageScaleRoads() {
        SettlementSurroundingsDto around = service.getSurroundings("mugla", "datca", "mesudiye");

        assertThat(around.area()).isEqualTo(new BoundsDto(27.4, 36.6, 27.8, 36.8));
        assertThat(around.settlements()).hasSize(2);
        assertThat(around.roads()).isEqualTo(RawJson.of(FakeRepositories.FEATURES));
        assertThat(contexts.roadRequests)
                .containsExactly("1:motorway,trunk,primary,secondary,tertiary,unclassified");
    }

    @Test
    void unknownAddressesExplainWhatWasNotFound() {
        assertThatThrownBy(() -> service.getSettlement("mugla", "bodrum", "x"))
                .isInstanceOf(ResourceNotFoundException.class)
                .hasMessage("Muğla ilinde ilçe bulunamadı: bodrum");
        // Aynı adı taşıyan iki yer varsa yalın ad hiçbirine gitmez.
        assertThatThrownBy(() -> service.getSettlement("mugla", "mentese", "ikizce"))
                .isInstanceOf(ResourceNotFoundException.class)
                .hasMessage("Menteşe ilçesinde yerleşim bulunamadı: ikizce");
        assertThatThrownBy(() -> service.getSurroundings("mugla", "datca", "Mesudiye"))
                .isInstanceOf(ResourceNotFoundException.class);
    }
}
