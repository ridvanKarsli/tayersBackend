package tr.tayers.infrastructure.persistence;

import static org.assertj.core.api.Assertions.assertThat;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.FileTime;
import java.time.Instant;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import tr.tayers.domain.model.TileSet;
import tr.tayers.infrastructure.config.TileProperties;

class FileTileSetRepositoryTest {

    @TempDir
    private Path directory;

    private FileTileSetRepository repository;

    @BeforeEach
    void createRepository() {
        repository = new FileTileSetRepository(new TileProperties(directory));
    }

    @Test
    void findsGeneratedTileSet() throws IOException {
        Files.write(directory.resolve("orman.pmtiles"), new byte[] {1, 2, 3});

        assertThat(repository.findByName("orman")).hasValueSatisfying(tileSet -> {
            assertThat(tileSet.sizeBytes()).isEqualTo(3);
            assertThat(tileSet.file()).isEqualTo(directory.resolve("orman.pmtiles"));
        });
    }

    @Test
    void versionChangesWhenTheFileIsRegenerated() throws IOException {
        Path file = Files.write(directory.resolve("orman.pmtiles"), new byte[] {1, 2, 3});
        String before = repository.findByName("orman").map(TileSet::version).orElseThrow();

        Files.setLastModifiedTime(file, FileTime.from(Instant.parse("2030-01-01T00:00:00Z")));

        assertThat(repository.findByName("orman").map(TileSet::version)).isPresent().get().isNotEqualTo(before);
    }

    @ParameterizedTest
    @ValueSource(strings = {"arazi", "../orman", "Orman", "orman.pmtiles", ""})
    void missingOrInvalidNamesAreEmpty(String name) {
        assertThat(repository.findByName(name)).isEmpty();
    }
}
