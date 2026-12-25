package tr.tayers.domain.model;

import java.util.List;
import java.util.Objects;

/**
 * Bir çıkışın haritada çizilen yolu: yerleşimden güvenli bölgeye.
 *
 * @param number        çıkış numarası, 1'den başlar
 * @param forestRatio   ilk 5 km'deki orman payı (0-1); ölçülmediyse {@code null}
 * @param trackRatio    yolun stabilize ya da toprak payı (0-1); bilinmiyorsa {@code null}
 * @param bearingDeg    yolun ucunun yerleşime göre yönü (kuzeyden saat yönünde)
 * @param passesBy      yakınından geçtiği yerleşimler, yerleşimden dışarı doğru
 * @param endsNear      ucuna en yakın yerleşim; yakında yoksa {@code null}
 * @param sharedLengthM başka bir çıkışla aynı yolu kullandığı uzunluk; yolların birbirinden ayrı çizilmediği eski
 *                      hesaplarda 0'dan büyük olabilir
 * @param sharedWith    o yolu kullanan öteki çıkışların numaraları
 * @param gapM          yolun yerleşim alanına uzaklığı; alandan geçiyorsa 0
 * @param trackGeometry yolun stabilize ya da toprak kesimleri, {@code geometry} ile aynı yönde; yoksa {@code null}
 */
public record ExitRoute(
        int number,
        double lengthM,
        Double forestRatio,
        Double trackRatio,
        double bearingDeg,
        List<String> passesBy,
        String endsNear,
        double sharedLengthM,
        List<Integer> sharedWith,
        double gapM,
        GeoJson geometry,
        GeoJson trackGeometry) {

    public ExitRoute {
        Objects.requireNonNull(geometry, "geometry");
        passesBy = List.copyOf(Objects.requireNonNull(passesBy, "passesBy"));
        sharedWith = List.copyOf(Objects.requireNonNull(sharedWith, "sharedWith"));
        if (number < 1) {
            throw new IllegalArgumentException("Çıkış numarası 1'den başlar.");
        }
        if (lengthM <= 0) {
            throw new IllegalArgumentException("Çıkış uzunluğu pozitif olmalı.");
        }
        if (forestRatio != null && (forestRatio < 0 || forestRatio > 1)) {
            throw new IllegalArgumentException("Orman payı 0 ile 1 arasında olmalı.");
        }
        if (trackRatio != null && (trackRatio < 0 || trackRatio > 1)) {
            throw new IllegalArgumentException("Stabilize yol payı 0 ile 1 arasında olmalı.");
        }
        if (bearingDeg < 0 || bearingDeg > 360) {
            throw new IllegalArgumentException("Yön 0 ile 360 derece arasında olmalı.");
        }
        if (sharedLengthM < 0 || gapM < 0) {
            throw new IllegalArgumentException("Ortak kesim ve uzaklık negatif olamaz.");
        }
    }
}
