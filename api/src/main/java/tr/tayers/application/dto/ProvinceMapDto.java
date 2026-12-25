package tr.tayers.application.dto;

import java.time.Instant;
import java.util.List;

/**
 * @param updatedAt puanların en son hesaplandığı an; hiç hesaplanmadıysa {@code null}
 * @param boundary  ilin kendi sınırı
 */
public record ProvinceMapDto(
        ProvinceDto province,
        Instant updatedAt,
        RawJson boundary,
        List<DistrictDto> districts,
        List<SettlementMarkerDto> settlements) {

    public ProvinceMapDto {
        districts = List.copyOf(districts);
        settlements = List.copyOf(settlements);
    }
}
