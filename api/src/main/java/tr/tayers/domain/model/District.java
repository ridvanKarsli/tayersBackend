package tr.tayers.domain.model;

import java.util.Objects;

/**
 * @param boundary   harita için sadeleştirilmiş sınır
 * @param labelPoint adın yazılacağı yer: sınırın en geniş yerinin ortası
 */
public record District(String name, GeoJson boundary, Coordinate labelPoint) {

    public District {
        Objects.requireNonNull(name, "name");
        Objects.requireNonNull(boundary, "boundary");
        Objects.requireNonNull(labelPoint, "labelPoint");
    }

    public Slug slug() {
        return Slug.of(name);
    }
}
