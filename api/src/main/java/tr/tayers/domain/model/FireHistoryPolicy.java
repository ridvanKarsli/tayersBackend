package tr.tayers.domain.model;

import java.time.LocalDate;
import java.util.Objects;

/**
 * Sayfada gösterilen geçmiş yangınlar. Analiz motorunun {@code fire_history} ayarlarıyla aynıdır: gösterilen
 * yangınlar, puana giren yangınlardır.
 */
public record FireHistoryPolicy(double radiusM, int lookbackYears, FirmsSeries firmsSeries) {

    public FireHistoryPolicy {
        Objects.requireNonNull(firmsSeries, "firmsSeries");
        if (radiusM <= 0) {
            throw new IllegalArgumentException("Yarıçap pozitif olmalı.");
        }
        if (lookbackYears < 1) {
            throw new IllegalArgumentException("Geriye bakılan yıl en az 1 olmalı.");
        }
    }

    /** 29 Şubat'ta biten pencere, artık olmayan yılda 28 Şubat'ta başlar. */
    public LocalDate windowStart(LocalDate cutoff) {
        return cutoff.minusYears(lookbackYears);
    }
}
