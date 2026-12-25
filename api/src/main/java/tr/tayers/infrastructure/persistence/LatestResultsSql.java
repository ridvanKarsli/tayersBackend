package tr.tayers.infrastructure.persistence;

/** {@code s} takma adlı yerleşime bugün geçerli sonuçlarını bağlayan SQL parçaları. */
final class LatestResultsSql {

    /** Son erişim sonucu ({@code a}). */
    static final String ACCESS = """
            LEFT JOIN LATERAL (
                SELECT * FROM settlement_access
                 WHERE settlement_id = s.id
                 ORDER BY computed_at DESC
                 LIMIT 1
            ) a ON TRUE
            """;

    /**
     * Son erişim ({@code a}) ve yangın ({@code f}) sonucu. Yol ağı yenilenince çıkış sayısı hemen, puan yangın
     * modülü çalışınca değişir; arada puan eski çıkış sayısına aittir ve yok sayılır.
     */
    static final String ACCESS_AND_FIRE = ACCESS + """
            LEFT JOIN LATERAL (
                SELECT * FROM fire_exposure
                 WHERE settlement_id = s.id
                 ORDER BY computed_at DESC
                 LIMIT 1
            ) f ON f.scored_exits IS NOT DISTINCT FROM a.node_disjoint_exits
            """;

    /** Son erişim sonucunun çıkış yolları ({@code x}); {@code a} bağlandıktan sonra kullanılır. */
    static final String EXIT_PATHS = """
            LEFT JOIN settlement_exit_paths x
              ON x.settlement_id = s.id AND x.data_version = a.data_version AND x.config_version = a.config_version
            """;

    private LatestResultsSql() {
    }
}
