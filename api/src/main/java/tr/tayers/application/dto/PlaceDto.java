package tr.tayers.application.dto;

import tr.tayers.domain.model.Place;
import tr.tayers.domain.model.Slug;

/** Alanların anlamı {@link Place} ile aynıdır. */
public record PlaceDto(
        String kind,
        String name,
        String slug,
        String provinceName,
        String provinceSlug,
        String districtName,
        String districtSlug,
        Integer population,
        String riskClass) {

    public static PlaceDto from(Place place, Slug slug) {
        String district = place.districtName();
        return new PlaceDto(
                place.kind().name(),
                place.name(),
                slug.value(),
                place.provinceName(),
                Slug.of(place.provinceName()).value(),
                district,
                district == null ? null : Slug.of(district).value(),
                place.population(),
                place.riskClass());
    }
}
