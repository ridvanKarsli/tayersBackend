package tr.tayers.application.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.tuple;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import tr.tayers.application.dto.PlaceDto;
import tr.tayers.domain.model.Place;
import tr.tayers.domain.model.PlaceKind;
import tr.tayers.testing.FakeRepositories;

class PlaceServiceTest {

    private final FakeRepositories.Places places = new FakeRepositories.Places();
    private final FakeRepositories.Settlements settlements = new FakeRepositories.Settlements();
    private final PlaceService service = new PlaceService(places, settlements);

    @Test
    void everyKindOfPlaceCarriesItsFullAddress() {
        places.results.addAll(List.of(
                new Place(PlaceKind.PROVINCE, 100, "Muğla", "Muğla", null, null, null),
                new Place(PlaceKind.DISTRICT, 200, "Menteşe", "Muğla", "Menteşe", null, null),
                new Place(PlaceKind.SETTLEMENT, 1, "Mesudiye", "Muğla", "Datça", 991, "Çok yüksek")));

        assertThat(service.search("m-u", 10))
                .extracting(PlaceDto::kind, PlaceDto::provinceSlug, PlaceDto::districtSlug, PlaceDto::slug,
                        PlaceDto::population, PlaceDto::riskClass)
                .containsExactly(
                        tuple("PROVINCE", "mugla", null, "mugla", null, null),
                        tuple("DISTRICT", "mugla", "mentese", "mentese", null, null),
                        tuple("SETTLEMENT", "mugla", "datca", "mesudiye", 991, "Çok yüksek"));
        assertThat(places.requests).containsExactly("m u:10");
    }

    @Test
    void addressesMatchTheMapEvenForSharedAndNonLatinNames() {
        places.results.addAll(List.of(
                new Place(PlaceKind.SETTLEMENT, 2, "İkizce", "Muğla", "Menteşe", null, null),
                new Place(PlaceKind.SETTLEMENT, 3, "İkizce", "Muğla", "Menteşe", null, null),
                new Place(PlaceKind.SETTLEMENT, 26178, "شملوان", "Muğla", "Menteşe", null, null)));

        assertThat(service.search("mentese", 10)).extracting(PlaceDto::slug)
                .containsExactly("ikizce-2", "ikizce-3", "yerlesim-26178");
        // Aynı ilçenin adları bir kez okunur.
        assertThat(settlements.nameRequests).containsExactly("Muğla/Menteşe");
    }

    @ParameterizedTest
    @CsvSource({"-5, 1", "0, 1", "7, 7", "20, 20", "1000000, 20"})
    void limitStaysBetweenOneAndTwenty(int requested, int used) {
        service.search("yaka", requested);

        assertThat(places.requests).containsExactly("yaka:" + used);
    }

    @Test
    void tooShortTextFindsNothingWithoutAskingTheDatabase() {
        assertThat(service.search("m", 10)).isEmpty();
        assertThat(places.requests).isEmpty();
    }
}
