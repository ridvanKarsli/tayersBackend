package tr.tayers.application.dto;

import tr.tayers.domain.model.Coordinate;

public record CoordinateDto(double lon, double lat) {

    public static CoordinateDto from(Coordinate coordinate) {
        return new CoordinateDto(coordinate.lon(), coordinate.lat());
    }
}
