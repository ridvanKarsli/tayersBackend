package tr.tayers.domain.model;

/**
 * Puanı oluşturan bileşenler; toplamları puandır. {@code null} bileşenin verisi yoktur, 0 sayılmıştır.
 *
 * @param capacity hane sayısına göre çıkış yetersizliği
 */
public record RiskBreakdown(
        double exits, Double exitForest, Double capacity, Double surroundings, Double history) {

    public RiskBreakdown {
        for (Double part : new Double[] {exits, exitForest, capacity, surroundings, history}) {
            if (part != null && part < 0) {
                throw new IllegalArgumentException("Puan bileşeni negatif olamaz.");
            }
        }
    }
}
