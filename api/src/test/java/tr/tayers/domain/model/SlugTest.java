package tr.tayers.domain.model;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatIllegalArgumentException;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.junit.jupiter.params.provider.ValueSource;

class SlugTest {

    @ParameterizedTest
    @CsvSource({
        "Muğla, mugla",
        "Menteşe, mentese",
        "Yeniköy (Yerkesik), yenikoy-yerkesik",
        "İKİZCE, ikizce",
        "Çakırlar, cakirlar",
        "  Eski   Datça  , eski-datca",
        "Kâzım Karabekir, kazim-karabekir",
        "Hacı-Ömer'ler, haci-omer-ler"
    })
    void turkishNamesBecomeAsciiSlugs(String name, String expected) {
        assertThat(Slug.of(name).value()).isEqualTo(expected);
    }

    @ParameterizedTest
    @ValueSource(strings = {"", "Muğla", "a--b", "-a", "a b", "A"})
    void rejectsInvalidValues(String value) {
        assertThatIllegalArgumentException().isThrownBy(() -> new Slug(value));
    }

    @ParameterizedTest
    @ValueSource(strings = {"", " () ", "شملوان"})
    void textWithoutLatinLettersHasNoSlug(String text) {
        assertThat(Slug.tryOf(text)).isEmpty();
        assertThatIllegalArgumentException().isThrownBy(() -> Slug.of(text));
    }

    @Test
    void suffixDistinguishesSameNames() {
        assertThat(Slug.of("İkizce").withSuffix(42)).isEqualTo(new Slug("ikizce-42"));
    }
}
