package tr.tayers.application.dto;

import tr.tayers.domain.model.SettlementMarker;
import tr.tayers.domain.model.Slug;

/**
 * @param kind   {@code VILLAGE}, {@code NEIGHBORHOOD} ya da {@code HAMLET} (nüfus kaydı yok)
 * @param slug   ilçe içinde tekil adres adı
 * @param status {@code SCORED}, {@code NO_FOREST_CONTACT}, {@code NOT_EVALUATED} ya da {@code NOT_COMPUTED}
 */
public record SettlementMarkerDto(
        long id,
        String name,
        String kind,
        String slug,
        String districtName,
        String districtSlug,
        double lon,
        double lat,
        Integer population,
        Integer nodeDisjointExits,
        Double riskScore,
        String riskClass,
        String status) {

    public static SettlementMarkerDto from(SettlementMarker marker, Slug slug) {
        return new SettlementMarkerDto(
                marker.id(),
                marker.name(),
                marker.kind().name(),
                slug.value(),
                marker.districtName(),
                Slug.of(marker.districtName()).value(),
                marker.location().lon(),
                marker.location().lat(),
                marker.population(),
                marker.nodeDisjointExits(),
                marker.riskScore(),
                marker.riskClass(),
                marker.status().name());
    }
}
