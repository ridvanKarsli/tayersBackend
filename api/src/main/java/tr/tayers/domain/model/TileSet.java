package tr.tayers.domain.model;

import java.nio.file.Path;
import java.time.Instant;
import java.util.Objects;

/** Analiz motorunun ürettiği PMTiles dosyası. */
public record TileSet(String name, Path file, long sizeBytes, Instant modifiedAt) {

    public TileSet {
        Objects.requireNonNull(name, "name");
        Objects.requireNonNull(file, "file");
        Objects.requireNonNull(modifiedAt, "modifiedAt");
    }

    /** Dosya yeniden üretilince değişir; istemci önbelleğini bununla tazeler. */
    public String version() {
        return Long.toHexString(modifiedAt.toEpochMilli()) + "-" + Long.toHexString(sizeBytes);
    }
}
