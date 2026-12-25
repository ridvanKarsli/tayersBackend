package tr.tayers.domain.model;

import java.util.Collection;
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.function.Function;
import java.util.stream.Collectors;

/**
 * Bir ilçedeki yerleşimlerin adres adları; her yerleşimin adresi tektir.
 *
 * <p>Aynı adı taşıyanların hepsine kimlik eklenir ({@code ikizce-12}, {@code ikizce-57}): adresler eklenme
 * sırasına bağlı olmaz, biri ötekinin adresini almaz. Adında Latin harfi olmayan yer {@code yerlesim-12} olur;
 * tek bir ad bütün ilçeyi erişilmez kılmamalıdır.
 */
public final class SlugIndex {

    private static final Slug NAMELESS = new Slug("yerlesim");

    private final Map<Long, Slug> slugById;
    private final Map<Slug, Long> idBySlug;

    private SlugIndex(Map<Long, Slug> slugById) {
        this.slugById = Map.copyOf(slugById);
        this.idBySlug = slugById.entrySet().stream()
                .collect(Collectors.toUnmodifiableMap(Map.Entry::getValue, Map.Entry::getKey));
    }

    public static SlugIndex of(Collection<NamedSettlement> settlements) {
        Map<Long, Slug> plain = settlements.stream()
                .collect(Collectors.toMap(NamedSettlement::id, s -> Slug.tryOf(s.name()).orElse(NAMELESS)));
        Map<Slug, Long> counts = plain.values().stream()
                .collect(Collectors.groupingBy(Function.identity(), Collectors.counting()));
        // "İkizce 57" adlı bir yer, kimliği 57 olan "İkizce" ile aynı adrese düşmesin.
        Set<Slug> numbered = plain.entrySet().stream()
                .map(entry -> entry.getValue().withSuffix(entry.getKey()))
                .collect(Collectors.toSet());
        Map<Long, Slug> slugs = new HashMap<>();
        plain.forEach((id, slug) -> {
            boolean ambiguous = counts.get(slug) > 1 || slug.equals(NAMELESS) || numbered.contains(slug);
            slugs.put(id, ambiguous ? slug.withSuffix(id) : slug);
        });
        return new SlugIndex(slugs);
    }

    public Slug slugOf(long id) {
        Slug slug = slugById.get(id);
        if (slug == null) {
            throw new IllegalArgumentException("Dizinde olmayan yerleşim: " + id);
        }
        return slug;
    }

    public Optional<Long> find(Slug slug) {
        return Optional.ofNullable(idBySlug.get(slug));
    }
}
