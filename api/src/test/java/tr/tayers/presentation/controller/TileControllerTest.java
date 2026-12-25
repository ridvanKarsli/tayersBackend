package tr.tayers.presentation.controller;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.webmvc.test.autoconfigure.WebMvcTest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;
import tr.tayers.application.service.TileSetService;
import tr.tayers.domain.model.TileSet;
import tr.tayers.domain.repository.TileSetRepository;

@WebMvcTest(TileController.class)
@Import(TileSetService.class)
class TileControllerTest {

    @Autowired
    private MockMvc mockMvc;

    @Test
    void servesOnlyTheRequestedBytes() throws Exception {
        mockMvc.perform(get("/api/v1/tiles/orman").header(HttpHeaders.RANGE, "bytes=2-4"))
                .andExpect(status().isPartialContent())
                .andExpect(header().string(HttpHeaders.CONTENT_RANGE, "bytes 2-4/10"))
                .andExpect(header().string(HttpHeaders.ETAG, "\"ff-a\""))
                .andExpect(content().contentType("application/vnd.pmtiles"))
                .andExpect(content().bytes(new byte[] {2, 3, 4}));
    }

    @ParameterizedTest
    @ValueSource(strings = {"bytes=5-2", "bytes=50-60", "bytes=a-b"})
    void impossibleRangeIsRefusedWithoutSendingTheFile(String range) throws Exception {
        mockMvc.perform(get("/api/v1/tiles/orman").header(HttpHeaders.RANGE, range))
                .andExpect(status().isRequestedRangeNotSatisfiable())
                .andExpect(content().bytes(new byte[0]));
    }

    @Test
    void unchangedTileSetIsNotSentAgain() throws Exception {
        mockMvc.perform(get("/api/v1/tiles/orman").header(HttpHeaders.IF_NONE_MATCH, "\"ff-a\""))
                .andExpect(status().isNotModified());
    }

    @Test
    void missingTileSetIsNotFound() throws Exception {
        mockMvc.perform(get("/api/v1/tiles/arazi"))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.title").value("Bulunamadı"));
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class SampleTiles {

        @Bean
        TileSetRepository tileSetRepository() {
            TileSet forest = new TileSet("orman", sampleFile(), 10, Instant.ofEpochMilli(255));
            return name -> Optional.of(forest).filter(tileSet -> tileSet.name().equals(name));
        }

        private static Path sampleFile() {
            try {
                Path file = Files.createTempFile("orman", ".pmtiles");
                file.toFile().deleteOnExit();
                return Files.write(file, new byte[] {0, 1, 2, 3, 4, 5, 6, 7, 8, 9});
            } catch (IOException exception) {
                throw new UncheckedIOException(exception);
            }
        }
    }
}
