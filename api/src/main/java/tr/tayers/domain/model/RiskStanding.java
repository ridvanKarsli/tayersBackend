package tr.tayers.domain.model;

import java.util.List;
import java.util.Objects;

/**
 * Yerleşimin puanı, ilindeki ve ilçesindeki puanlanmış köy ve mahalleler arasında kaçıncı. 1 en yüksek
 * puandır; eşit puanlılar aynı sırayı alır.
 *
 * @param distribution ildeki yerleşimlerin 0'dan 100'e {@link #BIN_POINTS} puanlık aralıklara dağılımı
 */
public record RiskStanding(
        int provinceRank, int provinceTotal, int districtRank, int districtTotal, List<Integer> distribution) {

    public static final int BIN_POINTS = 5;
    public static final int BINS = 100 / BIN_POINTS;

    public RiskStanding {
        distribution = List.copyOf(Objects.requireNonNull(distribution, "distribution"));
        if (provinceRank < 1 || provinceRank > provinceTotal || districtRank < 1 || districtRank > districtTotal) {
            throw new IllegalArgumentException("Sıra 1 ile toplam arasında olmalı.");
        }
        if (distribution.size() != BINS) {
            throw new IllegalArgumentException("Dağılım " + BINS + " aralıktan oluşur.");
        }
    }
}
