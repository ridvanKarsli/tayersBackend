package tr.tayers.application.dto;

import java.time.Instant;
import tr.tayers.domain.model.DataSourceSnapshot;

public record DataSourceDto(String source, Instant downloadedAt, String license) {

    public static DataSourceDto from(DataSourceSnapshot snapshot) {
        return new DataSourceDto(snapshot.source(), snapshot.downloadedAt(), snapshot.license());
    }
}
