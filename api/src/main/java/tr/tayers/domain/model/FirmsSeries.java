package tr.tayers.domain.model;

import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Objects;

/**
 * Yangın tespitleri sayılan uydular, sırasıyla. Aynı yangını birden çok uydu gördüğü için tespitler toplanmaz:
 * her uydu, sıradakinin yüklenmiş ilk gününe kadar sayılır. Kural analiz motorundaki {@code series_spans} ile
 * aynıdır.
 *
 * @param products     standart ürünler, seri sırasıyla (ör. {@code VIIRS_SNPP_SP, VIIRS_NOAA20_SP})
 * @param nearRealTime standart ürün → aynı uydunun hızlı ürünü; standart ürünün geciken son günlerini doldurur
 */
public record FirmsSeries(List<String> products, Map<String, String> nearRealTime) {

    public FirmsSeries {
        products = List.copyOf(Objects.requireNonNull(products, "products"));
        nearRealTime = Map.copyOf(Objects.requireNonNull(nearRealTime, "nearRealTime"));
        if (products.isEmpty()) {
            throw new IllegalArgumentException("En az bir FIRMS ürünü gerekir.");
        }
        if (!products.containsAll(nearRealTime.keySet())) {
            throw new IllegalArgumentException("Hızlı ürünü olan her ürün seride olmalı: " + nearRealTime.keySet());
        }
    }

    /**
     * Her ürünün ve hızlı eşinin sayıldığı aralıklar.
     *
     * @param firstDays ürün → yüklenmiş ilk günü; hiç yüklenmemiş ürün yer almaz
     */
    public List<ProductSpan> spans(Map<String, LocalDate> firstDays) {
        List<String> present = products.stream().filter(firstDays::containsKey).toList();
        List<ProductSpan> spans = new ArrayList<>();
        for (int i = 0; i < present.size(); i++) {
            String product = present.get(i);
            LocalDate start = i > 0 ? firstDays.get(product) : null;
            LocalDate end = i + 1 < present.size() ? firstDays.get(present.get(i + 1)) : null;
            spans.add(new ProductSpan(product, start, end));
            String nrt = nearRealTime.get(product);
            if (nrt != null) {
                spans.add(new ProductSpan(nrt, start, end));
            }
        }
        return List.copyOf(spans);
    }

    /** {@code [start, end)} aralığı; {@code null} uç açıktır. */
    public record ProductSpan(String product, LocalDate start, LocalDate end) {

        public ProductSpan {
            Objects.requireNonNull(product, "product");
        }
    }
}
