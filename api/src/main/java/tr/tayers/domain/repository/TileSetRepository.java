package tr.tayers.domain.repository;

import java.util.Optional;
import tr.tayers.domain.model.TileSet;

public interface TileSetRepository {

    /** Adı geçen küme; henüz üretilmemişse ya da ad geçersizse boş. */
    Optional<TileSet> findByName(String name);
}
