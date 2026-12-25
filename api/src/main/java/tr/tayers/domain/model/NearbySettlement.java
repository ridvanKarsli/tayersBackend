package tr.tayers.domain.model;

import java.util.Objects;

/**
 * @param provinceName komşu il olabilir
 * @param distanceM    kuş uçuşu uzaklık
 */
public record NearbySettlement(SettlementMarker marker, String provinceName, double distanceM) {

    public NearbySettlement {
        Objects.requireNonNull(marker, "marker");
        Objects.requireNonNull(provinceName, "provinceName");
        if (distanceM < 0) {
            throw new IllegalArgumentException("Uzaklık negatif olamaz.");
        }
    }
}
