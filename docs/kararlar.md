# Kararlar

Veritabanı geçişlerinin yorumları aşağıdaki numaralara gönderir. Çalışmış bir geçiş değiştirilemediği için karşılıkları burada tutulur; V17 ve sonrası gerekçesini kendi yorumunda taşır.

Aynı yorumlardaki "Şartname" projenin ilk gereksinim belgesidir, depoda yoktur. "Sürüm 1a" ilk yayının, "Sürüm 1b" sonraki doğrulama aşamasının adıdır.

| No | Geçiş | Karar |
| --- | --- | --- |
| D-010 | V1 | İlk şema, sonraki aşamada doldurulması beklenen sütunları da boş bırakılabilir olarak içerir; hiç doldurulmayanlar V18'de kaldırıldı. |
| D-067 | V4 | Puan, yerleşimlerin birbirine göre sırası değil, beş bileşenin toplandığı mutlak bir ölçektir: aynı yerleşim her zaman aynı puanı alır. |
| D-069 | V16 | Yerleşimin içinde kavşak yoksa çıkışlar içinden geçen yolun uçlarından, o da yoksa 1 km içindeki en yakın kavşaktan sayılır; dışarıdaki bir kavşaktan en çok bir çıkış çıkar. |
| D-071 | V5 | Çıkışların sayısını ağ hesabı, haritada çizilen yollarını en kısa yol araması verir; bugünkü çizim kuralı [yontem.md](yontem.md) dosyasındadır. |
| D-072 | V5 | Her çıkışın stabilize ya da toprak yol payı saklanır; sayı doğru olsa da yalnızca stabilize yoldan çıkılan yer ayrıca gösterilmelidir. |
| D-074 | V6 | Her il kendi yol ağını yazar; komşu iller aynı yolları yeniden taşır, karşılığında bir ilin hesabı ötekini bozmaz. |
| D-078 | V7 | Bir yerleşimin yeri, 300 m çevresinde ne yol ne yapı izi varsa kuşkuludur; yalnızca ana yolun olmaması yeterli sayılmaz. |
| D-079 | V7 | Yeri kuşkulu yerleşim gizlenmez, sayfasında yerinin doğrulanamadığı yazılır. |
| D-080 | V8 | Sınırlar ve nüfus kayıtları arşivdeki dosyalardan tablolara yüklenir, hesaplar tablolardan okur; ham dosyalar arşivde kalır. |
| D-082 | V9 | TÜİK kaydının kimliği tür ve koddur: köyler ve mahalleler ayrı numaralandırılır, aynı kod iki ayrı yere ait olabilir. |
| D-083 | V10 | Yangın verisi ve puanlar zamanlanmış işle yenilenir; yayımdakinden beklenenden fazla farklı çıkan sonuç yazılmaz, onay bekler. |
| D-084 | V11 | Yollar ve sınırlar da kendiliğinden yenilenir; yerleşim kimlikleri korunur, yeni sonuç hazır olana kadar eskisi yayında kalır, büyük dosyaların yalnızca son kopyaları diskte tutulur. |
| D-091 | V12 | Hane sayısı, kayıtlı nüfusun ilin TÜİK'teki ortalama hanehalkı büyüklüğüne bölünmesiyle bulunur. |
| D-100 | V13 | Orman payı, uydu görüntüsündeki ağaç ve çalıların arazi örtüsü türüne göre yangına yatkınlıkla ağırlıklandırılmasıyla bulunur; meyve, çay ve fındık bahçeleri sayılmaz. |
| D-101 | V13, V15 | Haritanın altlığı dış bir karo servisi değil, puanda kullanılan bitki örtüsünün kendisidir. |
| D-103 | V14, V15 | Haritaya yükseklik verisinden üretilen arazi kabartması eklenir. |
| D-104 | V15 | İl başına üretilen resimlerin yerini, veritabanında değil dosyada duran Türkiye geneli karolar alır. |
| D-108 | V16 | İçinden yol geçmeyen yerleşimde tek çıkış hesap hatası sayılmaz; sayfada köy içi yolların haritada eksik olduğu yazılır. |
