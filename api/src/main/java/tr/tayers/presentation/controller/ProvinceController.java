package tr.tayers.presentation.controller;

import java.util.List;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import tr.tayers.application.dto.NeighborProvinceDto;
import tr.tayers.application.dto.ProvinceDto;
import tr.tayers.application.dto.ProvinceMapDto;
import tr.tayers.application.dto.ProvinceOverviewDto;
import tr.tayers.application.dto.RawJson;
import tr.tayers.application.service.ProvinceService;
import tr.tayers.presentation.ApiPaths;

@RestController
public class ProvinceController {

    private static final MediaType GEO_JSON = MediaType.parseMediaType("application/geo+json");

    private final ProvinceService provinceService;

    public ProvinceController(ProvinceService provinceService) {
        this.provinceService = provinceService;
    }

    @GetMapping(ApiPaths.PROVINCES)
    public List<ProvinceDto> listProvinces() {
        return provinceService.listProvinces();
    }

    @GetMapping(ApiPaths.PROVINCES_OVERVIEW)
    public ResponseEntity<List<ProvinceOverviewDto>> getOverview() {
        return CachedResponse.of(provinceService.getOverview());
    }

    @GetMapping(ApiPaths.PROVINCE_MAP)
    public ResponseEntity<ProvinceMapDto> getMap(@PathVariable String provinceSlug) {
        return CachedResponse.of(provinceService.getMap(provinceSlug));
    }

    @GetMapping(ApiPaths.PROVINCE_NEIGHBORS)
    public ResponseEntity<List<NeighborProvinceDto>> getNeighbors(@PathVariable String provinceSlug) {
        return CachedResponse.of(provinceService.getNeighbors(provinceSlug));
    }

    @GetMapping(ApiPaths.PROVINCE_ROADS)
    public ResponseEntity<RawJson> getMainRoads(@PathVariable String provinceSlug) {
        return CachedResponse.ok().contentType(GEO_JSON).body(provinceService.getMainRoads(provinceSlug));
    }
}
