# İşletim

Komutlar deponun kök klasöründe çalıştırılır.

## Sunucuya kurulum

Docker Engine ve Compose eklentisi kurulu bir Linux sunucu yeterlidir: 2 çekirdek, 8 GB bellek, 60 GB disk (veri yaklaşık 30 GB tutar, kalanı yedekler ve imajlar içindir).

```bash
sudo mkdir -p /srv/tayers && sudo chown "$USER" /srv/tayers
git clone https://github.com/ridvanKarsli/tayers.git /srv/tayers/backend
git clone https://github.com/ridvanKarsli/tayers-web.git /srv/tayers/web
cd /srv/tayers/backend
cp .env.example .env
```

`.env` içinde doldurulacaklar:

| Değer | Açıklama |
| --- | --- |
| `POSTGRES_PASSWORD` | Zorunlu; boşsa hiçbir servis başlamaz. `openssl rand -hex 24` ile üretin. |
| `TAYERS_UID`, `TAYERS_GID` | `id -u` ve `id -g` çıktıları. Verilmezse analiz kabı veri klasörüne yazamaz. |
| `TAYERS_FIRMS_MAP_KEY` | Yangın verisinin anahtarı (ücretsiz). |

```bash
docker compose --profile tools build
docker compose up -d
```

Ardından [ilk yüklemeyi](veri.md) yapın ve arayüzü başlatın. Arayüz API'ye bu kurulumun açtığı `tayers` ağından bağlandığı için önce backend çalışıyor olmalıdır:

```bash
cd /srv/tayers/web
cp .env.example .env           # TAYERS_SITE_URL=https://tayers.example.org yazın
docker compose up -d --build
```

## İnternete açma

Dışarıya yalnızca arayüz açılır, o da TLS'i üstlenen bir ters vekilin arkasında. Caddy sertifikayı kendisi alır ve yeniler; `/etc/caddy/Caddyfile`:

```
tayers.example.org {
    reverse_proxy 127.0.0.1:13000
}
```

- Güvenlik duvarında yalnızca 80, 443 ve SSH açık olsun.
- Docker'ın açtığı portlar `ufw` kurallarını atlar. Bu yüzden API portu yalnızca `127.0.0.1`e bağlıdır, veritabanının portu hiç açılmaz. Arayüzün portunu da `127.0.0.1`e bağlayın.
- `TAYERS_SITE_URL` boş kalırsa site haritası boş döner, paylaşılan bağlantıların görseli açılmaz.
- Arayüzün de hız sınırı yoktur. nginx kullanıyorsanız `limit_req` ile IP başına saniyede 20 istek yeterlidir (bir harita sayfası karolarıyla birlikte yaklaşık 60 istek yapar, `burst=100` verin). Caddy'de bunun için ek modül gerekir.
- API'nin hız sınırı ve kimlik denetimi yoktur; ters vekilde API'ye yol vermeyin.

## Denetim

```bash
scripts/smoke-test.sh http://127.0.0.1:18080
```

Bütün illerin haritasını ve her ilden bir yerleşimi ister. 200 dönmeyen adresleri listeler ve biri bile varsa 1 koduyla çıkar. Her kurulumdan, güncellemeden ve geri yüklemeden sonra çalıştırın.

```bash
docker compose ps                                  # servislerin sağlığı
docker compose exec scheduler tayers jobs          # işlerin son durumu, boş disk
docker compose logs --since 24h scheduler
```

Her sabah denetleyip yalnızca sorun varsa e-posta göndermek için (`crontab -e`):

```
MAILTO=siz@example.org
0 8 * * * cikti=$(/srv/tayers/backend/scripts/smoke-test.sh http://127.0.0.1:18080) || echo "$cikti"
```

## Yedekleme

Geri getirilmesi zor olan üç şey vardır: hesaplanmış sonuçlar (yeniden hesap saatler sürer), elle indirilen TÜİK dosyaları ve `.env`. Ötekiler yeniden indirilir.

```bash
umask 077                      # arşivde parola var
mkdir -p ../yedek
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -Fc "$POSTGRES_DB"' > ../yedek/tayers.dump
tar czf ../yedek/dosyalar.tar.gz .env analysis/data/raw/tuik analysis/data/raw/tuik_hanehalki
```

Her gece, haftanın gününe göre yedi kopya tutan görev:

```
0 4 * * * cd /srv/tayers/backend && docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -Fc "$POSTGRES_DB"' > ../yedek/tayers-$(date +\%u).dump
```

Yedekleri başka bir makineye de kopyalayın.

## Geri yükleme

```bash
docker compose stop scheduler api
docker compose exec db sh -c 'dropdb -U "$POSTGRES_USER" --force "$POSTGRES_DB" && createdb -U "$POSTGRES_USER" "$POSTGRES_DB"'
docker compose exec -T db sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --no-owner --exit-on-error' < ../yedek/tayers.dump
docker compose up -d
scripts/smoke-test.sh http://127.0.0.1:18080
```

Boş bir sunucuya geri yüklerken önce `docker compose up -d db` ile yalnızca veritabanını başlatın, `dosyalar.tar.gz` arşivini deponun kök klasöründe açın.

## Güncelleme

Önce yedek alın: şema geçişleri geri alınamaz, eski sürüme ancak yedekle dönülür.

```bash
docker compose stop scheduler
git pull
docker compose --profile tools build
docker compose up -d
scripts/smoke-test.sh http://127.0.0.1:18080
```

Zamanlayıcı önce durdurulur; yoksa eski motor, API'nin yenilediği şemaya yazmaya çalışır. Yarıda kesilen iş sonraki turda sürer.

Zamanlayıcının kendiliğinden başladığı, parolanın verilmediği eski kurulumlarda `.env` dosyasına önce şunları ekleyin:

```
POSTGRES_PASSWORD=tayers_dev_only
COMPOSE_PROFILES=scheduler
```

Bu parola herkesçe bilinir; güncellemeden sonra değiştirin.

## Parolayı değiştirme

`.env` içindeki parola yalnızca veritabanı ilk kurulurken kullanılır. Sonradan değiştirmek için yeni parolayı önce veritabanına, sonra `.env` dosyasına yazın:

```bash
docker compose exec db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "\password"'
docker compose up -d
```

## Sorun giderme

| Belirti | Neden ve çözüm |
| --- | --- |
| `required variable POSTGRES_PASSWORD is missing` | `.env` yok ya da parola boş. |
| `api` sürekli yeniden başlıyor | `docker compose logs api`: parola veritabanındakinden farklıdır ya da bir şema geçişi hata vermiştir. |
| `scheduler` "unhealthy" | Veritabanına ulaşamıyor ya da şema sürümü uyuşmuyor; `docker compose exec scheduler tayers check-schema` hangisi olduğunu yazar. |
| Analiz komutlarında `Permission denied` | `TAYERS_UID` ve `TAYERS_GID` klasörlerin sahibi değil. |
| İş "bekletildi" | Yeni sonuç eskisinden çok farklı; [inceleyip onaylayın](veri.md). |
| İş başlamıyor, "Disk dolmak üzere" | Boş alan 5 GB'ın altında. Eski imajlar: `docker image prune` |
