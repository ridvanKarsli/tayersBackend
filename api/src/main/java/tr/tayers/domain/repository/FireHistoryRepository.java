package tr.tayers.domain.repository;

import java.time.LocalDate;
import tr.tayers.domain.model.FirmsSeries;
import tr.tayers.domain.model.GeoJson;

public interface FireHistoryRepository {

    /**
     * Yerleşim alanının çevresindeki, serinin saydığı yangın tespitleri ({@code FeatureCollection}).
     *
     * @param from ilk gün (dahil)
     * @param to   son gün (dahil değil)
     */
    GeoJson findNear(
            long settlementId, double radiusM, LocalDate from, LocalDate to, FirmsSeries series);
}
