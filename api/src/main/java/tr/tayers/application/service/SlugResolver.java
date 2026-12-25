package tr.tayers.application.service;

import java.util.List;
import java.util.Optional;
import tr.tayers.application.exception.ResourceNotFoundException;
import tr.tayers.domain.model.Slug;
import tr.tayers.domain.repository.ProvinceRepository;

/** Adresteki il ve ilçeyi veritabanındaki adlarına çevirir. */
final class SlugResolver {

    private final ProvinceRepository provinces;

    SlugResolver(ProvinceRepository provinces) {
        this.provinces = provinces;
    }

    String province(String provinceSlug) {
        return match(provinces.findNames(), provinceSlug)
                .orElseThrow(() -> new ResourceNotFoundException("İl bulunamadı: " + provinceSlug));
    }

    String district(String province, String districtSlug) {
        return match(provinces.findDistrictNames(province), districtSlug)
                .orElseThrow(() -> new ResourceNotFoundException(
                        province + " ilinde ilçe bulunamadı: " + districtSlug));
    }

    private static Optional<String> match(List<String> names, String slug) {
        return parse(slug).flatMap(wanted -> names.stream()
                .filter(name -> Slug.of(name).equals(wanted))
                .findFirst());
    }

    /** Büyük harf ya da boşluk içeren adres hiçbir yere ait değildir: hata değil, boş. */
    static Optional<Slug> parse(String value) {
        try {
            return Optional.of(new Slug(value));
        } catch (IllegalArgumentException invalid) {
            return Optional.empty();
        }
    }
}
