package tr.tayers.presentation;

/** Kırıcı bir değişiklik yeni bir sürüm yolu ister. */
public final class ApiPaths {

    public static final String API_V1 = "/api/v1";
    public static final String SYSTEM_STATUS = API_V1 + "/system/status";
    public static final String PROVINCES = API_V1 + "/provinces";
    public static final String PROVINCES_OVERVIEW = PROVINCES + "/overview";
    public static final String PROVINCE_MAP = PROVINCES + "/{provinceSlug}/map";
    public static final String PROVINCE_NEIGHBORS = PROVINCES + "/{provinceSlug}/neighbors";
    public static final String PROVINCE_ROADS = PROVINCES + "/{provinceSlug}/roads";
    public static final String PLACES = API_V1 + "/places";
    public static final String SETTLEMENT = API_V1 + "/settlements/{provinceSlug}/{districtSlug}/{settlementSlug}";
    public static final String SETTLEMENT_SURROUNDINGS = SETTLEMENT + "/surroundings";
    public static final String RISK_RULES = API_V1 + "/risk-rules";
    public static final String DATA_DATES = API_V1 + "/data-dates";
    public static final String TILE_SET = API_V1 + "/tiles/{name}";

    private ApiPaths() {
    }
}
