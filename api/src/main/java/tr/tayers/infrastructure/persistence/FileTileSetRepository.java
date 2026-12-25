package tr.tayers.infrastructure.persistence;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.Optional;
import java.util.regex.Pattern;
import org.springframework.stereotype.Repository;
import tr.tayers.domain.model.TileSet;
import tr.tayers.domain.repository.TileSetRepository;
import tr.tayers.infrastructure.config.TileProperties;

@Repository
public class FileTileSetRepository implements TileSetRepository {

    // Ad dosya yoluna girer: başka bir klasöre çıkılamasın.
    private static final Pattern VALID_NAME = Pattern.compile("[a-z]+");

    private final Path directory;

    public FileTileSetRepository(TileProperties properties) {
        this.directory = properties.directory();
    }

    @Override
    public Optional<TileSet> findByName(String name) {
        if (!VALID_NAME.matcher(name).matches()) {
            return Optional.empty();
        }
        Path file = directory.resolve(name + ".pmtiles");
        try {
            BasicFileAttributes attributes = Files.readAttributes(file, BasicFileAttributes.class);
            return Optional.of(new TileSet(name, file, attributes.size(), attributes.lastModifiedTime().toInstant()));
        } catch (NoSuchFileException missing) {
            return Optional.empty();
        } catch (IOException exception) {
            throw new UncheckedIOException("Karo kümesi okunamadı: " + file, exception);
        }
    }
}
