package tr.tayers.domain.model;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatIllegalArgumentException;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

class PlaceQueryTest {

    @Test
    void ignoresPunctuationTurkishLettersAndCase() {
        PlaceQuery query = PlaceQuery.parse("  DATÇA, Mesudiye ").orElseThrow();

        assertThat(query.words()).containsExactly("datca", "mesudiye");
        assertThat(query.phrase()).isEqualTo("datca mesudiye");
    }

    @ParameterizedTest
    @ValueSource(strings = {"", "  ", "a", "Ş", "?!", "شملوان"})
    void tooShortTextIsNotSearched(String text) {
        assertThat(PlaceQuery.parse(text)).isEmpty();
    }

    @Test
    void longTextIsCutToItsFirstSixWords() {
        assertThat(PlaceQuery.parse("bir iki üç dört beş altı yedi").orElseThrow().words())
                .containsExactly("bir", "iki", "uc", "dort", "bes", "alti");
    }

    @Test
    void needsAtLeastOneWord() {
        assertThatIllegalArgumentException().isThrownBy(() -> new PlaceQuery(List.of()));
    }

    @Test
    void ignoresWordsThatOnlyNameTheKindOfPlace() {
        assertThat(PlaceQuery.parse("Datça Mesudiye Köyü").orElseThrow().words()).containsExactly("datca", "mesudiye");
        assertThat(PlaceQuery.parse("köy").orElseThrow().words()).containsExactly("koy");
    }
}
