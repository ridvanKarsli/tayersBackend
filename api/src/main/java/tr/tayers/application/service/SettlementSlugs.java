package tr.tayers.application.service;

import java.util.HashMap;
import java.util.Map;
import tr.tayers.domain.model.Slug;
import tr.tayers.domain.model.SlugIndex;
import tr.tayers.domain.repository.SettlementRepository;

/** Farklı ilçelerdeki yerleşimlerin adres adları. İstek başına kurulur; her ilçenin dizini bir kez okunur. */
final class SettlementSlugs {

    private final SettlementRepository settlements;
    private final Map<District, SlugIndex> indexes = new HashMap<>();

    SettlementSlugs(SettlementRepository settlements) {
        this.settlements = settlements;
    }

    Slug of(String province, String district, long settlementId) {
        return indexes
                .computeIfAbsent(
                        new District(province, district),
                        key -> SlugIndex.of(settlements.findNamesInDistrict(key.province(), key.name())))
                .slugOf(settlementId);
    }

    private record District(String province, String name) {
    }
}
