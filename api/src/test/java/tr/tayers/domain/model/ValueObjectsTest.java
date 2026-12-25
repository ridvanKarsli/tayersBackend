package tr.tayers.domain.model;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatIllegalArgumentException;

import java.time.Instant;
import java.time.LocalDate;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import tr.tayers.domain.model.ProvinceOverview.RiskCounts;

class ValueObjectsTest {

    private static final GeoJson AREA = new GeoJson("{\"type\":\"MultiPolygon\",\"coordinates\":[]}");
    private static final Coordinate POINT = new Coordinate(28, 37);
    private static final Instant NOW = Instant.parse("2026-10-31T00:00:00Z");

    @Test
    void geoJsonMustBeAnObject() {
        assertThatIllegalArgumentException().isThrownBy(() -> new GeoJson("[1,2]"));
        assertThat(new GeoJson(" {} ").json()).isEqualTo(" {} ");
    }

    @Test
    void boundsAndCoordinatesStayInsideWgs84() {
        assertThatIllegalArgumentException().isThrownBy(() -> new Bounds(29, 36, 28, 37));
        assertThatIllegalArgumentException().isThrownBy(() -> new Bounds(-181, 0, 0, 1));
        assertThatIllegalArgumentException().isThrownBy(() -> new Coordinate(28, 91));
        assertThatIllegalArgumentException().isThrownBy(() -> new Province("X", -1, new Bounds(0, 0, 1, 1)));
    }

    @ParameterizedTest
    @CsvSource({
        // numara, uzunluk, orman, stabilize, yön, ortak, uzaklık
        "0,  10,  0.5, 0.5, 90,   0,  0",
        "1,  0,   0.5, 0.5, 90,   0,  0",
        "1,  10,  1.2, 0.5, 90,   0,  0",
        "1,  10,  0.5, -1,  90,   0,  0",
        "1,  10,  0.5, 0.5, 361,  0,  0",
        "1,  10,  0.5, 0.5, 90,   -1, 0",
        "1,  10,  0.5, 0.5, 90,   0,  -1"
    })
    void impossibleExitRoutesAreRejected(
            int number, double length, Double forest, Double track, double bearing, double shared, double gap) {
        assertThatIllegalArgumentException().isThrownBy(() -> new ExitRoute(
                number, length, forest, track, bearing, List.of(), null, shared, List.of(), gap, AREA, null));
    }

    @Test
    void riskScoreAndClassComeTogether() {
        assertThatIllegalArgumentException().isThrownBy(() -> new SettlementMarker(
                1, "A", SettlementKind.VILLAGE, "B", POINT, null, 1, 50.0, null, AssessmentStatus.SCORED));
        assertThatIllegalArgumentException().isThrownBy(() -> fire(50.0, null));
        assertThat(fire(50.0, "Yüksek").scored()).isTrue();
        assertThat(fire(null, null).scored()).isFalse();
    }

    @Test
    void settlementKindFollowsThePopulationRegister() {
        assertThat(SettlementKind.of("köy")).isEqualTo(SettlementKind.VILLAGE);
        assertThat(SettlementKind.of("mahalle")).isEqualTo(SettlementKind.NEIGHBORHOOD);
        assertThat(SettlementKind.of(null)).isEqualTo(SettlementKind.HAMLET);
        assertThatIllegalArgumentException().isThrownBy(() -> SettlementKind.of("belde"));
    }

    @Test
    void onlyAProvinceHasNoDistrict() {
        assertThat(new Place(PlaceKind.PROVINCE, 1, "Muğla", "Muğla", null, null, null).districtName()).isNull();
        assertThatIllegalArgumentException().isThrownBy(
                () -> new Place(PlaceKind.PROVINCE, 1, "Muğla", "Muğla", "Datça", null, null));
        assertThatIllegalArgumentException().isThrownBy(
                () -> new Place(PlaceKind.SETTLEMENT, 1, "Yaka", "Muğla", null, 120, null));
    }

    @Test
    void overviewCountsAreConsistent() {
        assertThat(overview(10, 3, 2, 1, new RiskCounts(1, 2, 3, 3)).risk().total()).isEqualTo(9);
        assertThatIllegalArgumentException().isThrownBy(() -> overview(2, 3, 0, 0, new RiskCounts(0, 0, 0, 0)));
        assertThatIllegalArgumentException().isThrownBy(() -> overview(10, 3, 4, 0, new RiskCounts(0, 0, 0, 0)));
        assertThatIllegalArgumentException().isThrownBy(() -> overview(10, 3, 2, 5, new RiskCounts(3, 3, 0, 0)));
        assertThatIllegalArgumentException().isThrownBy(() -> new RiskCounts(-1, 0, 0, 0));
    }

