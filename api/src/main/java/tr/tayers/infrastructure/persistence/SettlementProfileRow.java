package tr.tayers.infrastructure.persistence;

import static tr.tayers.infrastructure.persistence.SqlRows.bool;
import static tr.tayers.infrastructure.persistence.SqlRows.decimal;
import static tr.tayers.infrastructure.persistence.SqlRows.geoJson;
import static tr.tayers.infrastructure.persistence.SqlRows.instant;
import static tr.tayers.infrastructure.persistence.SqlRows.integer;

import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.LocalDate;
import java.util.List;
import tr.tayers.domain.model.AccessAssessment;
import tr.tayers.domain.model.Coordinate;
import tr.tayers.domain.model.ExitRoute;
import tr.tayers.domain.model.FireAssessment;
import tr.tayers.domain.model.RiskBreakdown;
import tr.tayers.domain.model.Settlement;
import tr.tayers.domain.model.SettlementKind;
import tr.tayers.domain.model.SettlementProfile;

final class SettlementProfileRow {

    static final String SELECT = """
            SELECT s.id, s.name, s.tuik_kind, p.name AS province, d.name AS district,
                   s.match_status = 'fuzzy' AS approximate_match, s.pop_registered, s.households_est,
                   ST_X(s.point) AS lon, ST_Y(s.point) AS lat, ST_AsGeoJSON(s.footprint, 6) AS footprint,
                   a.settlement_id IS NOT NULL AS has_access, a.edge_disjoint_exits, a.node_disjoint_exits,
                   a.cova_required_exits, a.cova_deficit, a.location_doubt, a.roads_unmapped,
                   a.computed_at AS access_at,
                   (SELECT ST_AsGeoJSON(ST_Collect(n.geom), 6)
                      FROM road_nodes n
                     WHERE n.province_id = s.province_id AND n.id = ANY (a.critical_node_ids)) AS critical_nodes,
                   (SELECT ST_AsGeoJSON(ST_Collect(e.geom), 6)
                      FROM road_edges e
                     WHERE e.id = ANY (a.critical_edge_ids)) AS critical_edges,
                   f.settlement_id IS NOT NULL AS has_fire, f.forest_ratio_1km, f.forest_near_edge,
                   f.forest_contact, f.exit_forest_ratio, f.fires_10y_count, f.history_cutoff, f.risk_score,
                   f.risk_class, f.computed_at AS fire_at,
                   (f.risk_components->>'exits')::double precision AS part_exits,
                   (f.risk_components->>'exit_forest')::double precision AS part_exit_forest,
                   (f.risk_components->>'capacity')::double precision AS part_capacity,
                   (f.risk_components->>'surroundings')::double precision AS part_surroundings,
                   (f.risk_components->>'history')::double precision AS part_history
              FROM settlements s
              JOIN admin_areas p ON p.id = s.province_id
              JOIN admin_areas d ON d.id = s.district_id
            """ + LatestResultsSql.ACCESS_AND_FIRE;

    private SettlementProfileRow() {
    }

    static SettlementProfile map(ResultSet rs, List<ExitRoute> exits) throws SQLException {
        return new SettlementProfile(
                settlement(rs),
                rs.getBoolean("has_access") ? access(rs, exits) : null,
                rs.getBoolean("has_fire") ? fire(rs) : null);
    }

    private static Settlement settlement(ResultSet rs) throws SQLException {
        return new Settlement(
                rs.getLong("id"),
                rs.getString("name"),
                SettlementKind.of(rs.getString("tuik_kind")),
                rs.getString("province"),
                rs.getString("district"),
                rs.getBoolean("approximate_match"),
                integer(rs, "pop_registered"),
                integer(rs, "households_est"),
                new Coordinate(rs.getDouble("lon"), rs.getDouble("lat")),
                geoJson(rs, "footprint"));
    }

    private static AccessAssessment access(ResultSet rs, List<ExitRoute> exits) throws SQLException {
        return new AccessAssessment(
                integer(rs, "edge_disjoint_exits"),
                integer(rs, "node_disjoint_exits"),
                integer(rs, "cova_required_exits"),
                bool(rs, "cova_deficit"),
                exits,
                geoJson(rs, "critical_nodes"),
                geoJson(rs, "critical_edges"),
                instant(rs, "access_at"),
                rs.getBoolean("location_doubt"),
                rs.getBoolean("roads_unmapped"));
    }

    private static FireAssessment fire(ResultSet rs) throws SQLException {
        return new FireAssessment(
                decimal(rs, "forest_ratio_1km"),
                bool(rs, "forest_near_edge"),
                rs.getBoolean("forest_contact"),
                decimal(rs, "exit_forest_ratio"),
                integer(rs, "fires_10y_count"),
                rs.getObject("history_cutoff", LocalDate.class),
                decimal(rs, "risk_score"),
                rs.getString("risk_class"),
                riskBreakdown(rs),
                instant(rs, "fire_at"));
    }

    private static RiskBreakdown riskBreakdown(ResultSet rs) throws SQLException {
        Double exits = decimal(rs, "part_exits");
        return exits == null ? null : new RiskBreakdown(
                exits,
                decimal(rs, "part_exit_forest"),
                decimal(rs, "part_capacity"),
                decimal(rs, "part_surroundings"),
                decimal(rs, "part_history"));
    }
}
