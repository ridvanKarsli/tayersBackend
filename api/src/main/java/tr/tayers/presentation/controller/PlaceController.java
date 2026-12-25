package tr.tayers.presentation.controller;

import java.util.List;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import tr.tayers.application.dto.PlaceDto;
import tr.tayers.application.service.PlaceService;
import tr.tayers.presentation.ApiPaths;

@RestController
public class PlaceController {

    private final PlaceService placeService;

    public PlaceController(PlaceService placeService) {
        this.placeService = placeService;
    }

    @GetMapping(ApiPaths.PLACES)
    public ResponseEntity<List<PlaceDto>> search(
            @RequestParam("q") String text, @RequestParam(defaultValue = "10") int limit) {
        return CachedResponse.of(placeService.search(text, limit));
    }
}
