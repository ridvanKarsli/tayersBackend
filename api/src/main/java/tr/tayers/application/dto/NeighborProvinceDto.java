package tr.tayers.application.dto;

import tr.tayers.domain.model.NeighborProvince;

public record NeighborProvinceDto(String name, String slug, CoordinateDto labelPoint, RawJson boundary) {

    public static NeighborProvinceDto from(NeighborProvince province) {
        return new NeighborProvinceDto(
                province.name(),
                province.slug().value(),
                CoordinateDto.from(province.labelPoint()),
                RawJson.of(province.boundary()));
    }
}
