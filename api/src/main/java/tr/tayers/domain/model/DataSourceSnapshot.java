package tr.tayers.domain.model;

import java.time.Instant;
import java.util.Objects;

/** Bir veri kaynağının arşivdeki en son kopyası. */
public record DataSourceSnapshot(String source, Instant downloadedAt, String license) {

    public DataSourceSnapshot {
        requireText(source, "source");
        Objects.requireNonNull(downloadedAt, "downloadedAt");
        requireText(license, "license");
    }

    private static void requireText(String value, String name) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(name + " boş olamaz.");
        }
    }
}
