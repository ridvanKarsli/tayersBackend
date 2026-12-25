package tr.tayers.domain.model;

import java.util.Objects;

/**
 * Türkiye haritasında bir il. Sayımlar kayıtlı köy ve mahalleleri kapsar; kaydı ve nüfusu olmayan mezra ve
 * yaylaları yalnızca {@code hamletCount} sayar.
 *
 * @param singleExitNearForest tek çıkışlılardan ormanla temaslı olanlar
 * @param notEvaluated         çıkışı hesaplanamayanlar
 * @param peopleAtHighRisk     riski yüksek ve çok yüksek olanların nüfusu
 * @param boundary             harita için sadeleştirilmiş sınır
 * @param labelPoint           adın yazılacağı yer: sınırın en geniş yerinin ortası
 */
public record ProvinceOverview(
        String name,
        int settlementCount,
        int hamletCount,
        int singleExit,
        int singleExitNearForest,
        int notEvaluated,
        RiskCounts risk,
        long peopleAtHighRisk,
        GeoJson boundary,
        Coordinate labelPoint) {

    public ProvinceOverview {
        Objects.requireNonNull(name, "name");
        Objects.requireNonNull(risk, "risk");
        Objects.requireNonNull(boundary, "boundary");
        Objects.requireNonNull(labelPoint, "labelPoint");
        if (settlementCount < 0 || hamletCount < 0 || notEvaluated < 0 || peopleAtHighRisk < 0) {
            throw new IllegalArgumentException("Sayım negatif olamaz: " + name);
        }
        if (singleExit > settlementCount || singleExitNearForest > singleExit) {
            throw new IllegalArgumentException("Tek çıkışlı yerleşim sayıları tutarsız: " + name);
        }
        if (risk.total() + notEvaluated > settlementCount) {
            throw new IllegalArgumentException("Sınıflanan yerleşim, yerleşim sayısından çok olamaz: " + name);
        }
    }

    public Slug slug() {
        return Slug.of(name);
    }

    public record RiskCounts(int low, int medium, int high, int veryHigh) {

        public RiskCounts {
            if (low < 0 || medium < 0 || high < 0 || veryHigh < 0) {
                throw new IllegalArgumentException("Sayım negatif olamaz.");
            }
        }

        public int total() {
            return low + medium + high + veryHigh;
        }
    }
}
