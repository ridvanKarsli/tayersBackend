package tr.tayers.domain.repository;

import java.util.List;
import java.util.Optional;
import tr.tayers.domain.model.NamedSettlement;
import tr.tayers.domain.model.SettlementMarker;
import tr.tayers.domain.model.SettlementProfile;

public interface SettlementRepository {

    List<SettlementMarker> findMarkers(String provinceName);

    List<NamedSettlement> findNamesInDistrict(String provinceName, String districtName);

    Optional<SettlementProfile> findProfile(long settlementId);
}
