package tr.tayers.domain.model;

import java.util.Objects;

/**
 * Yerleşimleri yüklenmiş bir il.
 *
 * @param bounds yerleşimlerin kapladığı kutu; harita bununla açılır
 */
public record Province(String name, int settlementCount, Bounds bounds) {

    public Province {
        Objects.requireNonNull(name, "name");
        Objects.requireNonNull(bounds, "bounds");
        if (settlementCount < 0) {
            throw new IllegalArgumentException("Yerleşim sayısı negatif olamaz.");
        }
    }

    public Slug slug() {
        return Slug.of(name);
    }
}
