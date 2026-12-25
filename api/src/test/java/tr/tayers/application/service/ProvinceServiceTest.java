package tr.tayers.application.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.assertj.core.api.Assertions.tuple;

import org.junit.jupiter.api.Test;
import tr.tayers.application.dto.NeighborProvinceDto;
import tr.tayers.application.dto.ProvinceDto;
import tr.tayers.application.dto.ProvinceMapDto;
import tr.tayers.application.dto.RawJson;
import tr.tayers.application.dto.SettlementMarkerDto;
import tr.tayers.application.exception.ResourceNotFoundException;
import tr.tayers.testing.FakeRepositories;

class ProvinceServiceTest {

    private static final RawJson AREA = RawJson.of(FakeRepositories.AREA);

    private final FakeRepositories.Provinces provinces = new FakeRepositories.Provinces();
    private final ProvinceService service = new ProvinceService(provinces, new FakeRepositories.Settlements());

    @Test
    void listsProvincesWithSlugsAndBounds() {
        assertThat(service.listProvinces()).extracting(ProvinceDto::slug).containsExactly("aydin", "mugla");
        assertThat(service.listProvinces().getLast()).satisfies(mugla -> {
            assertThat(mugla.settlementCount()).isEqualTo(4);
            assertThat(mugla.bounds().west()).isEqualTo(27.2);
        });
    }

    @Test
    void overviewCarriesCountsAndBoundary() {
        assertThat(service.getOverview()).singleElement().satisfies(mugla -> {
            assertThat(mugla.slug()).isEqualTo("mugla");
            assertThat(mugla.hamletCount()).isEqualTo(1);
            assertThat(mugla.singleExitNearForest()).isEqualTo(1);
            assertThat(mugla.notEvaluated()).isEqualTo(2);
            assertThat(mugla.risk().veryHigh()).isEqualTo(1);
            assertThat(mugla.peopleAtHighRisk()).isEqualTo(991);
            assertThat(mugla.boundary()).isEqualTo(AREA);
        });
    }

    @Test
    void mapGivesEverySettlementAUniqueAddressWithinItsDistrict() {
        ProvinceMapDto map = service.getMap("mugla");

        assertThat(map.province().name()).isEqualTo("Muğla");
        assertThat(map.updatedAt()).isEqualTo(FakeRepositories.COMPUTED_AT);
        assertThat(map.boundary()).isEqualTo(AREA);
        assertThat(map.districts()).extracting(district -> district.slug()).containsExactly("datca", "mentese");
        assertThat(map.settlements())
                .extracting(SettlementMarkerDto::districtSlug, SettlementMarkerDto::slug, SettlementMarkerDto::status)
                .containsExactly(
                        tuple("datca", "mesudiye", "SCORED"),
                        tuple("mentese", "ikizce-2", "NOT_COMPUTED"),
                        tuple("mentese", "ikizce-3", "NOT_COMPUTED"),
                        tuple("mentese", "yerlesim-26178", "NOT_COMPUTED"));
    }

    @Test
    void neverComputedProvinceHasNoUpdateTime() {
        assertThat(service.getMap("aydin").updatedAt()).isNull();
    }

    @Test
    void neighborsCarrySlugAndBoundary() {
        assertThat(service.getNeighbors("mugla"))
                .extracting(NeighborProvinceDto::slug, NeighborProvinceDto::boundary)
                .containsExactly(tuple("aydin", AREA));
    }

    @Test
    void roadsAskOnlyForMainRoadClasses() {
        assertThat(service.getMainRoads("mugla")).isEqualTo(RawJson.of(FakeRepositories.FEATURES));
        assertThat(provinces.roadRequests).containsExactly("Muğla:motorway,trunk,primary,secondary,tertiary");
    }

    @Test
    void unknownOrMalformedProvinceIsNotFound() {
        assertThatThrownBy(() -> service.getMap("denizli"))
                .isInstanceOf(ResourceNotFoundException.class)
                .hasMessage("İl bulunamadı: denizli");
        assertThatThrownBy(() -> service.getMainRoads("Muğla")).isInstanceOf(ResourceNotFoundException.class);
        assertThatThrownBy(() -> service.getNeighbors("mug la")).isInstanceOf(ResourceNotFoundException.class);
    }
}
