# Mimari

```
açık veri ──▶ analysis (Python) ──yazar──▶ PostgreSQL + PostGIS ◀──okur── api (Spring Boot) ◀── tayers-web
                     └──────────── harita karoları (.pmtiles) ─────────────▲
```

- Ziyaretçi isteği hiçbir zaman analiz motoruna ya da dış bir servise gitmez. Tarayıcı API'ye doğrudan bağlanmaz; istekler `tayers-web` sunucusundan geçer.
- Şemanın tek sahibi `api` içindeki Flyway'dir. Analiz motoru açılışta şema sürümünü denetler, beklediği sürüm değilse durur.
- Çalışmış bir geçiş (migration) düzenlenmez, yorumu bile. Değişiklik yeni bir `V{n}__*.sql` dosyasıdır ve `config.yaml` içindeki `expected_schema_version` artırılır. Eski geçişlerin gönderdiği karar numaraları: [kararlar.md](kararlar.md)

## Hangi sonuç yayımlanır

İller ayrı zamanlarda, bir ilin çıkışları ile yangın puanı ayrı adımlarda yazılır. API okurken üç kural uygular:

- Her yerleşimin en son hesaplanan sonucu gösterilir. Ayar sürümü değişince iller sırayla yenilenir, sırası gelmeyen il eski puanıyla yayında kalır.
- Puan, yerleşimin bugünkü çıkış sayısıyla hesaplanmamışsa (`fire_exposure.scored_exits`) gösterilmez; yerleşim yeniden puanlanana kadar "hesaplanmadı" sayılır. Bütün sorgular bunu `LatestResultsSql` üzerinden yapar.
- Birden çok sorgu çalıştıran servisler tek bir anlık görüntüden okur (`REPEATABLE READ`); sayfanın yarısı eski, yarısı yeni hesaptan gelmez.

Sınıf aralıkları, bileşen puanları ve eşikler API'de tutulmaz. Motor kullandığı kuralları `risk_rules` tablosuna yazar, API olduğu gibi döndürür.

## api

```
tr.tayers
├── presentation     controller'lar, hata yönetimi, JSON'a çevirme
├── application      servisler ve DTO'lar (DTO, API yanıtının kendisidir)
├── domain           modeller ve repository arayüzleri; çerçeve bilmez
└── infrastructure   JDBC ve dosya repository'leri, ayarlar
```

Bağımlılık `presentation → application → domain ← infrastructure` yönündedir; `ArchitectureTest` denetler.

Geometrileri PostGIS doğrudan GeoJSON metnine çevirir. Metin ayrıştırılmadan `RawJson` ile taşınır ve yanıta nesne olarak gömülür.

## analysis

```
tayers_analysis
├── shared        ayar şeması, ortak portlar, veritabanı bağlantısı
├── archive       kaynakları indirme ve arşivleme
├── sources       sınır ve nüfus dosyalarını tablolara yükleme
├── settlements   TÜİK kayıtlarını OpenStreetMap yerleriyle eşleştirme
├── access        yol ağı, bağımsız çıkışlar, güvenli bölge
├── fire          orman, geçmiş yangınlar, risk puanı, harita karoları
├── automation    zamanlanmış işler
└── cli           komutlar ve bağımlılıkların kurulduğu yer
```

Her özellik `domain`, `application` ve `infrastructure` katmanlarına ayrılır. `access`, `settlements` ve `fire` birbirini bilmez: yangın modülü yol sonuçlarını koddan değil veritabanından okur. Kurallar `pyproject.toml` içindedir ve `lint-imports` ile denetlenir.

En ağır hesap olan maksimum akış, `NetworkSolver` arayüzünün arkasında scipy ile yapılır. Testlerdeki saf Python çözücüsü aynı problemlerde aynı sonucu vermek zorundadır.
