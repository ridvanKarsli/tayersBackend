package tr.tayers.application.dto;

import java.util.List;
import tr.tayers.domain.model.RiskStanding;

/**
 * Alanların anlamı {@link RiskStanding} ile aynıdır.
 *
 * @param binPoints dağılımdaki her aralığın genişliği (puan)
 */
public record RiskStandingDto(
        int provinceRank,
        int provinceTotal,
        int districtRank,
        int districtTotal,
        int binPoints,
        List<Integer> distribution) {

    public static RiskStandingDto from(RiskStanding standing) {
        return new RiskStandingDto(
                standing.provinceRank(),
                standing.provinceTotal(),
                standing.districtRank(),
                standing.districtTotal(),
                RiskStanding.BIN_POINTS,
                standing.distribution());
    }
}
