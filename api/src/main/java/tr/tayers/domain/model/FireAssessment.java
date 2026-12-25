package tr.tayers.domain.model;

import java.time.Instant;
import java.time.LocalDate;
import java.util.Objects;

/**
 * Yerleşimin çevresindeki orman, geçmiş yangınlar ve bunlarla hesaplanan tahliye riski.
 *
 * @param forestRatio1km  1 km çevredeki orman payı (0-1)
 * @param forestNearEdge  yerleşimin sınırına 200 m'den yakın orman var mı
 * @param forestContact   ormanla temaslı mı; değilse puan verilmez
 * @param exitForestRatio en az ormanlı çıkışın ilk 5 km'sindeki orman payı (0-1)
 * @param fires10yCount   son 10 yılda 5 km çevredeki uydu tespitleri
 * @param historyCutoff   sayılan son yangın gününün ertesi günü
 * @param riskScore       0-100; puanlanmadıysa sınıf ve dökümle birlikte {@code null}
 */
public record FireAssessment(
        Double forestRatio1km,
        Boolean forestNearEdge,
        boolean forestContact,
        Double exitForestRatio,
        Integer fires10yCount,
        LocalDate historyCutoff,
        Double riskScore,
        String riskClass,
        RiskBreakdown riskBreakdown,
        Instant computedAt) {

    public FireAssessment {
        Objects.requireNonNull(historyCutoff, "historyCutoff");
        Objects.requireNonNull(computedAt, "computedAt");
        if ((riskScore == null) != (riskClass == null) || (riskScore == null) != (riskBreakdown == null)) {
            throw new IllegalArgumentException("Risk puanı, sınıfı ve dökümü birlikte bulunmalı.");
        }
    }

    public boolean scored() {
        return riskScore != null;
    }
}
