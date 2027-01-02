# AgroTrack Apple — düzeltilmiş prototip

Starking elması için parti, depo sıcaklık/nem ve kalite ölçümü kayıtları tutan Streamlit prototipi.

## Windows / PowerShell ile çalıştırma

```powershell
cd agrotrack_test
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

PowerShell etkinleştirme politikası nedeniyle sanal ortamı etkinleştiremiyorsanız yukarıdaki gibi `.venv\Scripts\python.exe` yolunu doğrudan kullanabilirsiniz.

## Demo

Sahte örnek verilerle ayrı veritabanında başlatmak için:

```powershell
$env:AGROTRACK_DEMO="1"
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Demo verileri gerçek ölçüm değildir. Demo ortamında hassas veya gerçek müşteri verisi girmeyin.

## Bu sürümde yapılan düzeltmeler

- Gelecek tarihli hasat partilerinin kaydedilmesi engellendi.
- Newton (N) kuvvetinin, prob temas alanı olmadan kgf/cm² basınç gibi çevrilmesi engellendi. N girişi için prob alanı zorunlu hale getirildi.
- Yedi günden uzun sensör veri boşlukları zaman ağırlıklı ortalamaya dahil edilmiyor; uygun aralık yoksa sıcaklık özelliği eksik (`NaN`) bırakılıyor.
- Temel regresyon testleri `test_core.py` dosyasına eklendi.

## Test

```powershell
.\.venv\Scripts\python.exe -m unittest -v
.\.venv\Scripts\python.exe -m compileall -q .
```

## Önemli sınırlar

Bu yazılım prototiptir. Raf ömrü modeli deneysel araştırma çıktısıdır; gıda güvenliği, tüketilebilirlik veya son kullanma tarihi kararı olarak kullanılmamalıdır. Sensör alanları bulunması, gerçek cihaz entegrasyonunun hazır olduğu anlamına gelmez. Ticari kullanımdan önce kullanıcı/rol yönetimi, tesis bazlı erişim izolasyonu, güvenli yedekleme, denetim kayıtları, gerçek sensör entegrasyonu ve saha doğrulaması tamamlanmalıdır.
