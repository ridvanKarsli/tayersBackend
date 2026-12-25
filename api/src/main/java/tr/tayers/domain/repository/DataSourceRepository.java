package tr.tayers.domain.repository;

import java.util.List;
import tr.tayers.domain.model.DataSourceSnapshot;

public interface DataSourceRepository {

    List<DataSourceSnapshot> findLatestPerSource();
}
