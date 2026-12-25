package tr.tayers.domain.model;

public enum SettlementKind {
    VILLAGE,
    NEIGHBORHOOD,

    /** Köy ya da mahalle olarak kaydı ve nüfusu olmayan yer: mezra, yayla. */
    HAMLET;

    /** @param registered nüfus kaydındaki tür ({@code köy}, {@code mahalle}); kaydı yoksa {@code null} */
    public static SettlementKind of(String registered) {
        return switch (registered) {
            case null -> HAMLET;
            case "köy" -> VILLAGE;
            case "mahalle" -> NEIGHBORHOOD;
            default -> throw new IllegalArgumentException("Bilinmeyen yerleşim türü: " + registered);
        };
    }
}
