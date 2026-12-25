package tr.tayers.domain.model;

import java.time.Instant;
import java.time.LocalDate;

/**
 * Yayımdaki sonuçların dayandığı verinin tarihleri; yüklenmemiş verininki {@code null}.
 *
 * @param resultsAt      puanların en son hesaplandığı an
 * @param roadsAt        yol verisinin en son alındığı an
 * @param firesUntil     sayılan son yangın gününün ertesi günü
 * @param populationYear nüfusun ait olduğu yıl
 * @param registeredPlaces o yılın resmî listesindeki köy ve mahalle sayısı; bir kısmı haritada bulunamaz
 */
public record DataDates(Instant resultsAt, Instant roadsAt, LocalDate firesUntil, Integer populationYear,
                        Integer registeredPlaces) {
}
