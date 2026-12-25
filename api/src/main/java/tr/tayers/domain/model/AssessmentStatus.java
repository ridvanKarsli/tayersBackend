package tr.tayers.domain.model;

public enum AssessmentStatus {

    /** Çıkışlar ya da yangın riski hesaplanmadı; puan eski çıkış sayısına aitse de böyle sayılır. */
    NOT_COMPUTED,

    /** Güvenli bölge ya da yol bağlantısı bulunamadı; puanlanmaz. */
    NOT_EVALUATED,

    /** Ormanla temaslı değil; puan verilmez. */
    NO_FOREST_CONTACT,

    SCORED;

    /** @param forestContact yangın sonucu yoksa önemsizdir */
    public static AssessmentStatus of(
            boolean accessComputed, boolean accessEvaluated, boolean fireComputed, boolean forestContact,
            boolean scored) {
        if (!accessComputed) {
            return NOT_COMPUTED;
        }
        if (!accessEvaluated) {
            return NOT_EVALUATED;
        }
        if (!fireComputed) {
            return NOT_COMPUTED;
        }
        if (!forestContact) {
            return NO_FOREST_CONTACT;
        }
        return scored ? SCORED : NOT_EVALUATED;
    }
}