    @Test
    void standingStaysWithinTheTotals() {
        List<Integer> bins = Collections.nCopies(RiskStanding.BINS, 1);

        assertThat(new RiskStanding(20, 20, 1, 3, bins).distribution()).hasSize(20);
        assertThatIllegalArgumentException().isThrownBy(() -> new RiskStanding(21, 20, 1, 3, bins));
        assertThatIllegalArgumentException().isThrownBy(() -> new RiskStanding(1, 20, 0, 3, bins));
        assertThatIllegalArgumentException().isThrownBy(() -> new RiskStanding(1, 20, 1, 3, List.of(1)));
    }

    @Test
    void fireHistoryWindowEndsAtTheCutoff() {
        FirmsSeries series = new FirmsSeries(List.of("MODIS_SP"), Map.of());
        FireHistoryPolicy policy = new FireHistoryPolicy(5000, 10, series);

        assertThat(policy.windowStart(LocalDate.of(2026, 10, 31))).isEqualTo(LocalDate.of(2016, 10, 31));
        assertThat(policy.windowStart(LocalDate.of(2024, 2, 29))).isEqualTo(LocalDate.of(2014, 2, 28));
        assertThatIllegalArgumentException().isThrownBy(() -> new FireHistoryPolicy(0, 10, series));
        assertThatIllegalArgumentException().isThrownBy(() -> new FireHistoryPolicy(1, 0, series));
        assertThatIllegalArgumentException().isThrownBy(() -> new FirmsSeries(List.of(), Map.of()));
    }

    @Test
    void firmsSeriesHandsOverOnTheNextSatellitesFirstLoadedDay() {
        FirmsSeries series = new FirmsSeries(
                List.of("VIIRS_SNPP_SP", "VIIRS_NOAA20_SP"),
                Map.of("VIIRS_SNPP_SP", "VIIRS_SNPP_NRT", "VIIRS_NOAA20_SP", "VIIRS_NOAA20_NRT"));
        LocalDate handover = LocalDate.of(2018, 4, 1);

        assertThat(series.spans(Map.of("VIIRS_SNPP_SP", LocalDate.of(2012, 1, 20), "VIIRS_NOAA20_SP", handover)))
                .containsExactly(
                        new FirmsSeries.ProductSpan("VIIRS_SNPP_SP", null, handover),
                        new FirmsSeries.ProductSpan("VIIRS_SNPP_NRT", null, handover),
                        new FirmsSeries.ProductSpan("VIIRS_NOAA20_SP", handover, null),
                        new FirmsSeries.ProductSpan("VIIRS_NOAA20_NRT", handover, null));
        // Sıradaki uydu yüklenmemişse önceki sürer.
        assertThat(series.spans(Map.of("VIIRS_SNPP_SP", LocalDate.of(2012, 1, 20))))
                .containsExactly(
                        new FirmsSeries.ProductSpan("VIIRS_SNPP_SP", null, null),
                        new FirmsSeries.ProductSpan("VIIRS_SNPP_NRT", null, null));
    }

    @Test
    void profileWithoutFireResultIsNotComputed() {
        Settlement settlement = new Settlement(
                1, "Köy", SettlementKind.VILLAGE, "Muğla", "Ula", false, 100, 40, POINT, null);

        assertThat(new SettlementProfile(settlement, null, null).status()).isEqualTo(AssessmentStatus.NOT_COMPUTED);
        assertThat(new SettlementProfile(settlement, access(null), null).status())
                .isEqualTo(AssessmentStatus.NOT_EVALUATED);
        assertThat(new SettlementProfile(settlement, access(2), null).status())
                .isEqualTo(AssessmentStatus.NOT_COMPUTED);
        assertThat(new SettlementProfile(settlement, access(2), fire(50.0, "Yüksek")).status())
                .isEqualTo(AssessmentStatus.SCORED);
    }

    private static ProvinceOverview overview(
            int settlements, int singleExit, int nearForest, int notEvaluated, RiskCounts risk) {
        return new ProvinceOverview(
                "Muğla", settlements, 5, singleExit, nearForest, notEvaluated, risk, 100, AREA, POINT);
    }

    private static AccessAssessment access(Integer exits) {
        return new AccessAssessment(exits, exits, null, null, List.of(), null, null, NOW, false, false);
    }

    private static FireAssessment fire(Double score, String riskClass) {
        return new FireAssessment(
                0.5, true, true, 0.4, 3, LocalDate.of(2026, 10, 31), score, riskClass,
                score == null ? null : new RiskBreakdown(28.0, 10.0, 0.0, 2.5, 0.5), NOW);
    }
}
