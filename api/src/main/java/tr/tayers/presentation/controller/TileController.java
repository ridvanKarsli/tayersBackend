package tr.tayers.presentation.controller;

import org.springframework.core.io.FileSystemResource;
import org.springframework.core.io.Resource;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpRange;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;
import tr.tayers.application.dto.TileSetDto;
import tr.tayers.application.service.TileSetService;
import tr.tayers.presentation.ApiPaths;

/** İstemci dosyanın tamamını indirmez: PMTiles gereken baytları {@code Range} istekleriyle okur. */
@RestController
public class TileController {

    private static final MediaType PMTILES = MediaType.parseMediaType("application/vnd.pmtiles");

    private final TileSetService tileSetService;

    public TileController(TileSetService tileSetService) {
        this.tileSetService = tileSetService;
    }

    @GetMapping(ApiPaths.TILE_SET)
    public ResponseEntity<Resource> getTileSet(@PathVariable String name, @RequestHeader HttpHeaders headers) {
        TileSetDto tileSet = tileSetService.getTileSet(name);
        Resource file = new FileSystemResource(tileSet.file());
        if (!satisfiable(headers, file)) {
            return ResponseEntity.status(HttpStatus.REQUESTED_RANGE_NOT_SATISFIABLE).build();
        }
        return ResponseEntity.ok()
                .cacheControl(CacheControl.noCache())
                .eTag(tileSet.version())
                .contentType(PMTILES)
                .body(file);
    }

    /** Karşılanamayan aralığa Spring 416 ile birlikte dosyanın tamamını yazar; böyle istek baştan reddedilir. */
    private static boolean satisfiable(HttpHeaders headers, Resource file) {
        try {
            HttpRange.toResourceRegions(headers.getRange(), file);
            return true;
        } catch (IllegalArgumentException invalidRange) {
            return false;
        }
    }
}
