package tr.tayers.infrastructure.config;

import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.Positive;
import java.util.List;
import java.util.Map;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

/**
 * Analiz motorunun {@code config.yaml} dosyasındaki {@code fire_history} değerleriyle aynı olmalıdır; bir test
 * iki dosyayı karşılaştırır.
 *
 * @param firmsProducts     standart ürünler, seri sırasıyla
 * @param firmsNearRealTime standart ürün → aynı uydunun hızlı ürünü
 */
@Validated
@ConfigurationProperties(prefix = "tayers.fire-history")
public record FireHistoryProperties(
        @Positive double radiusM, @Min(1) int lookbackYears, @NotEmpty List<String> firmsProducts,
        Map<String, String> firmsNearRealTime) {

    public FireHistoryProperties {
        firmsNearRealTime = firmsNearRealTime == null ? Map.of() : firmsNearRealTime;
    }
}
