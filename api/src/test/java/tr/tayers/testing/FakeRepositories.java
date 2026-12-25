package tr.tayers.testing;

import java.time.Instant;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.stream.Stream;
import tr.tayers.domain.model.AccessAssessment;
import tr.tayers.domain.model.AssessmentStatus;
import tr.tayers.domain.model.Bounds;
import tr.tayers.domain.model.Coordinate;
import tr.tayers.domain.model.District;
import tr.tayers.domain.model.ExitRoute;
import tr.tayers.domain.model.FireAssessment;
import tr.tayers.domain.model.FirmsSeries;
import tr.tayers.domain.model.GeoJson;
import tr.tayers.domain.model.NamedSettlement;
import tr.tayers.domain.model.NearbySettlement;
import tr.tayers.domain.model.NeighborProvince;
import tr.tayers.domain.model.Place;
import tr.tayers.domain.model.PlaceQuery;
import tr.tayers.domain.model.Province;
import tr.tayers.domain.model.ProvinceOverview;
import tr.tayers.domain.model.RiskBreakdown;
import tr.tayers.domain.model.RiskStanding;
import tr.tayers.domain.model.Settlement;
import tr.tayers.domain.model.SettlementKind;
import tr.tayers.domain.model.SettlementMarker;
import tr.tayers.domain.model.SettlementProfile;
import tr.tayers.domain.repository.FireHistoryRepository;
import tr.tayers.domain.repository.PlaceRepository;
import tr.tayers.domain.repository.ProvinceRepository;
import tr.tayers.domain.repository.SettlementContextRepository;
import tr.tayers.domain.repository.SettlementRepository;

/**
 * Veritabanı yerine bellekteki küçük bir ülke: Muğla (Datça, Menteşe) ve komşusu Aydın (Çine). Menteşe'de aynı
 * adlı iki yerleşim ve adı Latin harfi içermeyen bir mezra vardır.
 */
public final class FakeRepositories {

    public static final GeoJson AREA = new GeoJson("{\"type\":\"MultiPolygon\",\"coordinates\":[]}");
    public static final GeoJson LINE =
            new GeoJson("{\"type\":\"LineString\",\"coordinates\":[[27.5,36.7],[27.6,36.7]]}");
    public static final GeoJson POINTS = new GeoJson("{\"type\":\"MultiPoint\",\"coordinates\":[[27.6,36.7]]}");
    public static final GeoJson FEATURES = new GeoJson("{\"type\":\"FeatureCollection\",\"features\":[]}");
    public static final Instant COMPUTED_AT = Instant.parse("2026-10-31T06:00:00Z");
    public static final LocalDate CUTOFF = LocalDate.of(2026, 10, 31);

    private static final Coordinate POINT = new Coordinate(27.57, 36.70);
    private static final Bounds BOX = new Bounds(27.2, 36.3, 29.7, 37.5);

    private FakeRepositories() {
    }

    public static final class Provinces implements ProvinceRepository {

        public final List<String> roadRequests = new ArrayList<>();

        @Override
        public List<Province> findAll() {
            return List.of(new Province("Aydın", 1, BOX), new Province("Muğla", 4, BOX));
        }

        @Override
        public List<String> findNames() {
            return findAll().stream().map(Province::name).toList();
        }

        @Override
        public Optional<Province> findByName(String name) {
            return findAll().stream().filter(province -> province.name().equals(name)).findFirst();
        }

        @Override
        public GeoJson findBoundary(String provinceName) {
            return AREA;
        }

        @Override
        public Optional<Instant> findLastUpdate(String provinceName) {
            return "Muğla".equals(provinceName) ? Optional.of(COMPUTED_AT) : Optional.empty();
        }

        @Override
        public List<ProvinceOverview> findOverview() {
            return List.of(new ProvinceOverview(
                    "Muğla", 3, 1, 1, 1, 2, new ProvinceOverview.RiskCounts(0, 0, 0, 1), 991, AREA, POINT));
        }

        @Override
        public List<String> findDistrictNames(String provinceName) {
            return "Muğla".equals(provinceName) ? List.of("Datça", "Menteşe") : List.of("Çine");
        }

        @Override
        public List<District> findDistricts(String provinceName) {
            return findDistrictNames(provinceName).stream().map(name -> new District(name, AREA, POINT)).toList();
        }

        @Override
        public List<NeighborProvince> findNeighbors(String provinceName) {
            return findNames().stream()
                    .filter(name -> !name.equals(provinceName))
                    .map(name -> new NeighborProvince(name, AREA, POINT))
                    .toList();
        }

        @Override
        public GeoJson findMainRoads(String provinceName, List<String> roadClasses) {
            roadRequests.add(provinceName + ":" + String.join(",", roadClasses));
            return FEATURES;
        }
    }

    public static final class Settlements implements SettlementRepository {

