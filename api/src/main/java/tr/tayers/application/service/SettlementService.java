package tr.tayers.application.service;

import java.time.LocalDate;
import java.util.List;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;
import tr.tayers.application.dto.BoundsDto;
import tr.tayers.application.dto.NearbySettlementDto;
import tr.tayers.application.dto.RawJson;
import tr.tayers.application.dto.RiskStandingDto;
import tr.tayers.application.dto.SettlementDetailDto;
import tr.tayers.application.dto.SettlementDetailDto.AccessInfo;
import tr.tayers.application.dto.SettlementDetailDto.FireInfo;
import tr.tayers.application.dto.SettlementDetailDto.SettlementInfo;
import tr.tayers.application.dto.SettlementMarkerDto;
import tr.tayers.application.dto.SettlementSurroundingsDto;
import tr.tayers.application.exception.ResourceNotFoundException;
import tr.tayers.domain.model.Bounds;
import tr.tayers.domain.model.FireAssessment;
import tr.tayers.domain.model.FireHistoryPolicy;
import tr.tayers.domain.model.NearbySettlement;
import tr.tayers.domain.model.SettlementMarker;
import tr.tayers.domain.model.SettlementProfile;
import tr.tayers.domain.model.Slug;
import tr.tayers.domain.model.SlugIndex;
import tr.tayers.domain.repository.FireHistoryRepository;
import tr.tayers.domain.repository.ProvinceRepository;
import tr.tayers.domain.repository.SettlementContextRepository;
import tr.tayers.domain.repository.SettlementRepository;

/** Adres adları bir il, ilçe ya da yerleşime uymayan istekler {@link ResourceNotFoundException} verir. */
@Service
@Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
public class SettlementService {

    static final int NEARBY_COUNT = 6;

    /** Köy ölçeğinde bağlam veren yollar; sokaklar ve tarla yolları gösterilmez. */
    static final List<String> MAP_ROAD_CLASSES =
            List.of("motorway", "trunk", "primary", "secondary", "tertiary", "unclassified");

    private final SettlementRepository settlementRepository;
    private final SettlementContextRepository contextRepository;
    private final FireHistoryRepository fireHistoryRepository;
    private final FireHistoryPolicy fireHistoryPolicy;
    private final SlugResolver slugs;

    public SettlementService(
            ProvinceRepository provinceRepository,
            SettlementRepository settlementRepository,
            SettlementContextRepository contextRepository,
            FireHistoryRepository fireHistoryRepository,
            FireHistoryPolicy fireHistoryPolicy) {
        this.settlementRepository = settlementRepository;
        this.contextRepository = contextRepository;
        this.fireHistoryRepository = fireHistoryRepository;
        this.fireHistoryPolicy = fireHistoryPolicy;
        this.slugs = new SlugResolver(provinceRepository);
    }

    public SettlementDetailDto getSettlement(String provinceSlug, String districtSlug, String settlementSlug) {
        Address address = resolve(provinceSlug, districtSlug, settlementSlug);
        SettlementProfile profile = settlementRepository.findProfile(address.id())
                .orElseThrow(() -> new ResourceNotFoundException("Yerleşim bulunamadı: " + settlementSlug));
        return new SettlementDetailDto(
                SettlementInfo.from(profile.settlement(), address.slug()),
                profile.status().name(),
                profile.accessResult().map(AccessInfo::from).orElse(null),
                profile.fireResult().map(fire -> FireInfo.from(fire, windowStart(fire))).orElse(null),
                profile.fireResult().map(fire -> nearbyFires(address.id(), fire)).orElse(null),
                contextRepository.findStanding(address.id()).map(RiskStandingDto::from).orElse(null),
                withAddresses(contextRepository.findNearest(address.id(), NEARBY_COUNT)));
    }

    public SettlementSurroundingsDto getSurroundings(
            String provinceSlug, String districtSlug, String settlementSlug) {
        long id = resolve(provinceSlug, districtSlug, settlementSlug).id();
        Bounds area = contextRepository.findMapArea(id);
        return new SettlementSurroundingsDto(
                BoundsDto.from(area),
                withAddresses(contextRepository.findSettlementsIn(area, id)),
                RawJson.of(contextRepository.findRoadsIn(area, id, MAP_ROAD_CLASSES)));
    }

    private Address resolve(String provinceSlug, String districtSlug, String settlementSlug) {
        String province = slugs.province(provinceSlug);
        String district = slugs.district(province, districtSlug);
        SlugIndex index = SlugIndex.of(settlementRepository.findNamesInDistrict(province, district));
        return SlugResolver.parse(settlementSlug)
                .flatMap(slug -> index.find(slug).map(id -> new Address(id, slug)))
                .orElseThrow(() -> new ResourceNotFoundException(
                        district + " ilçesinde yerleşim bulunamadı: " + settlementSlug));
    }

    private LocalDate windowStart(FireAssessment fire) {
        return fireHistoryPolicy.windowStart(fire.historyCutoff());
    }

    private RawJson nearbyFires(long settlementId, FireAssessment fire) {
        return RawJson.of(fireHistoryRepository.findNear(
                settlementId,
                fireHistoryPolicy.radiusM(),
                windowStart(fire),
                fire.historyCutoff(),
                fireHistoryPolicy.firmsSeries()));
    }

    private List<NearbySettlementDto> withAddresses(List<NearbySettlement> nearby) {
        SettlementSlugs settlementSlugs = new SettlementSlugs(settlementRepository);
        return nearby.stream()
                .map(near -> {
                    SettlementMarker marker = near.marker();
                    Slug slug = settlementSlugs.of(near.provinceName(), marker.districtName(), marker.id());
                    return new NearbySettlementDto(
                            SettlementMarkerDto.from(marker, slug),
                            Slug.of(near.provinceName()).value(),
                            near.distanceM());
                })
                .toList();
    }

    private record Address(long id, Slug slug) {
    }
}
