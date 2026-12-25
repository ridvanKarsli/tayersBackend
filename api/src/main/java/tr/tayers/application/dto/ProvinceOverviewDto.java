package tr.tayers.application.dto;

import tr.tayers.domain.model.ProvinceOverview;

/** Alanların anlamı {@link ProvinceOverview} ile aynıdır. */
public record ProvinceOverviewDto(
        String name,
        String slug,
        int settlementCount,
        int hamletCount,
        int singleExit,
        int singleExitNearForest,
        int notEvaluated,
        RiskCountsDto risk,
        long peopleAtHighRisk,
        CoordinateDto labelPoint,
        RawJson boundary) {

    public static ProvinceOverviewDto from(ProvinceOverview province) {
        ProvinceOverview.RiskCounts risk = province.risk();
        return new ProvinceOverviewDto(
                province.name(),
                province.slug().value(),
                province.settlementCount(),
                province.hamletCount(),
                province.singleExit(),
                province.singleExitNearForest(),
                province.notEvaluated(),
                new RiskCountsDto(risk.low(), risk.medium(), risk.high(), risk.veryHigh()),
                province.peopleAtHighRisk(),
                CoordinateDto.from(province.labelPoint()),
                RawJson.of(province.boundary()));
    }

    public record RiskCountsDto(int low, int medium, int high, int veryHigh) {
    }
}
