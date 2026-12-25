# Yöntem

TAYERS yangın çıkma olasılığını değil, yangın çıkarsa bir yerleşimden yoldan kaçmanın ne kadar zor olacağını ölçer.

## Hesap

1. TÜİK'teki köy ve mahalleler OpenStreetMap'teki yerleriyle eşleştirilir.
2. Yerleşimden güvenli bölgeye giden ve hiçbir kavşağı paylaşmayan çıkışlar sayılır (en fazla 10).
3. Her çıkışın ilk 5 km'sinde, 100 m genişliğindeki şeridin orman payı ölçülür.
4. Hane sayısına göre gereken çıkış sayısı Cova (2005) tablosuyla karşılaştırılır: 50 haneye kadar 1, 300'e kadar 2, 600'e kadar 3, daha fazlasında 4.
5. Son 10 yılda yerleşimin 5 km çevresinde uydunun gördüğü yangınlar sayılır.

## Güvenli bölge

Çıkışların vardığı yerdir (sitede "açık alan" diye geçer): yerleşimden en az 2 km uzakta, bir bağlantı yolu üzerinde (devlet, il ya da köy yolu) ve 500 m çevresinde orman payı en çok %10 olan nokta.

- Orman payı %20'ye kadar olan noktalar da varış sayılır; yoksa ormanlık bölgede açık alana varan çıkışlar görünmezdi.
- Böyle bir nokta hiç yoksa ilçe merkezinin 3 km çevresindeki ana yollar alınır.
- O da yoksa çıkış aranamaz ve yerleşim puanlanmaz.

Hesap bu noktada biter. Güvenli bölge resmî bir toplanma alanı değildir; oradan sonraki yol hesaba girmez.

## Haritada çizilen yollar

Çizilen yollar birbirinden ayrıdır: yerleşimin kendisi ve varış noktası dışında hiçbiri ötekiyle aynı kavşaktan geçmez. Önce en kısa yol çizilir, sonraki yollar ondan kaçınır. Bir yolun kısalığı ötekinin önünü kesecekse, toplamı en kısa olan ayrı yollar birlikte seçilir.

Bu yüzden ikinci ve sonraki yollar, o yönde gidilebilecek en kısa yoldan uzun olabilir.

## Puan

| Bileşen | En çok |
| --- | ---: |
| Bağımsız çıkış sayısı (0: 55, 1: 45, 2: 28, 3: 15, 4: 7, 5 ve üstü: 0) | 55 |
| En az ormanlı çıkışın orman payı | 25 |
| Hane sayısına göre çıkış yetersizliği | 10 |
| 1 km çevredeki orman payı | 5 |
| Geçmiş yangınlar (100 tespitte en yüksek) | 5 |

Sınıflar: 0-20 Düşük, 20-40 Orta, 40-65 Yüksek, 65-100 Çok yüksek.

Yalnızca ormanla temaslı yerleşimler puanlanır: 1 km çevresinin en az %30'u orman olan ya da sınırına 200 m'den yakın orman bulunan yerler.

Bütün eşikler `analysis/config/config.yaml` dosyasındadır. Son hesapta kullanılanları `GET /api/v1/risk-rules` döndürür.

## Sınırlar

- Yollar OpenStreetMap'ten gelir; eksik ya da yanlış çizilmiş yol sonucu değiştirir.
- Trafik, araç sayısı, yangının yönü ve yolun o gün kapalı olup olmadığı hesaba girmez.
- Nüfus kayıtlı nüfustur; yazın kalabalıklaşan yerlerde gerçek yük daha fazladır.
- Uydu küçük ve kısa süren yangınları göremeyebilir.
- Sonuçlar henüz bağımsız bir saha doğrulamasından geçmedi. Ön tarama içindir, resmî tahliye planının yerine geçmez.
