package tr.tayers.domain.model;

import java.util.Objects;

/**
 * @param approximateMatch nüfus kaydı bu yerle yaklaşık eşleşti; nüfus benzer adlı başka bir yerin olabilir
 * @param population       kayıtlı nüfus; bilinmiyorsa {@code null}
 * @param households       nüfustan tahmin edilen hane sayısı; nüfus bilinmiyorsa {@code null}
 * @param footprint        yerleşim alanı; yoksa {@code null}
 */
public record Settlement(
        long id,
        String name,
        SettlementKind kind,
        String provinceName,
        String districtName,
        boolean approximateMatch,
        Integer population,
        Integer households,
        Coordinate location,
        GeoJson footprint) {

    public Settlement {
        Objects.requireNonNull(name, "name");
        Objects.requireNonNull(kind, "kind");
        Objects.requireNonNull(provinceName, "provinceName");
        Objects.requireNonNull(districtName, "districtName");
        Objects.requireNonNull(location, "location");
    }
}
