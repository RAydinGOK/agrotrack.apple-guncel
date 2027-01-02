# Changelog

## 0.4.4
- Gelecek tarihli hasat partileri reddedilir.
- N biriminden dönüşüm için prob temas alanı zorunludur.
- 7 günden uzun boşluklar dışında veri yoksa ortalama sıcaklık boş bırakılır.
- MIT lisansı ve demo modu paketlendi.

## 0.4.1
- Gelecek tarihli elle girişler ve boş kalite kayıtları reddedilir.
- Sertlik 15 kg/cm² üst sınırıyla denetlenir.
- Nişasta skalası kutusundaki örnek metin artık veri olarak kaydedilmez.
- Sertlik birimi tek biçimde yazılır: kg/cm².

## 0.4.0
- Kalite ölçümüne SÇKM (°Brix), nişasta indeksi ve kullanılan nişasta skalası alanları eklendi.
- Sertlik N veya kg/cm² olarak girilebilir; Streif hesabı öncesinde kg/cm² birimine dönüştürülür.
- Streif olgunluk indeksi ölçümlerden hesaplanır ve kalite geçmişinde grafiklenir.
- Eski SQLite veritabanları için geriye uyumlu şema geçişi eklendi.
- Streif hesabı ve sertlik birimi dönüşümü için otomatik testler eklendi.
- Evrensel hasat eşiği tanımlanmadı; nişasta skalası ve protokolün açıkça kaydedilmesi sağlandı.

## 0.3.1
- Ölçülmeyen alanların 0 olarak kaydedilmesi düzeltildi (0.3.0'da uygulanmamıştı).
- CSV'de gün.ay.yıl tarihleri doğru okunur; gelecek tarihli ve yinelenen satırlar reddedilir.

## 0.3.0
- Sıcaklık birikimi ve saat dilimi hataları düzeltildi.
- Ölçülmeyen değerler boş kaydedilir; gerçek 0 korunur.
- Parti bazında tahmini eşik (bozulma) tarihi eklendi.
- CSV ölçüm yükleme, kayıt silme ve zaman ağırlıklı ortalama sıcaklık eklendi.

## 0.2.0 – İlk sağlamlaştırma turu

- SQLite yabancı anahtar ve bekleme ayarları her bağlantıda etkinleştirildi; veritabanı işlem bağlantıları her durumda kapatılır.
- Hasat öncesi ölçüm/kalite kayıtları ve geçersiz sayısal değerler engellendi.
- Sıcaklık maruziyeti hesabında yedi günden uzun ölçüm boşlukları otomatik birleştirilmez.
- Model özellikleri ilgili kalite kontrol zamanına kadar kesilerek gelecek veri sızıntısı engellendi.
- Grup bazlı çapraz doğrulama korundu; kontrol noktası MAE yanında her partiye eşit ağırlıklı MAE raporlandı.
- Kalite endpoint'ine ulaştığı bilinen partiler için kalan süre tahmini kapatıldı.
- Yeni veri eklendiğinde eski oturum modeli geçersiz kılındı.
- Kalibrasyon metrikleri SQLite veritabanına kaydedilir.
- Otomatik birim testleri eklendi.
