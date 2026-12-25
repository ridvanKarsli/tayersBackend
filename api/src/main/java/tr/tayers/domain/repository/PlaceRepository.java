package tr.tayers.domain.repository;

import java.util.List;
import tr.tayers.domain.model.Place;
import tr.tayers.domain.model.PlaceQuery;

public interface PlaceRepository {

    /**
     * Aranan sözcüklerin hepsi kendi adında ya da bağlı olduğu il ve ilçe adında geçen yerler; en az
     * biri kendi adında geçmelidir. Adı aranana en çok benzeyen, sonra nüfusu çok olan önce gelir.
     */
    List<Place> search(PlaceQuery query, int limit);
}
