# Işık Kara – web sitesi

- `static/` : sitenin hazır sayfaları (tasarım). Elle değiştirmeyin; yeni tasarım sürümünde bu klasör yenilenir.
- `content/blog/` : blog yazıları. İçerik panelinden (isikkara.com/admin) eklenir.
- `admin/` : içerik paneli (Decap CMS) ayarları.
- `build_blog.py` : Netlify her değişiklikte bunu çalıştırır; blog sayfalarını, ana sayfadaki "Son yazılar" bölümünü, site haritasını ve RSS'i üretir. Çıktı `public/` klasörüdür.

Yerelde denemek için: `pip install -r requirements.txt && python build_blog.py`, sonra `public/` klasörünü açın.
