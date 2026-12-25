package tr.tayers.domain.model;

import java.util.Objects;

/**
 * @param population        kayıtlı nüfus; bilinmiyorsa {@code null}
 * @param nodeDisjointExits kavşağı paylaşmayan çıkış sayısı; hesaplanmadıysa {@code null}
 * @param riskScore         0-100; puanlanmadıysa sınıfıyla birlikte {@code null}
 */
public record SettlementMarker(
        long id,
        String name,
        SettlementKind kind,
        String districtName,
        Coordinate location,
        Integer population,
        Integer nodeDisjointExits,
        Double riskScore,
        String riskClass,
        AssessmentStatus status) {

    public SettlementMarker {
        Objects.requireNonNull(name, "name");
        Objects.requireNonNull(kind, "kind");
        Objects.requireNonNull(districtName, "districtName");
        Objects.requireNonNull(location, "location");
        Objects.requireNonNull(status, "status");
        if ((riskScore == null) != (riskClass == null)) {
            throw new IllegalArgumentException("Risk puanı ve sınıfı birlikte bulunmalı.");
        }
    }

    public NamedSettlement named() {
        return new NamedSettlement(id, name);
    }
}
