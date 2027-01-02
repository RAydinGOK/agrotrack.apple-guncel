# 🍎 AgroTrack Apple

![AgroTrack Apple](docs/agrotrack-kapak.png)

**Starking elmasını hasattan teslimata izleyin: sıcaklık, nem ve kalite kayıtları.**

*Postharvest tracking and experimental shelf-life research tool for Starking apples (Python, Streamlit, SQLite). The interface is in Turkish.*

## Hızlı başlangıç

```bash
pip install -r requirements.txt
python ornek_veri.py   # isteğe bağlı: uydurma örnek veri (yalnız boş veritabanında)
streamlit run app.py
```

## Neler yapar?
- Parti, sıcaklık/nem ve kalite kaydı; CSV ile toplu yükleme ve dışa aktarma
- Sertlik, ağırlık, SÇKM, nişasta indeksi, Streif indeksi, renk ve çürüme takibi
- Partinin çürüme eğiliminden tahmini eşik tarihi
- En az 8 uygun partiyle deneysel makine öğrenmesi modeli
- Yanlış kayıtları silme

Geri bildirim ve hata bildirimi için **Issues** bölümünü kullanabilirsiniz.

## Windows / PowerShell

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

**Demo:** `$env:AGROTRACK_DEMO="1"` yazıp uygulamayı başlatın. Demo ayrı veritabanı kullanır; gerçek veri girmeyin.

Sertliği N olarak girerken penetrometre prob temas alanı (cm²) zorunludur.

## Gelişmiş elma olgunluk ölçümleri

Kalite kontrol ekranında aşağıdaki ölçümler kaydedilebilir:
- Meyve eti sertliği (kg/cm² veya N; N girişinde prob alanı gerekir; veritabanında kg/cm² olarak saklanır)
- Suda çözünebilir kuru madde (SÇKM, °Brix)
- Nişasta indeksi ve kullanılan iyot/nişasta skalasının açıklaması
- Hesaplanan Streif olgunluk indeksi
- Renk skoru (1–5) ve çürüme oranı (%)

Streif hesabı: `sertlik (kg/cm²) / [SÇKM (°Brix) × nişasta indeksi]`. Nişasta indeksi aynı ölçüm skalası ve yönüyle kullanılmalıdır. Farklı skalalardan gelen değerler doğrudan karşılaştırılamaz. Uygulama evrensel bir hasat eşiği dayatmaz; eşikler çeşit/klon, bölge, sezon ve ölçüm protokolüyle doğrulanmalıdır.

Eski SQLite veritabanları uygulama açılışında yeni kalite alanları için geriye uyumlu biçimde güncellenir.

## Bilimsel kullanım ve sınırlar
Bu uygulama bir araştırma prototipidir; gıda güvenliği sertifikası, tüketilebilirlik onayı veya yasal son tüketim tarihi üretmez. Görünüş, koku veya tek bir sıcaklık ölçümü mikrobiyolojik güvenliği kanıtlamaz.

Raf ömrü elma çeşidi/klonu, hasat olgunluğu, bahçe ve sezon, hasat hasarı, başlangıç kalite durumu, ambalaj, hava dolaşımı, depo sıcaklığı/nemi, etilen ve hastalık yükünden etkilenir. Normal soğuk depoda bile parti bazında farklılık olabilir.

Bu nedenle:
- Evrensel bir "Starking şu kadar gün dayanır" sabiti kullanılmaz.
- Sıcaklık-nem kayıtları tek başına raf ömrünü doğrulamaz.
- Kalibrasyon, aynı çeşit ve benzer hasat/ambalaj/depolama koşullarında toplanmış bağımsız partilerle yapılmalıdır.
- Kalite sınırı (ör. ticari sertlik alt sınırı veya kabul edilebilir çürüme oranı) araştırma protokolünde önceden tanımlanmalıdır.
- Model performansı ayrı partiler üzerinde test edilmeli; MAE ve tahmin aralığı raporlanmalıdır.
- Sensörler düzenli kalibre edilmeli; saat dilimi ve ölçüm aralığı tutarlı olmalıdır.

## Kod doğrulama ve testler

Kaynak kodu kontrollerini çalıştırmak için:

```bash
python -m unittest discover -s tests -v
python -m compileall -q .
```

Testler SQLite yabancı anahtar ayarını, hasat öncesi kayıtların reddedilmesini, ölçüm aralıklarını ve raf ömrü özelliklerinin zaman kesitini doğrular.

## Veri bütünlüğü notları
- SQLite yabancı anahtarları her bağlantıda etkinleştirilir; işlem bağlantıları commit/rollback sonrasında kapatılır.
- Ölçüm ve kalite kontrol zamanları hasat zamanından önce olamaz.
- Sıcaklık ve bağıl nem değerleri tanımlı aralıklarda doğrulanır.
- Yedi günden uzun sensör boşlukları sıcaklık maruziyet hesabında otomatik olarak doldurulmaz.
- Kalibrasyon kayıtları veritabanında saklanır; eğitilmiş model nesnesi şu an uygulama oturumu boyunca bellekte tutulur.

## Veritabanı
SQLite dosyası `agrotrack.db` ilk çalıştırmada otomatik oluşur. Tablolar:
- `batches`: ürün partileri
- `readings`: zaman damgalı sıcaklık/nem/konum/aşama kayıtları
- `quality_checks`: periyodik kalite ölçümleri
- `calibrations`: deneysel model parametreleri ve performans kayıtları

## Deneysel modelin yaklaşımı
Prototipte, her parti için zaman serisi ve kalite ölçümleri bir araya getirilir. Önceden tanımlanan kalite sınırına ulaşma zamanı "raf ömrü sonu" etiketi olarak kullanılır. Eğitim verisi yeterliyse basit bir regresyon modeli, parti başına özetlenmiş sıcaklık/nem maruziyeti ve başlangıç kalite değişkenlerinden kalan süreyi öğrenir.

Aynı partinin ölçümleri eğitim ve test kümelerine bölünmemelidir. Test ayrımı parti bazında yapılır; aksi halde veri sızıntısı ve olduğundan iyi performans riski vardır.

Bu ilk prototipte, yeterli sayıda bağımsız parti/olay yoksa model tahmini kapalı kalır. Çapraz doğrulama parti grupları üzerinden yapılır; raporda hem kontrol noktası bazlı MAE hem de her partiye eşit ağırlık veren MAE gösterilir. Bu metrikler yine de küçük veri kümelerinde belirsizdir ve bağımsız sezon/tesis doğrulamasının yerini tutmaz.

## Önemli sınırlar

Bu yazılım prototiptir. Raf ömrü modeli deneysel araştırma çıktısıdır; gıda güvenliği, tüketilebilirlik veya son kullanma tarihi kararı olarak kullanılmamalıdır. Sensör alanları bulunması, gerçek cihaz entegrasyonunun hazır olduğu anlamına gelmez. Ticari kullanımdan önce kullanıcı/rol yönetimi, tesis bazlı erişim izolasyonu, güvenli yedekleme, denetim kayıtları, gerçek sensör entegrasyonu ve saha doğrulaması tamamlanmalıdır.
