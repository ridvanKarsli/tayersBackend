package tr.tayers.infrastructure.persistence;

import static tr.tayers.infrastructure.persistence.SqlRows.bool;
import static tr.tayers.infrastructure.persistence.SqlRows.decimal;
import static tr.tayers.infrastructure.persistence.SqlRows.integer;

import java.sql.ResultSet;
import java.sql.SQLException;
import tr.tayers.domain.model.AssessmentStatus;
import tr.tayers.domain.model.Coordinate;
import tr.tayers.domain.model.SettlementKind;
import tr.tayers.domain.model.SettlementMarker;

/** İl haritası ile yakındaki yerleşimlerin ortak sütunları. */
final class SettlementMarkerRow {

    private static final String COLUMNS = """
            SELECT s.id, s.name, s.tuik_kind, d.name AS district, p.name AS province,
                   ST_X(s.point) AS lon, ST_Y(s.point) AS lat, s.pop_registered,
                   a.settlement_id IS NOT NULL AS has_access, a.node_disjoint_exits,
                   f.settlement_id IS NOT NULL AS has_fire, f.forest_contact, f.risk_score, f.risk_class
            """;

    private static final String TABLES = """
              FROM settlements s
              JOIN admin_areas p ON p.id = s.province_id AND p.level = 'province'
              JOIN admin_areas d ON d.id = s.district_id
            """ + LatestResultsSql.ACCESS_AND_FIRE;

    static final String SELECT = COLUMNS + TABLES;

    /** {@code own} takma adlı tek satırlık noktaya uzaklıkla ({@code distance_m}). */
    static final String SELECT_WITH_DISTANCE =
            COLUMNS + ", ST_DistanceSphere(s.point, own.point) AS distance_m\n" + TABLES + " CROSS JOIN own\n";

    private SettlementMarkerRow() {
    }

    static SettlementMarker map(ResultSet rs) throws SQLException {
        Integer exits = integer(rs, "node_disjoint_exits");
        Double score = decimal(rs, "risk_score");
        AssessmentStatus status = AssessmentStatus.of(
                rs.getBoolean("has_access"),
                exits != null,
                rs.getBoolean("has_fire"),
                Boolean.TRUE.equals(bool(rs, "forest_contact")),
                score != null);
        return new SettlementMarker(
                rs.getLong("id"),
                rs.getString("name"),
                SettlementKind.of(rs.getString("tuik_kind")),
                rs.getString("district"),
                new Coordinate(rs.getDouble("lon"), rs.getDouble("lat")),
                integer(rs, "pop_registered"),
                exits,
                score,
                rs.getString("risk_class"),
                status);
    }
}
