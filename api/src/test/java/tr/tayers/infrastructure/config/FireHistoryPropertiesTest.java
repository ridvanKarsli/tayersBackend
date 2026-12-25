package tr.tayers.infrastructure.config;

import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assumptions.assumeTrue;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.boot.context.properties.bind.Binder;
import org.springframework.boot.context.properties.source.ConfigurationPropertySources;
import org.springframework.boot.env.YamlPropertySourceLoader;
import org.springframework.core.io.ClassPathResource;
import org.springframework.core.io.FileSystemResource;
import org.springframework.core.io.Resource;

/** Sayfada gösterilen yangınlar puana girenlerdir; bunun için API ile motorun ayarları aynı olmalıdır. */
class FireHistoryPropertiesTest {

    private static final Path ENGINE_CONFIG = Path.of("..", "analysis", "config", "config.yaml");

    @Test
    void matchTheAnalysisEngine() throws IOException {
        assumeTrue(Files.exists(ENGINE_CONFIG), "analysis klasörü bu kopyada yok");
        FireHistoryProperties api = binder(new ClassPathResource("application.yml"))
                .bind("tayers.fire-history", FireHistoryProperties.class).get();
        Binder engine = binder(new FileSystemResource(ENGINE_CONFIG));
        EngineHistory history = engine.bind("fire-history", EngineHistory.class).get();
        EngineFirms firms = engine.bind("data-sources.firms", EngineFirms.class).get();

        assertThat(api.radiusM()).isEqualTo(history.radiusKm() * 1000);
        assertThat(api.lookbackYears()).isEqualTo(history.lookbackYears());
        assertThat(api.firmsProducts()).isEqualTo(history.firmsProducts());
        assertThat(api.firmsNearRealTime()).isEqualTo(firms.nearRealTime(history.firmsProducts()));
    }

    private static Binder binder(Resource yaml) throws IOException {
        return new Binder(ConfigurationPropertySources.from(
                new YamlPropertySourceLoader().load(yaml.getFilename(), yaml)));
    }

    record EngineHistory(double radiusKm, int lookbackYears, List<String> firmsProducts) {
    }

    record EngineFirms(List<Product> products) {

        record Product(String id, String nearRealTime) {
        }

        Map<String, String> nearRealTime(List<String> series) {
            Map<String, String> pairs = new HashMap<>();
            products.stream()
                    .filter(product -> series.contains(product.id()))
                    .forEach(product -> pairs.put(product.id(), product.nearRealTime()));
            return pairs;
        }
    }
}
