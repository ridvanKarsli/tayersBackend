package tr.tayers.domain.model;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatIllegalArgumentException;

import java.util.List;
import org.junit.jupiter.api.Test;

class SlugIndexTest {

    @Test
    void uniqueNamesKeepThePlainSlug() {
        SlugIndex index = SlugIndex.of(List.of(new NamedSettlement(1, "Yeniköy"), new NamedSettlement(2, "İkizce")));

        assertThat(index.slugOf(1)).isEqualTo(new Slug("yenikoy"));
        assertThat(index.find(new Slug("yenikoy"))).contains(1L);
    }

    @Test
    void everySettlementSharingASlugGetsItsIdSoNoneStealsTheOthersAddress() {
        SlugIndex index = SlugIndex.of(List.of(new NamedSettlement(2, "İkizce"), new NamedSettlement(3, "Ikizce")));

        assertThat(index.slugOf(2)).isEqualTo(new Slug("ikizce-2"));
        assertThat(index.slugOf(3)).isEqualTo(new Slug("ikizce-3"));
        assertThat(index.find(new Slug("ikizce"))).isEmpty();
        assertThat(index.find(new Slug("ikizce-3"))).contains(3L);
    }

    @Test
    void nameWithoutLatinLettersDoesNotCloseTheDistrict() {
        SlugIndex index = SlugIndex.of(List.of(new NamedSettlement(26178, "شملوان"), new NamedSettlement(7, "Uslu")));

        assertThat(index.slugOf(26178)).isEqualTo(new Slug("yerlesim-26178"));
        assertThat(index.find(new Slug("yerlesim-26178"))).contains(26178L);
        assertThat(index.slugOf(7)).isEqualTo(new Slug("uslu"));
    }

    @Test
    void nameThatLooksLikeANumberedAddressIsNumberedToo() {
        List<NamedSettlement> settlements = List.of(
                new NamedSettlement(12, "İkizce"),
                new NamedSettlement(57, "İkizce"),
                new NamedSettlement(90, "İkizce 57"),
                new NamedSettlement(91, "İkizce 57 90"));

        SlugIndex index = SlugIndex.of(settlements);

        assertThat(index.slugOf(57)).isEqualTo(new Slug("ikizce-57"));
        assertThat(index.slugOf(90)).isEqualTo(new Slug("ikizce-57-90"));
        assertThat(settlements).allSatisfy(s -> assertThat(index.find(index.slugOf(s.id()))).contains(s.id()));
    }

    @Test
    void unknownSettlementIsAnError() {
        assertThatIllegalArgumentException().isThrownBy(() -> SlugIndex.of(List.of()).slugOf(99));
    }
}
