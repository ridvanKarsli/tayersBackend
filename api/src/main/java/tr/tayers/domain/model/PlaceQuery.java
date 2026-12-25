package tr.tayers.domain.model;

import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;

/**
 * Yer araması. "Datça, Mesudiye" ile "mesudiye datca" aynı yeri bulur: sözcüklerin sırası, Türkçe harfler ve
 * büyük-küçük harf farkı önemsizdir. Yerin türünü söyleyen sözcükler ("köyü", "mahallesi") atlanır.
 *
 * @param words yalnızca {@code a-z} ve {@code 0-9} içerir
 */
public record PlaceQuery(List<String> words) {

    private static final int MIN_LETTERS = 2;
    private static final int MAX_WORDS = 6;
    private static final Set<String> KIND_WORDS = Set.of("koy", "koyu", "mahalle", "mahallesi", "mah");

    public PlaceQuery {
        words = List.copyOf(Objects.requireNonNull(words, "words"));
        if (words.isEmpty()) {
            throw new IllegalArgumentException("Aranacak sözcük yok.");
        }
    }

    /** Metin aranamayacak kadar kısaysa boş. */
    public static Optional<PlaceQuery> parse(String text) {
        return Slug.tryOf(text)
                .map(Slug::value)
                .filter(slug -> slug.length() >= MIN_LETTERS)
                .map(slug -> new PlaceQuery(withoutKindWords(Arrays.stream(slug.split("-")).limit(MAX_WORDS).toList())));
    }

    /** Yalnız "köy" yazılmışsa aranan odur ("Köyceğiz" yazılmaya başlanmış olabilir). */
    private static List<String> withoutKindWords(List<String> words) {
        List<String> names = words.stream().filter(word -> !KIND_WORDS.contains(word)).toList();
        return names.isEmpty() ? words : names;
    }

    public String phrase() {
        return String.join(" ", words);
    }
}
