# Işık Kara – web sitesi

İçerik paneli: **isikkara.com/admin** (GitHub hesabıyla giriş)

- `content/` : panelden düzenlenen her şey
  - `blog/` blog yazıları
  - `ekip/` ekip üyeleri (fotoğraf, unvan, eğitim, özgeçmiş)
  - `alanlar/` çalışma alanları
  - `sayfalar/` ana sayfa, hakkımızda, ekip ve çalışma alanları sayfası metinleri, iletişim bilgileri
- `static/` : sitenin tasarım iskeleti (üst menü, alt bilgi, stiller, KVKK ve çerez metinleri)
- `admin/` : panel ayarları
- `build.py` : Netlify her değişiklikte çalıştırır; `content/` verisini tasarıma yerleştirip `public/` klasörüne tam siteyi üretir.

Yerelde denemek için: `pip install -r requirements.txt && python build.py`, sonra `public/` klasörünü açın.
