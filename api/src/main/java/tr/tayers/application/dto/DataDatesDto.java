package tr.tayers.application.dto;

import java.time.Instant;
import java.time.LocalDate;
import tr.tayers.domain.model.DataDates;

/** Alanların anlamı {@link DataDates} ile aynıdır. */
public record DataDatesDto(Instant resultsAt, Instant roadsAt, LocalDate firesUntil, Integer populationYear,
                           Integer registeredPlaces) {

    public static DataDatesDto from(DataDates dates) {
        return new DataDatesDto(dates.resultsAt(), dates.roadsAt(), dates.firesUntil(), dates.populationYear(),
                dates.registeredPlaces());
    }
}
