package tr.tayers.application.dto;

import java.time.Instant;
import java.util.List;
import tr.tayers.domain.model.SystemStatus;

/**
 * @param dataLoaded  arşive en az bir kaynak indirilmiş mi
 * @param dataSources her kaynağın en son kopyası, ada göre sıralı
 */
public record SystemStatusDto(
        String schemaVersion, boolean dataLoaded, List<DataSourceDto> dataSources, Instant checkedAt) {

    public SystemStatusDto {
        dataSources = List.copyOf(dataSources);
    }

    public static SystemStatusDto from(SystemStatus status) {
        return new SystemStatusDto(
                status.schemaVersion().toString(),
                status.hasData(),
                status.dataSources().stream().map(DataSourceDto::from).toList(),
                status.checkedAt());
    }
}
