package tr.tayers.application.dto;

import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import tr.tayers.domain.model.AccessAssessment;
import tr.tayers.domain.model.ExitRoute;
import tr.tayers.domain.model.FireAssessment;
import tr.tayers.domain.model.RiskBreakdown;
import tr.tayers.domain.model.Settlement;
import tr.tayers.domain.model.Slug;

/**
 * @param status      {@link SettlementMarkerDto#status()} ile aynı değerler
 * @param access      hesaplanmadıysa {@code null}
 * @param fire        hesaplanmadıysa ya da çıkış sayısı hesaptan sonra değiştiyse {@code null}
 * @param nearbyFires puana giren yangın tespitleri ({@code FeatureCollection}); {@code fire} yoksa {@code null}
 * @param standing    puanı yoksa {@code null}
 * @param nearby      en yakın yerleşimler, yakından uzağa
 */
public record SettlementDetailDto(
        SettlementInfo settlement,
        String status,
        AccessInfo access,
        FireInfo fire,
        RawJson nearbyFires,
        RiskStandingDto standing,
        List<NearbySettlementDto> nearby) {

    public SettlementDetailDto {
        nearby = List.copyOf(nearby);
    }

    /** Alanların anlamı {@link Settlement} ile aynıdır. */
    public record SettlementInfo(
            long id,
            String name,
            String kind,
            String slug,
            String provinceName,
            String provinceSlug,
            String districtName,
            String districtSlug,
            boolean approximateMatch,
            Integer population,
            Integer households,
            double lon,
            double lat,
            RawJson footprint) {

        public static SettlementInfo from(Settlement settlement, Slug slug) {
            return new SettlementInfo(
                    settlement.id(),
                    settlement.name(),
                    settlement.kind().name(),
                    slug.value(),
                    settlement.provinceName(),
                    Slug.of(settlement.provinceName()).value(),
                    settlement.districtName(),
                    Slug.of(settlement.districtName()).value(),
                    settlement.approximateMatch(),
                    settlement.population(),
                    settlement.households(),
                    settlement.location().lon(),
                    settlement.location().lat(),
                    RawJson.of(settlement.footprint()));
        }
    }

    /** Alanların anlamı {@link AccessAssessment} ile aynıdır. */
    public record AccessInfo(
            Integer nodeDisjointExits,
            Integer edgeDisjointExits,
            Integer covaRequiredExits,
            Boolean covaDeficit,
            List<ExitInfo> exits,
            RawJson criticalNodes,
            RawJson criticalEdges,
            Instant computedAt,
            boolean locationDoubt,
            boolean roadsUnmapped) {

        public AccessInfo {
            exits = List.copyOf(exits);
        }

        public static AccessInfo from(AccessAssessment access) {
            return new AccessInfo(
                    access.nodeDisjointExits(),
                    access.edgeDisjointExits(),
                    access.covaRequiredExits(),
                    access.covaDeficit(),
                    access.exits().stream().map(ExitInfo::from).toList(),
                    RawJson.of(access.criticalNodes()),
                    RawJson.of(access.criticalEdges()),
                    access.computedAt(),
                    access.locationDoubt(),
                    access.roadsUnmapped());
        }
    }

    /** Alanların anlamı {@link ExitRoute} ile aynıdır. */
    public record ExitInfo(
            int number,
            double lengthM,
            Double forestRatio,
            Double trackRatio,
            double bearingDeg,
            List<String> passesBy,
            String endsNear,
            double sharedLengthM,
            List<Integer> sharedWith,
            double gapM,
            RawJson geometry,
            RawJson trackGeometry) {

        public static ExitInfo from(ExitRoute exit) {
            return new ExitInfo(
                    exit.number(),
                    exit.lengthM(),
                    exit.forestRatio(),
                    exit.trackRatio(),
                    exit.bearingDeg(),
                    exit.passesBy(),
                    exit.endsNear(),
                    exit.sharedLengthM(),
                    exit.sharedWith(),
                    exit.gapM(),
                    RawJson.of(exit.geometry()),
                    RawJson.of(exit.trackGeometry()));
        }
    }

    /**
     * Alanların anlamı {@link FireAssessment} ile aynıdır; geçmiş yangınlar {@code [historyStart, historyCutoff)}
     * aralığında sayılır.
     */
    public record FireInfo(
            Double forestRatio1km,
            Boolean forestNearEdge,
            boolean forestContact,
            Double exitForestRatio,
            Integer fires10yCount,
            LocalDate historyStart,
            LocalDate historyCutoff,
            Double riskScore,
            String riskClass,
            RiskBreakdownInfo riskBreakdown,
            Instant computedAt) {

        public static FireInfo from(FireAssessment fire, LocalDate historyStart) {
            return new FireInfo(
                    fire.forestRatio1km(),
                    fire.forestNearEdge(),
                    fire.forestContact(),
                    fire.exitForestRatio(),
                    fire.fires10yCount(),
                    historyStart,
                    fire.historyCutoff(),
                    fire.riskScore(),
                    fire.riskClass(),
                    RiskBreakdownInfo.from(fire.riskBreakdown()),
                    fire.computedAt());
        }
    }

    /** Alanların anlamı {@link RiskBreakdown} ile aynıdır. */
    public record RiskBreakdownInfo(
            double exits, Double exitForest, Double capacity, Double surroundings, Double history) {

        private static RiskBreakdownInfo from(RiskBreakdown parts) {
            return parts == null ? null : new RiskBreakdownInfo(
                    parts.exits(), parts.exitForest(), parts.capacity(), parts.surroundings(), parts.history());
        }
    }
}
