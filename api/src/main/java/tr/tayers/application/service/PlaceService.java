package tr.tayers.application.service;

import java.util.List;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;
import tr.tayers.application.dto.PlaceDto;
import tr.tayers.domain.model.Place;
import tr.tayers.domain.model.PlaceKind;
import tr.tayers.domain.model.PlaceQuery;
import tr.tayers.domain.model.Slug;
import tr.tayers.domain.repository.PlaceRepository;
import tr.tayers.domain.repository.SettlementRepository;

@Service
@Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
public class PlaceService {

    static final int MAX_RESULTS = 20;

    private final PlaceRepository placeRepository;
    private final SettlementRepository settlementRepository;

    public PlaceService(PlaceRepository placeRepository, SettlementRepository settlementRepository) {
        this.placeRepository = placeRepository;
        this.settlementRepository = settlementRepository;
    }

    /**
     * Adı aranan metne uyan iller, ilçeler ve yerleşimler; en iyi eşleşen başta. Aranamayacak kadar kısa metin
     * boş liste verir.
     *
     * @param limit {@link #MAX_RESULTS} ile sınırlanır
     */
    public List<PlaceDto> search(String text, int limit) {
        int size = Math.clamp(limit, 1, MAX_RESULTS);
        SettlementSlugs slugs = new SettlementSlugs(settlementRepository);
        return PlaceQuery.parse(text)
                .map(query -> placeRepository.search(query, size))
                .orElse(List.of())
                .stream()
                .map(place -> PlaceDto.from(place, slugOf(place, slugs)))
                .toList();
    }

    private static Slug slugOf(Place place, SettlementSlugs slugs) {
        return place.kind() == PlaceKind.SETTLEMENT
                ? slugs.of(place.provinceName(), place.districtName(), place.id())
                : Slug.of(place.name());
    }
}
