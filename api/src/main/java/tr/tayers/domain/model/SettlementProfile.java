package tr.tayers.domain.model;

import java.util.Objects;
import java.util.Optional;

/**
 * @param access hesaplanmadıysa {@code null}
 * @param fire   hesaplanmadıysa ya da çıkış sayısı hesaptan sonra değiştiyse {@code null}
 */
public record SettlementProfile(Settlement settlement, AccessAssessment access, FireAssessment fire) {

    public SettlementProfile {
        Objects.requireNonNull(settlement, "settlement");
    }

    public Optional<AccessAssessment> accessResult() {
        return Optional.ofNullable(access);
    }

    public Optional<FireAssessment> fireResult() {
        return Optional.ofNullable(fire);
    }

    public AssessmentStatus status() {
        return AssessmentStatus.of(
                access != null,
                access != null && access.evaluated(),
                fire != null,
                fire != null && fire.forestContact(),
                fire != null && fire.scored());
    }
}
