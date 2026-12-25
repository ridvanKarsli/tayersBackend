package tr.tayers.integration;

import java.nio.file.Path;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.images.builder.ImageFromDockerfile;
import org.testcontainers.postgresql.PostgreSQLContainer;
import org.testcontainers.utility.DockerImageName;

/** Veritabanı, Docker Compose'un kullandığı imajdır: testler üretimdeki PostGIS sürümünde çalışır. */
@TestConfiguration(proxyBeanMethods = false)
class PostgisContainerConfiguration {

    private static final Path DB_DOCKERFILE = Path.of("docker", "db", "Dockerfile");

    @Bean
    @ServiceConnection
    PostgreSQLContainer postgis() {
        String image = new ImageFromDockerfile("tayers-db-test", false)
                .withDockerfile(DB_DOCKERFILE)
                .get();
        return new PostgreSQLContainer(DockerImageName.parse(image).asCompatibleSubstituteFor("postgres"));
    }
}
