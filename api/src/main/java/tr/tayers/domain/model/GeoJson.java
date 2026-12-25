package tr.tayers.domain.model;

import java.util.Objects;

/** Veritabanının ürettiği GeoJSON metni. Geometri burada yorumlanmaz, hesabı PostGIS yapar. */
public record GeoJson(String json) {

    public GeoJson {
        Objects.requireNonNull(json, "json");
        String trimmed = json.strip();
        if (!trimmed.startsWith("{") || !trimmed.endsWith("}")) {
            throw new IllegalArgumentException("GeoJSON bir JSON nesnesi olmalı.");
        }
    }
}
