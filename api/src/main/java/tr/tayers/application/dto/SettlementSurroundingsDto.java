package tr.tayers.application.dto;

import java.util.List;

/**
 * @param area        haritada gezilebilen alan
 * @param settlements alandaki öteki yerleşimler, yakından uzağa
 * @param roads       alandaki yollar ({@code FeatureCollection})
 */
public record SettlementSurroundingsDto(BoundsDto area, List<NearbySettlementDto> settlements, RawJson roads) {

    public SettlementSurroundingsDto {
        settlements = List.copyOf(settlements);
    }
}
