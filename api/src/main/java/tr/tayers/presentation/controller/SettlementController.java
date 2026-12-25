package tr.tayers.presentation.controller;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import tr.tayers.application.dto.SettlementDetailDto;
import tr.tayers.application.dto.SettlementSurroundingsDto;
import tr.tayers.application.service.SettlementService;
import tr.tayers.presentation.ApiPaths;

@RestController
public class SettlementController {

    private final SettlementService settlementService;

    public SettlementController(SettlementService settlementService) {
        this.settlementService = settlementService;
    }

    @GetMapping(ApiPaths.SETTLEMENT)
    public ResponseEntity<SettlementDetailDto> getSettlement(
            @PathVariable String provinceSlug, @PathVariable String districtSlug, @PathVariable String settlementSlug) {
        return CachedResponse.of(settlementService.getSettlement(provinceSlug, districtSlug, settlementSlug));
    }

    @GetMapping(ApiPaths.SETTLEMENT_SURROUNDINGS)
    public ResponseEntity<SettlementSurroundingsDto> getSurroundings(
            @PathVariable String provinceSlug, @PathVariable String districtSlug, @PathVariable String settlementSlug) {
        return CachedResponse.of(settlementService.getSurroundings(provinceSlug, districtSlug, settlementSlug));
    }
}
