package tr.tayers.domain.model;

import java.util.Objects;

/**
 * Puanların hesaplandığı kurallar: sınıf aralıkları, bileşen puanları ve tanım eşikleri. Alanlarını analiz
 * motoru belirler; burada ayrıştırılmaz ki motorun yeni bir kuralı API değişmeden arayüze ulaşsın.
 */
public record RiskRules(String json) {

    public RiskRules {
        Objects.requireNonNull(json, "json");
    }
}
