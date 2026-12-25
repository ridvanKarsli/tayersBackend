package tr.tayers.application.dto;

import tr.tayers.domain.model.District;

public record DistrictDto(String name, String slug, CoordinateDto labelPoint, RawJson boundary) {

    public static DistrictDto from(District district) {
        return new DistrictDto(
                district.name(),
                district.slug().value(),
                CoordinateDto.from(district.labelPoint()),
                RawJson.of(district.boundary()));
    }
}
