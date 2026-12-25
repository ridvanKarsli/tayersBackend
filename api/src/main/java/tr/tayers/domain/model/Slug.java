package tr.tayers.domain.model;

import java.text.Normalizer;
import java.util.Locale;
import java.util.Objects;
import java.util.Optional;
import java.util.regex.Pattern;

/**
 * Adres çubuğundaki ad: "Yeniköy (Yerkesik)" → {@code yenikoy-yerkesik}. Kural, veritabanındaki
 * {@code search_key} işleviyle aynı olmalıdır; aramada ikisi karşılaştırılır.
 */
public record Slug(String value) {

    private static final Pattern VALID = Pattern.compile("[a-z0-9]+(-[a-z0-9]+)*");
    private static final Pattern SEPARATORS = Pattern.compile("[^a-z0-9]+");
    private static final Pattern COMBINING_MARKS = Pattern.compile("\\p{M}+");

    public Slug {
        Objects.requireNonNull(value, "value");
        if (!VALID.matcher(value).matches()) {
            throw new IllegalArgumentException("Geçersiz adres adı: '" + value + "'");
        }
    }

    /** @throws IllegalArgumentException metinde Latin harfi ya da rakam yoksa */
    public static Slug of(String text) {
        return tryOf(text)
                .orElseThrow(() -> new IllegalArgumentException("Adres adı üretilemedi: '" + text + "'"));
    }

    /** Metinde Latin harfi ya da rakam yoksa boş. */
    public static Optional<Slug> tryOf(String text) {
        Objects.requireNonNull(text, "text");
        String ascii = text
                .replace('ı', 'i').replace('İ', 'i')
                .replace('ğ', 'g').replace('Ğ', 'g')
                .replace('ş', 's').replace('Ş', 's')
                .replace('ç', 'c').replace('Ç', 'c')
                .replace('ö', 'o').replace('Ö', 'o')
                .replace('ü', 'u').replace('Ü', 'u');
        String withoutMarks = COMBINING_MARKS.matcher(Normalizer.normalize(ascii, Normalizer.Form.NFD))
                .replaceAll("");
        String joined = SEPARATORS.matcher(withoutMarks.toLowerCase(Locale.ROOT)).replaceAll("-");
        String trimmed = joined.replaceAll("^-+|-+$", "");
        return trimmed.isEmpty() ? Optional.empty() : Optional.of(new Slug(trimmed));
    }

    /** Aynı adlı yerleşimleri ayıran biçim: {@code ikizce-1234}. */
    public Slug withSuffix(long id) {
        return new Slug(value + "-" + id);
    }

    @Override
    public String toString() {
        return value;
    }
}