        public static final SettlementMarker MESUDIYE = new SettlementMarker(
                1, "Mesudiye", SettlementKind.NEIGHBORHOOD, "Datça", POINT, 991, 1, 82.96, "Çok yüksek",
                AssessmentStatus.SCORED);
        public static final SettlementMarker IKIZCE_2 = uncomputed(2, "İkizce", "Menteşe");
        public static final SettlementMarker IKIZCE_3 = uncomputed(3, "İkizce", "Menteşe");
        public static final SettlementMarker ARABIC_NAME = uncomputed(26178, "شملوان", "Menteşe");
        public static final SettlementMarker KABALAR = uncomputed(5, "Kabalar", "Çine");

        private static final Map<String, List<SettlementMarker>> MARKERS = Map.of(
                "Muğla", List.of(MESUDIYE, IKIZCE_2, IKIZCE_3, ARABIC_NAME),
                "Aydın", List.of(KABALAR));

        public final Map<Long, SettlementProfile> profiles = new HashMap<>();
        public final List<String> nameRequests = new ArrayList<>();

        public Settlements() {
            profiles.put(1L, scored());
            Stream.of(IKIZCE_2, IKIZCE_3, ARABIC_NAME).forEach(
                    marker -> profiles.put(marker.id(), new SettlementProfile(settlement(marker), null, null)));
        }

        @Override
        public List<SettlementMarker> findMarkers(String provinceName) {
            return MARKERS.getOrDefault(provinceName, List.of());
        }

        @Override
        public List<NamedSettlement> findNamesInDistrict(String provinceName, String districtName) {
            nameRequests.add(provinceName + "/" + districtName);
            return findMarkers(provinceName).stream()
                    .filter(marker -> marker.districtName().equals(districtName))
                    .map(SettlementMarker::named)
                    .toList();
        }

        @Override
        public Optional<SettlementProfile> findProfile(long settlementId) {
            return Optional.ofNullable(profiles.get(settlementId));
        }

        private static SettlementMarker uncomputed(long id, String name, String district) {
            return new SettlementMarker(
                    id, name, SettlementKind.HAMLET, district, POINT, null, null, null, null,
                    AssessmentStatus.NOT_COMPUTED);
        }

        private static Settlement settlement(SettlementMarker marker) {
            return new Settlement(
                    marker.id(), marker.name(), marker.kind(), "Muğla", marker.districtName(), false,
                    marker.population(), null, POINT, AREA);
        }

        private static SettlementProfile scored() {
            Settlement settlement = new Settlement(
                    1, "Mesudiye", SettlementKind.NEIGHBORHOOD, "Muğla", "Datça", true, 991, 367, POINT, AREA);
            AccessAssessment access = new AccessAssessment(
                    1, 1, 3, true,
                    List.of(new ExitRoute(
                            1, 18672, 0.9, 0.1, 81.1, List.of("İskele"), "Yaka", 0, List.of(), 12, LINE, null)),
                    POINTS, null, COMPUTED_AT, false, true);
            FireAssessment fire = new FireAssessment(
                    0.89, true, true, 0.9, 20, CUTOFF, 85.28, "Çok yüksek",
                    new RiskBreakdown(45.0, 22.5, 10.0, 4.45, 3.33), COMPUTED_AT);
            return new SettlementProfile(settlement, access, fire);
        }
    }

    public static final class SettlementContexts implements SettlementContextRepository {

        public final List<String> roadRequests = new ArrayList<>();

        @Override
        public Optional<RiskStanding> findStanding(long settlementId) {
            List<Integer> distribution = new ArrayList<>(Collections.nCopies(RiskStanding.BINS, 0));
            distribution.set(17, 1);
            return settlementId == 1 ? Optional.of(new RiskStanding(1, 1, 1, 1, distribution)) : Optional.empty();
        }

        @Override
        public List<NearbySettlement> findNearest(long settlementId, int limit) {
            return List.of(
                    new NearbySettlement(Settlements.IKIZCE_3, "Muğla", 1200),
                    new NearbySettlement(Settlements.KABALAR, "Aydın", 4300.5));
        }

        @Override
        public Bounds findMapArea(long settlementId) {
            return new Bounds(27.4, 36.6, 27.8, 36.8);
        }

        @Override
        public List<NearbySettlement> findSettlementsIn(Bounds area, long settlementId) {
            return findNearest(settlementId, Integer.MAX_VALUE);
        }

        @Override
        public GeoJson findRoadsIn(Bounds area, long settlementId, List<String> roadClasses) {
            roadRequests.add(settlementId + ":" + String.join(",", roadClasses));
            return FEATURES;
        }
    }

    public static final class FireHistory implements FireHistoryRepository {

        public final List<String> requests = new ArrayList<>();

        @Override
        public GeoJson findNear(
                long settlementId, double radiusM, LocalDate from, LocalDate to, FirmsSeries series) {
            requests.add(settlementId + ":" + radiusM + ":" + from + ":" + to + ":" + series.products());
            return FEATURES;
        }
    }

    public static final class Places implements PlaceRepository {

        public final List<Place> results = new ArrayList<>();
        public final List<String> requests = new ArrayList<>();

        @Override
        public List<Place> search(PlaceQuery query, int limit) {
            requests.add(query.phrase() + ":" + limit);
            return results;
        }
    }
}
