package tr.tayers.infrastructure.config;

import jakarta.validation.constraints.NotNull;
import java.nio.file.Path;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

/** @param directory analiz motorunun {@code .pmtiles} dosyalarını yazdığı klasör */
@Validated
@ConfigurationProperties(prefix = "tayers.tiles")
public record TileProperties(@NotNull Path directory) {
}
