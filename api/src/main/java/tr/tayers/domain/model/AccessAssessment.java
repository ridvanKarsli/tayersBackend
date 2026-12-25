package tr.tayers.domain.model;

import java.time.Instant;
import java.util.List;
import java.util.Objects;

/**
 * Yerleşimden güvenli bölgeye çıkışlar.
 *
 * @param edgeDisjointExits aynı yolu kullanmayan çıkışlar; kavşakta buluşabilirler
 * @param nodeDisjointExits kavşağı da paylaşmayan çıkışlar; puan bu sayıyla hesaplanır, çıkış aranamadıysa
 *                          {@code null}
 * @param covaRequiredExits hane sayısına göre gereken çıkış (Cova 2005); hane bilinmiyorsa {@code null}
 * @param criticalNodes     kapanınca bağlantıyı koparan kavşaklar; yoksa {@code null}
 * @param criticalEdges     kapanınca bağlantıyı koparan yol parçaları; yoksa {@code null}
 * @param locationDoubt     noktanın çevresinde ne yol ne yapı izi var, yeri yanlış olabilir
 * @param roadsUnmapped     yerleşimin içinden yol geçmiyor; çıkışlar en yakın yoldan sayıldı, gerçekte daha fazla
 *                          olabilir
 */
public record AccessAssessment(
        Integer edgeDisjointExits,
        Integer nodeDisjointExits,
        Integer covaRequiredExits,
        Boolean covaDeficit,
        List<ExitRoute> exits,
        GeoJson criticalNodes,
        GeoJson criticalEdges,
        Instant computedAt,
        boolean locationDoubt,
        boolean roadsUnmapped) {

    public AccessAssessment {
        Objects.requireNonNull(computedAt, "computedAt");
        exits = List.copyOf(Objects.requireNonNull(exits, "exits"));
    }

    public boolean evaluated() {
        return nodeDisjointExits != null;
    }
}
