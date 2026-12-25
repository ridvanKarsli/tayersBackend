package tr.tayers.application.service;

import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;
import tr.tayers.application.dto.DistrictDto;
import tr.tayers.application.dto.NeighborProvinceDto;
import tr.tayers.application.dto.ProvinceDto;
import tr.tayers.application.dto.ProvinceMapDto;
import tr.tayers.application.dto.ProvinceOverviewDto;
import tr.tayers.application.dto.RawJson;
import tr.tayers.application.dto.SettlementMarkerDto;
import tr.tayers.application.exception.ResourceNotFoundException;
import tr.tayers.domain.model.Province;
import tr.tayers.domain.model.SettlementMarker;
import tr.tayers.domain.model.SlugIndex;
import tr.tayers.domain.repository.ProvinceRepository;
import tr.tayers.domain.repository.SettlementRepository;

/** Adres adı bir ile uymayan istekler {@link ResourceNotFoundException} verir. */
@Service
@Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
public class ProvinceService {

    /** Bağlam veren yollar; köy içi ve stabilize yollar il ölçeğinde gösterilmez. */
    static final List<String> MAIN_ROAD_CLASSES = List.of("motorway", "trunk", "primary", "secondary", "tertiary");

    private final ProvinceRepository provinceRepository;
    private final SettlementRepository settlementRepository;
    private final SlugResolver slugs;

    public ProvinceService(ProvinceRepository provinceRepository, SettlementRepository settlementRepository) {
        this.provinceRepository = provinceRepository;
        this.settlementRepository = settlementRepository;
        this.slugs = new SlugResolver(provinceRepository);
    }

    public List<ProvinceDto> listProvinces() {
        return provinceRepository.findAll().stream().map(ProvinceDto::from).toList();
    }

    public List<ProvinceOverviewDto> getOverview() {
        return provinceRepository.findOverview().stream().map(ProvinceOverviewDto::from).toList();
    }

    public ProvinceMapDto getMap(String provinceSlug) {
        String name = slugs.province(provinceSlug);
        Province province = provinceRepository.findByName(name)
                .orElseThrow(() -> new ResourceNotFoundException("İl bulunamadı: " + provinceSlug));
        List<SettlementMarker> markers = settlementRepository.findMarkers(name);
        // Adres adları ilçe içinde tekildir: dizin ilçe başına kurulur.
        Map<String, SlugIndex> indexByDistrict = markers.stream()
                .collect(Collectors.groupingBy(
                        SettlementMarker::districtName,
                        Collectors.collectingAndThen(
                                Collectors.mapping(SettlementMarker::named, Collectors.toList()), SlugIndex::of)));
        return new ProvinceMapDto(
                ProvinceDto.from(province),
                provinceRepository.findLastUpdate(name).orElse(null),
                RawJson.of(provinceRepository.findBoundary(name)),
                provinceRepository.findDistricts(name).stream().map(DistrictDto::from).toList(),
                markers.stream()
                        .map(m -> SettlementMarkerDto.from(m, indexByDistrict.get(m.districtName()).slugOf(m.id())))
                        .toList());
    }

    public List<NeighborProvinceDto> getNeighbors(String provinceSlug) {
        return provinceRepository.findNeighbors(slugs.province(provinceSlug)).stream()
                .map(NeighborProvinceDto::from)
                .toList();
    }

    public RawJson getMainRoads(String provinceSlug) {
        return RawJson.of(provinceRepository.findMainRoads(slugs.province(provinceSlug), MAIN_ROAD_CLASSES));
    }
}
