package tr.tayers.application.dto;

import java.nio.file.Path;
import tr.tayers.domain.model.TileSet;

public record TileSetDto(Path file, String version) {

    public static TileSetDto from(TileSet tileSet) {
        return new TileSetDto(tileSet.file(), tileSet.version());
    }
}
