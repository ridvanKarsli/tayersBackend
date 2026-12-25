package tr.tayers.presentation.controller;

import java.time.Duration;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;

/** Sonuçlar günde birkaç kez değişir; yanıtlar beş dakika saklanabilir. */
final class CachedResponse {

    private static final CacheControl CACHE = CacheControl.maxAge(Duration.ofMinutes(5));

    private CachedResponse() {
    }

    static ResponseEntity.BodyBuilder ok() {
        return ResponseEntity.ok().cacheControl(CACHE);
    }

    static <T> ResponseEntity<T> of(T body) {
        return ok().body(body);
    }
}
