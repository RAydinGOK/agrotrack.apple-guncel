# Changelog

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
