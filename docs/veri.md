# Veri ve zamanlanmış işler

## İlk yükleme

Kurulum adımları bittikten sonra ([README](../README.md), sunucu için [isletim.md](isletim.md)) veritabanı boştur. Zamanlayıcı henüz kapalıdır; önce elle alınması gereken dosyalar yüklenir.

1. `.env` dosyasına `TAYERS_FIRMS_MAP_KEY` değerini yazın (NASA'dan ücretsiz).
2. TÜİK'in üç dosyasını indirin: köy nüfusları (`.xls`), mahalle nüfusları (`.xls`), illere göre ortalama hanehalkı büyüklüğü (`.xlsx`). Programla indirilemezler; adresleri şu komut yazar:

   ```bash
   docker compose run --rm analysis sources
   ```

3. Dosyaları gelen kutusuna koyup sınırlarla birlikte yükleyin:

   ```bash
   mkdir -p analysis/data/inbox/tuik analysis/data/inbox/hanehalki
   cp <köy>.xls <mahalle>.xls analysis/data/inbox/tuik/
   cp <hanehalkı büyüklüğü>.xlsx analysis/data/inbox/hanehalki/
   docker compose run --rm analysis fetch geoboundaries
   docker compose run --rm analysis run-job tuik-update
   ```

4. Zamanlayıcıyı açın: `.env` içindeki `#COMPOSE_PROFILES=scheduler` satırının başındaki `#` işaretini silin, sonra:

   ```bash
   docker compose up -d
   ```

Gerisini zamanlayıcı yapar: orman, arazi, yol ve yangın verisini indirir, karoları üretir, 81 ili hesaplar. İlk tur bağlantıya ve işlemciye göre bir günü bulabilir. Yarıda kalırsa kaldığı yerden sürer. İzlemek için:

```bash
docker compose logs -f scheduler
docker compose exec scheduler tayers jobs
```

Türkiye'nin yol dosyasından il kesmek bellek ister; Docker'a en az 5 GB verin (Colima: `colima start --memory 5`).

## Zamanlanmış işler

`scheduler` servisi vakti gelen işleri sırayla çalıştırır:

| İş | Aralık | Görevi |
| --- | --- | --- |
| `boundaries-update` | 7 gün | İl ve ilçe sınırları |
| `worldcover-update` | 7 gün | Orman ve arazi verisi, harita karoları |
| `tuik-update` | 1 gün | Gelen kutusuna bırakılan nüfus dosyaları |
| `osm-update` | 1 saat | Yol ağı; illerin eşleştirmesi, çıkışları ve risk puanı |
| `fire-update` | 1 saat | Yangın tespitleri ve risk puanları |

- Aralık, işin ne sıklıkla baktığıdır; girdisi değişmeyen adım atlanır. Yol dosyası her gün yayımlandığı ve 10 yıllık yangın penceresi her gün kaydığı için bütün iller günde bir kez yeniden hesaplanır. Bu birkaç saat sürer.
- Yeni sonuç yayımdakinden beklenenden fazla farklıysa yazılmaz, eskisi yayında kalır ve iş "bekletildi" olarak kaydedilir. Eşikler `config.yaml` içindeki `automation.publish_gate` altındadır.

```bash
docker compose exec scheduler tayers jobs                          # durum
docker compose exec scheduler tayers run-job osm-update            # hemen çalıştır
docker compose exec scheduler tayers run-job fire-update --approve # bekletileni yayımla
```

Arşive ve tablolara aynı anda tek süreç yazar. Zamanlayıcı bir iş yürütürken verilen `run-job`, `fetch`, `compute-access` gibi komutlar bir şey yapmadan 40 koduyla çıkar; iş bitince yeniden deneyin.

## Yılda bir

TÜİK yeni nüfusları her yıl şubat başında yayımlar. Üç dosyayı 3. adımdaki klasörlere bırakmak yeterlidir; `tuik-update` onları alır, `osm-update` illeri yeniden eşleştirir. Dosyalar 15 Şubat'a kadar gelmezse `tuik-update` hatalı kapanır ve `tayers jobs` bunu gösterir.
