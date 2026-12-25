package tr.tayers.application.dto;

/**
 * @param provinceSlug komşu il olabilir
 * @param distanceM    kuş uçuşu uzaklık
 */
public record NearbySettlementDto(SettlementMarkerDto settlement, String provinceSlug, double distanceM) {
}
