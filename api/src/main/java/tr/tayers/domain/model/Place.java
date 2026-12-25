package tr.tayers.domain.model;

import java.util.Objects;

/**
 * @param provinceName ilin kendisinde kendi adı
 * @param districtName ilde {@code null}
 * @param population   yerleşimin kayıtlı nüfusu; bilinmiyorsa, ilde ve ilçede {@code null}
 * @param riskClass    puanlanmış yerleşimin sınıfı; ötekilerde {@code null}
 */
public record Place(
        PlaceKind kind,
        long id,
        String name,
        String provinceName,
        String districtName,
        Integer population,
        String riskClass) {

    public Place {
        Objects.requireNonNull(kind, "kind");
        Objects.requireNonNull(name, "name");
        Objects.requireNonNull(provinceName, "provinceName");
        if ((districtName == null) != (kind == PlaceKind.PROVINCE)) {
            throw new IllegalArgumentException("İlçe adı yalnızca ilde boş olur: " + name);
        }
    }
}
