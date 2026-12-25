package tr.tayers.domain.repository;

import java.time.Instant;
import java.util.List;
import java.util.Optional;
import tr.tayers.domain.model.District;
import tr.tayers.domain.model.GeoJson;
import tr.tayers.domain.model.NeighborProvince;
import tr.tayers.domain.model.Province;
import tr.tayers.domain.model.ProvinceOverview;

/** Aksi yazılmadıkça yalnızca yerleşimleri yüklenmiş iller; adlar alfabetik sıralıdır. */
public interface ProvinceRepository {

    List<Province> findAll();

    /** Adres çözümü için: her istekte çalışır, yerleşimleri saymaz. */
    List<String> findNames();

    Optional<Province> findByName(String name);

    /** İlin harita için sadeleştirilmiş sınırı. */
    GeoJson findBoundary(String provinceName);

    /** İlin puanlarının en son hesaplandığı an; hiç hesaplanmadıysa boş. */
    Optional<Instant> findLastUpdate(String provinceName);

    List<ProvinceOverview> findOverview();

    List<String> findDistrictNames(String provinceName);

    List<District> findDistricts(String provinceName);

    /** İl haritasının kenarlarında görünen iller; yerleşimleri yüklenmemiş olabilir. */
    List<NeighborProvince> findNeighbors(String provinceName);

    /**
     * İldeki ve hemen çevresindeki yollar ({@code FeatureCollection}; her öğe bir yol sınıfı).
     *
     * @param roadClasses OSM yol sınıfları
     */
    GeoJson findMainRoads(String provinceName, List<String> roadClasses);
}
