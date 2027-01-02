# Changelog

## 1.1.1
- Sıcaklık-saat birikimi hesabı düzeltildi.
- Gelecek tarihli hasat partisi reddedilir.
- Windows saat dilimi desteği için tzdata eklendi.

## AgroTrack Global Apple 1.1 — pilot foundation
- Standardized timestamp storage to UTC; naive operator-entered times are interpreted as Europe/Istanbul.
- Rejected future measurement and quality-check timestamps (10-minute clock-skew allowance).
- Preserved real zero values instead of converting them to missing values.
- Persisted the locally trained experimental model and its metadata; new records invalidate the stale artifact.
- Added regression tests and GitHub Actions CI.
- Added global commercial architecture and release-gate documentation.
- Clarified that this remains a pilot foundation, not a production multi-tenant platform or food-safety decision system.
