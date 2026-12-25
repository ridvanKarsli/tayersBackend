package tr.tayers.application.service;

import java.time.Clock;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;
import tr.tayers.application.dto.SystemStatusDto;
import tr.tayers.domain.model.SystemStatus;
import tr.tayers.domain.repository.DataSourceRepository;
import tr.tayers.domain.repository.SchemaVersionRepository;

@Service
@Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
public class SystemStatusService {

    private final SchemaVersionRepository schemaVersionRepository;
    private final DataSourceRepository dataSourceRepository;
    private final Clock clock;

    public SystemStatusService(
            SchemaVersionRepository schemaVersionRepository, DataSourceRepository dataSourceRepository, Clock clock) {
        this.schemaVersionRepository = schemaVersionRepository;
        this.dataSourceRepository = dataSourceRepository;
        this.clock = clock;
    }

    public SystemStatusDto getStatus() {
        return SystemStatusDto.from(new SystemStatus(
                schemaVersionRepository.findCurrent(), dataSourceRepository.findLatestPerSource(), clock.instant()));
    }
}
