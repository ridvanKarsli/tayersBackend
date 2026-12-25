package tr.tayers.application.dto;

import tr.tayers.domain.model.GeoJson;

/** Yanıta metin olarak değil, JSON nesnesi olarak gömülen hazır JSON. */
public record RawJson(String text) {

    /** @param geoJson {@code null} olabilir */
    public static RawJson of(GeoJson geoJson) {
        return geoJson == null ? null : new RawJson(geoJson.json());
    }
}
