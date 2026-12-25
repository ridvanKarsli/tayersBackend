package tr.tayers.domain.model;

import java.time.Instant;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;

/** @param dataSources ada göre sıralı; her kaynak bir kez */
public record SystemStatus(SchemaVersion schemaVersion, List<DataSourceSnapshot> dataSources, Instant checkedAt) {

    public SystemStatus {
        Objects.requireNonNull(schemaVersion, "schemaVersion");
        Objects.requireNonNull(dataSources, "dataSources");
        Objects.requireNonNull(checkedAt, "checkedAt");
        dataSources = dataSources.stream().sorted(Comparator.comparing(DataSourceSnapshot::source)).toList();
        long distinctSources = dataSources.stream().map(DataSourceSnapshot::source).distinct().count();
        if (distinctSources != dataSources.size()) {
            throw new IllegalArgumentException("Her veri kaynağı yalnızca bir kez yer alabilir.");
        }
    }

    public boolean hasData() {
        return !dataSources.isEmpty();
    }
}
