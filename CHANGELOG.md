# Değişiklik geçmişi

En yeni en üsttedir. Tarihler, kararın alındığı ve işin yapıldığı günlerdir. Kod 25 Aralık 2026'da
iki depoya ayrılıp yeniden commit'lendiği için git geçmişi o günden başlar.

## 25 Aralık 2026

- Proje iki depoya ayrıldı: API ve analiz motoru burada, arayüz
  [tayers-web](https://github.com/ridvanKarsli/tayers-web) deposunda.
- Haritada çizilen çıkış yolları birbirinden tamamen ayrı; hiçbiri ötekiyle aynı kavşaktan geçmez.
- Puan, hesaplandığı çıkış sayısıyla birlikte saklanır ve gösterilir. Yöntem sayfası kuralları
  veritabanından okur.
- Aynı ilçedeki eş adlı mahalleler bağlı oldukları belediyeden ayırt edilir.
- Ülke ve il sayıları yalnız kayıtlı köy ve mahalleleri kapsar; mezra ve yaylalar ayrı gösterilir.
- Arayüzde "güvenli bölge" yerine "açık alan" denir.

## 10 Kasım 2026

- Doğrulama ölçütü belirlendi: uyum oranının %95 güven aralığının alt sınırı en az %85 olmalı.
- Site, doğrulama bitene kadar "ön tarama" olarak sunulur.
- Yayından sonraki güncellemelerin hangilerinin otomatik, hangilerinin elle yapılacağı belirlendi.

## 4 Kasım 2026

- Kopuk yol parçaları artık sıfır çıkış saydırmıyor.
- Yolu haritada eksik olan yerleşimler sayfalarında belirtiliyor.
- Türkiye haritasındaki risk payı, ilin bütün yerleşimleri içinden hesaplanıyor.

## 1 Kasım 2026

- 81 ilin sonuçları yayımlandı.
- Türkiye geneli harita karoları, arazi kabartması ve bitki örtüsü katmanı eklendi.
- Ormanlar yangına yatkınlıklarına göre ağırlıklandırıldı.
- Ana sayfaya Türkiye özeti geldi; görsel kimlik ve arayüz düzeni kuruldu.

## 31 Ekim 2026

- Yangın modülü: orman teması, geçmiş yangınlar ve 0–100 tahliye riski puanı.
- Okuma API'si, il haritası, yerleşim sayfası ve arama.
- Zamanlanmış veri güncellemesi, kalite kapısı ve izleme.
- Her il hesabından sonra bağımsız denetim; konumu kuşkulu yerleşimler işaretleniyor.
- Türkiye geneline açılış için hazırlık: il bazlı yol ağları ve hanehalkı büyüklükleri.

## 30 Ekim 2026

- Proje başladı: teknoloji seçimi, mimari ve veritabanı şeması.
- Açık veri indirme ve sürümlü arşiv.
- Nüfus kayıtlarının haritadaki yerleşimlerle eşleştirilmesi.
- Bağımsız çıkış yollarını sayan çekirdek hesap.
