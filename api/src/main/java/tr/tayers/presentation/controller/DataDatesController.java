package tr.tayers.presentation.controller;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import tr.tayers.application.dto.DataDatesDto;
import tr.tayers.application.service.DataDatesService;
import tr.tayers.presentation.ApiPaths;

@RestController
public class DataDatesController {

    private final DataDatesService dataDatesService;

    public DataDatesController(DataDatesService dataDatesService) {
        this.dataDatesService = dataDatesService;
    }

    @GetMapping(ApiPaths.DATA_DATES)
    public ResponseEntity<DataDatesDto> getDates() {
        return CachedResponse.of(dataDatesService.getDates());
    }
}
