package tr.tayers.application.service;

import org.springframework.stereotype.Service;
import tr.tayers.application.dto.TileSetDto;
import tr.tayers.application.exception.ResourceNotFoundException;
import tr.tayers.domain.repository.TileSetRepository;

@Service
public class TileSetService {

    private final TileSetRepository tileSetRepository;

    public TileSetService(TileSetRepository tileSetRepository) {
        this.tileSetRepository = tileSetRepository;
    }

    /** @throws ResourceNotFoundException karolar henüz üretilmediyse */
    public TileSetDto getTileSet(String name) {
        return tileSetRepository.findByName(name)
                .map(TileSetDto::from)
                .orElseThrow(() -> new ResourceNotFoundException("Harita katmanı bulunamadı: " + name));
    }
}
