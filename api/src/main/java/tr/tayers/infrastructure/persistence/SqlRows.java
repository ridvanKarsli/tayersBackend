package tr.tayers.infrastructure.persistence;

import java.sql.Array;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.Arrays;
import java.util.List;
import tr.tayers.domain.model.GeoJson;

final class SqlRows {

    private SqlRows() {
    }

    static Integer integer(ResultSet rs, String column) throws SQLException {
        return rs.getObject(column, Integer.class);
    }

    static Double decimal(ResultSet rs, String column) throws SQLException {
        return rs.getObject(column, Double.class);
    }

    static Boolean bool(ResultSet rs, String column) throws SQLException {
        return rs.getObject(column, Boolean.class);
    }

    static Instant instant(ResultSet rs, String column) throws SQLException {
        Timestamp timestamp = rs.getTimestamp(column);
        return timestamp == null ? null : timestamp.toInstant();
    }

    /** Dizi yoksa boş liste. */
    static List<String> texts(ResultSet rs, String column) throws SQLException {
        Array array = rs.getArray(column);
        return array == null ? List.of() : List.of((String[]) array.getArray());
    }

    /** Dizi yoksa boş liste. */
    static List<Integer> numbers(ResultSet rs, String column) throws SQLException {
        Array array = rs.getArray(column);
        return array == null
                ? List.of()
                : Arrays.stream((Number[]) array.getArray()).map(Number::intValue).toList();
    }

    static GeoJson geoJson(ResultSet rs, String column) throws SQLException {
        String json = rs.getString(column);
        return json == null ? null : new GeoJson(json);
    }
}
