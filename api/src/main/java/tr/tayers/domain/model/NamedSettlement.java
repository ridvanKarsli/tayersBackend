package tr.tayers.domain.model;

import java.util.Objects;

public record NamedSettlement(long id, String name) {

    public NamedSettlement {
        Objects.requireNonNull(name, "name");
    }
}
