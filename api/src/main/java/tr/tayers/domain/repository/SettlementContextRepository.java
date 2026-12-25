package tr.tayers.domain.repository;

import java.util.List;
import java.util.Optional;
import tr.tayers.domain.model.Bounds;
import tr.tayers.domain.model.GeoJson;
import tr.tayers.domain.model.NearbySettlement;
import tr.tayers.domain.model.RiskStanding;

/** Bir yerleşimin çevresi. Yerleşim listeleri yakından uzağa sıralıdır ve yerleşimin kendisini içermez. */
public interface SettlementContextRepository {

    /** Yerleşimin puanı yoksa boş. */
    Optional<RiskStanding> findStanding(long settlementId);

    List<NearbySettlement> findNearest(long settlementId, int limit);

    /** Yerleşimi ve çıkış yollarını çevresiyle gösteren harita alanı. */
    Bounds findMapArea(long settlementId);

    List<NearbySettlement> findSettlementsIn(Bounds area, long settlementId);

    /**
     * Alana giren yollar ({@code FeatureCollection}; her öğe bir yol sınıfı). Yalnızca yerleşimin ilinin yol
     * ağına bakılır: komşu ilin ağı aynı yolları yeniden taşır.
     */
    GeoJson findRoadsIn(Bounds area, long settlementId, List<String> roadClasses);
}
