# TAYERS

Türkiye'deki köy ve mahallelerin orman yangınında tahliye riskini hesaplayan sistemin backend'i. Her yerleşim için güvenli bölgeye kaç bağımsız yol olduğunu, bu yolların ormandan ne kadar geçtiğini ve 0-100 arası tahliye risk puanını üretir.

Arayüz: [tayers-web](https://github.com/ridvanKarsli/tayers-web)

> Puanlar açık veriyle üretilen model çıktısıdır, resmî değerlendirme değildir. Afet anında AFAD ve 112'nin talimatları geçerlidir.

## Yapı

```
api/        REST API ve veritabanı şeması (Java 21, Spring Boot, Flyway)
analysis/   Analiz motoru ve zamanlayıcı (Python 3.12)
docs/       Belgeler
scripts/    Yayın denetimi
```

Analiz motoru açık veriyi indirir, hesaplar ve PostgreSQL/PostGIS'e yazar. API yalnızca hazır sonucu okur.

| Belge | İçerik |
| --- | --- |
| [docs/yontem.md](docs/yontem.md) | Puan nasıl hesaplanır, neyi ölçmez |
| [docs/mimari.md](docs/mimari.md) | Parçalar, katmanlar, hangi sonucun yayımlandığı |
| [docs/veri.md](docs/veri.md) | İlk veri yüklemesi, zamanlanmış işler |
| [docs/isletim.md](docs/isletim.md) | Sunucuya kurulum, yedekleme, güncelleme |
| [docs/kararlar.md](docs/kararlar.md) | Veritabanı geçişlerinin gönderdiği kararlar |
| [docs/veri-lisanslari.md](docs/veri-lisanslari.md) | Veri lisansları |
| [CHANGELOG.md](CHANGELOG.md) | Tarih sırasıyla ne değişti |

## Kurulum

Docker gerekir.

```bash
cp .env.example .env
```

`.env` içinde `POSTGRES_PASSWORD` değerini doldurun (`openssl rand -hex 24`). Linux'ta analiz kabının veri klasörlerine yazabilmesi için kullanıcı numaranızı da ekleyin:

```bash
printf 'TAYERS_UID=%s\nTAYERS_GID=%s\n' "$(id -u)" "$(id -g)" >> .env
```

```bash
docker compose --profile tools build
docker compose up -d
```

API: http://localhost:18080/api/v1/system/status

Veritabanı boş kurulur. Veriyi yüklemek ve zamanlayıcıyı açmak için: [docs/veri.md](docs/veri.md)

## API

| Yol | İçerik |
| --- | --- |
| `GET /api/v1/provinces` | İller |
| `GET /api/v1/provinces/overview` | Türkiye özeti: il sınırları ve risk sayımları |
| `GET /api/v1/provinces/{il}/map` | İl ve ilçe sınırları, yerleşimler |
| `GET /api/v1/provinces/{il}/neighbors` | İl haritasının kenarlarında görünen iller |
| `GET /api/v1/provinces/{il}/roads` | Ana yollar (GeoJSON) |
| `GET /api/v1/places?q={metin}&limit={n}` | İl, ilçe ve yerleşim araması; en çok 20 sonuç |
| `GET /api/v1/settlements/{il}/{ilce}/{ad}` | Yerleşimin çıkışları, puanı, yakın yangınlar ve yerleşimler |
| `GET /api/v1/settlements/{il}/{ilce}/{ad}/surroundings` | Yerleşim haritasının çevresi: yollar ve öteki yerleşimler |
| `GET /api/v1/risk-rules` | Son hesapta kullanılan sınıf aralıkları, puanlar ve eşikler |
| `GET /api/v1/data-dates` | Sonuçların ve dayandıkları verinin tarihleri |
| `GET /api/v1/tiles/{orman,arazi,su}` | Harita karoları (PMTiles, `Range` destekli) |
| `GET /api/v1/system/status` | Şema sürümü ve veri kaynakları |

Adresteki adlar küçük harfli ve aksansızdır (`mugla/datca/mesudiye`). Hatalar RFC 9457 biçiminde döner.

## Geliştirme

```bash
cd api
./mvnw verify                  # testler; entegrasyon testleri Docker ister
```

```bash
cd analysis
python3.12 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
ruff check . && mypy && lint-imports && pytest
```

Bilgisayardaki araçların veritabanına bağlanması için portu açın. Python entegrasyon testleri her test için geçici bir şema kurup siler, var olan veriye dokunmaz:

```bash
docker compose -f docker-compose.yml -f api/docker/db/compose.db-port.yml up -d db
export TAYERS_TEST_DB_DSN=postgresql://tayers:<parola>@localhost:55432/tayers
```

API'yi aynı veritabanıyla Docker'sız çalıştırmak için: `SPRING_DATASOURCE_PASSWORD=<parola> ./mvnw spring-boot:run`

## Lisans

Kod [MIT](LICENSE) lisanslıdır. İşlenen veriler kendi lisanslarına tabidir: [docs/veri-lisanslari.md](docs/veri-lisanslari.md)

---

Geliştiren: [Rıdvan Şevki Karslı](https://www.ridvankarsli.com)
