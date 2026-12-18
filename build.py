"""Işık Kara sitesi: derleyici (site sayfaları + blog).

static/   -> hazır site (mevcut tasarım, dokunulmaz)
content/   -> panelden (Decap CMS) girilen her şey: blog, ekip, çalışma alanları, sayfa metinleri
admin/    -> içerik paneli
public/   -> Netlify'ın yayınladığı klasör (bu betik üretir)

Çalıştırma: python build.py
"""
import hashlib
import copy, html, json, math, os, re, shutil, sys, unicodedata
from datetime import date, datetime, timezone
from email.utils import format_datetime

import markdown
import yaml
from bs4 import BeautifulSoup

ROOT = os.path.dirname(os.path.abspath(__file__))
STATIC, CONTENT, ADMIN, OUT = (os.path.join(ROOT, p) for p in ('static', 'content/blog', 'admin', 'public'))
DOMAIN = os.environ.get('SITE_DOMAIN', 'isikkara.com')
BASE = f'https://{DOMAIN}'
FIRM = {'tr': 'Işık Kara Avukatlık Ortaklığı', 'en': 'Işık Kara Law Partnership'}
MONTHS = ['Ocak', 'Şubat', 'Mart', 'Nisan', 'Mayıs', 'Haziran', 'Temmuz', 'Ağustos', 'Eylül', 'Ekim', 'Kasım', 'Aralık']
MONTHS_EN = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
UI = {
    'tr': {'nav': 'Blog', 'title': 'Blog', 'lead': 'Hukuki gelişmeler, makaleler ve değerlendirmeler',
           'search': 'Yazılarda ara', 'cat': 'Çalışma alanı', 'all': 'Tüm alanlar', 'none': 'Eşleşen yazı bulunamadı.',
           'empty': 'Yakında burada yazılarımızı paylaşacağız.', 'latest': 'Son yazılar', 'allposts': 'Tüm yazılar',
           'contents': 'İçindekiler', 'related': 'İlgili yazılar', 'min': 'dk okuma', 'home': 'Ana sayfa',
           'area_posts': 'Bu alandaki yazılarımız', 'area_link': 'Çalışma alanı',
           'disc': 'Bu yazı genel bilgilendirme amacıyla hazırlanmıştır; hukuki görüş veya tavsiye niteliği taşımaz. '
                   'Somut durumunuz için bir avukata danışmanız önerilir.',
           'rss': 'Işık Kara Avukatlık Ortaklığı – Blog'},
    'en': {'nav': 'Blog', 'title': 'Blog', 'lead': 'Legal updates, articles and commentary',
           'search': 'Search articles', 'cat': 'Practice area', 'all': 'All areas', 'none': 'No matching articles found.',
           'empty': 'We will share our articles here soon.', 'latest': 'Latest articles', 'allposts': 'All articles',
           'contents': 'Contents', 'related': 'Related articles', 'min': 'min read', 'home': 'Home',
           'area_posts': 'Our articles in this area', 'area_link': 'Practice area',
           'disc': 'This article is for general information only and does not constitute legal advice. '
                   'Please consult a lawyer about your specific situation.',
           'rss': 'Işık Kara Law Partnership – Blog'},
}
EXTRA_CSS = '''
/* --- blog --- */
.pubrow.has-img{grid-template-columns:110px minmax(0,1fr) 200px 30px}
.pubrow .photo.thumb{display:block}
.pubrow .meta a{border-bottom:1px solid currentColor}
.reading.notoc{grid-template-columns:minmax(0,760px)}
.reading article h3{font:600 26px/1.25 var(--serif);margin:32px 0 12px}
.reading article ul,.reading article ol{margin:0 0 20px;padding-left:22px}
.reading article li{margin:0 0 8px}
.reading article a{border-bottom:1px solid currentColor}
.reading article blockquote{margin:28px 0;padding:4px 0 4px 24px;border-left:2px solid var(--rule);color:var(--gray);font-style:italic}
.reading article img{max-width:100%;height:auto;display:block;margin:28px 0}
.reading article table{width:100%;border-collapse:collapse;font-size:15px;margin:0 0 24px;display:block;overflow-x:auto}
.reading article th,.reading article td{border-bottom:1px solid var(--rule);padding:10px 12px 10px 0;text-align:left;vertical-align:top}
.reading article hr{border:0;border-top:1px solid var(--rule);margin:40px 0}
.reading article .footnote{font-size:14px;color:var(--gray)}
.reading article .sample{margin-top:48px}
.articlehead .meta a{border-bottom:1px solid #4A4D53}
.toc a.lvl3{padding-left:14px;font-size:13px}
.head.row + div > .pubrow:first-child{border-top:0;padding-top:8px}
.blog-empty{color:var(--gray);font-size:17px}
@media(min-width:901px){.filters{grid-template-columns:2fr 1fr}}
@media(max-width:900px){.pubrow.has-img{grid-template-columns:85px 1fr 20px}.pubrow.has-img .photo{display:none}}
'''
BLOG_JS = r'''(function(){
  var q=document.getElementById('pubSearch'),c=document.getElementById('pubCat'),rows=[].slice.call(document.querySelectorAll('#pubList .pubrow')),nr=document.getElementById('noResults');
  if(!q||!c)return;
  function low(s){return (s||'').toLocaleLowerCase(document.documentElement.lang)}
  function f(){var t=low(q.value.trim()),k=c.value,n=0;rows.forEach(function(r){var ok=(!k||r.dataset.cat===k)&&(!t||low(r.textContent).indexOf(t)>-1);r.hidden=!ok;if(ok)n++;});nr.hidden=n>0;}
  q.addEventListener('input',f);c.addEventListener('change',f);
  var p=new URLSearchParams(location.search);if(p.get('alan')){c.value=p.get('alan');f();}
})();
'''


def slugify(s):
    s = s.replace('ı', 'i').replace('İ', 'i').lower()
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode()
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-')


def url(path, lang):
    p = '/' + path.strip('/') + '/' if path.strip('/') else '/'
    return '/en' + p if lang == 'en' else p


def esc(s):
    return html.escape(str(s or ''), quote=True)


def read_html(rel):
    return BeautifulSoup(open(os.path.join(OUT, rel), encoding='utf-8').read(), 'html.parser')


def write_html(rel, soup):
    path = os.path.join(OUT, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    for link in soup.select('link[href]'):
        href = link['href'].split('?', 1)[0]
        if href.endswith('assets/site.css'):
            link['href'] = href[:-len('site.css')] + css_name
    s = str(soup)
    if not s.lower().startswith('<!doctype'):
        s = '<!doctype html>\n' + s
    open(path, 'w', encoding='utf-8').write(s)


def fmt_date(d, lang):
    return f'{d.day} {MONTHS[d.month-1]} {d.year}' if lang == 'tr' else f'{MONTHS_EN[d.month-1]} {d.day}, {d.year}'


def to_date(v):
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    s = str(v).strip()
    try:
        return datetime.fromisoformat(s.replace('Z', '+00:00')).date()
    except ValueError:
        return datetime.strptime(s[:10], '%d.%m.%Y').date()


# ------------------------------------------------------------------ 1. kopyala
if os.path.exists(OUT):
    shutil.rmtree(OUT)
shutil.copytree(STATIC, OUT)
shutil.copytree(ADMIN, os.path.join(OUT, 'admin'))
with open(os.path.join(OUT, 'assets/site.css'), 'a', encoding='utf-8') as f:
    f.write(EXTRA_CSS)

# Keep the original URL available for previously cached pages.
css_path = os.path.join(OUT, 'assets/site.css')
with open(css_path, 'rb') as css_file:
    css_hash = hashlib.sha256(css_file.read()).hexdigest()[:16]
css_name = f'site.{css_hash}.css'
shutil.copyfile(css_path, os.path.join(OUT, 'assets', css_name))

open(os.path.join(OUT, 'assets/blog.js'), 'w', encoding='utf-8').write(BLOG_JS)
for pre in ('', 'en'):
    for sec in ('ekip', 'calisma-alanlari'):
        d = os.path.join(OUT, pre, sec)
        for x in os.listdir(d):
            if os.path.isdir(os.path.join(d, x)):
                shutil.rmtree(os.path.join(d, x))

# ------------------------------------------------------------------ 2. panelden gelen veriler
def load_yml(rel):
    p = os.path.join(ROOT, rel)
    return (yaml.safe_load(open(p, encoding='utf-8')) or {}) if os.path.exists(p) else {}


def F(d, lang, key, default=''):
    """Önce istenen dil, boşsa Türkçe, boşsa düz alan."""
    for src in (d.get(lang), d.get('tr'), d):
        if isinstance(src, dict):
            v = src.get(key)
            if v not in (None, '', []):
                return v
    return default


def lines(s):
    return [x.strip() for x in str(s or '').splitlines() if x.strip()]


def md(s):
    return markdown.markdown(str(s or ''), extensions=['extra', 'sane_lists']) if str(s or '').strip() else ''


GEN = load_yml('content/sayfalar/iletisim-ve-genel.yml')
HOME = load_yml('content/sayfalar/anasayfa.yml')
ABOUT = load_yml('content/sayfalar/hakkimizda.yml')
TEAMP = load_yml('content/sayfalar/ekip.yml')
AREAP = load_yml('content/sayfalar/calisma-alanlari.yml')

MEMBERS = []
for fn in sorted(os.listdir(os.path.join(ROOT, 'content/ekip'))):
    if not fn.endswith(('.yml', '.yaml')):
        continue
    d = load_yml('content/ekip/' + fn)
    if F(d, 'tr', 'hidden', False) or not F(d, 'tr', 'name'):
        continue
    key = fn.rsplit('.', 1)[0]
    slug = re.sub(r'^(stj-)?av-', '', slugify(key))
    MEMBERS.append({'key': key, 'slug': slug, 'd': d, 'name': str(F(d, 'tr', 'name')).strip()})
MEMBERS.sort(key=lambda m: (float(F(m['d'], 'tr', 'order', 99) or 99), m['name']))

AREA_LIST = []
for fn in sorted(os.listdir(os.path.join(ROOT, 'content/alanlar'))):
    if not fn.endswith(('.yml', '.yaml')):
        continue
    d = load_yml('content/alanlar/' + fn)
    if F(d, 'tr', 'hidden', False) or not F(d, 'tr', 'title'):
        continue
    AREA_LIST.append({'key': slugify(fn.rsplit('.', 1)[0]), 'd': d})
AREA_LIST.sort(key=lambda a: (float(F(a['d'], 'tr', 'order', 99) or 99), F(a['d'], 'tr', 'title')))
AREAS = [a['key'] for a in AREA_LIST]

AREA_NAME = {l: {a['key']: F(a['d'], l, 'title') for a in AREA_LIST} for l in ('tr', 'en')}
AUTHOR = {}
for m in MEMBERS:
    AUTHOR[m['slug']] = m['name']
    AUTHOR[m['key']] = m['name']
SLUG_OF = {**{m['key']: m['slug'] for m in MEMBERS}, **{m['slug']: m['slug'] for m in MEMBERS}}

_shell = read_html('calisma-alanlari/index.html')
GHOST = str(_shell.select_one('section.phead svg.ghost'))
MK = str(read_html('index.html').select_one('.member .ph svg'))
L = {
    'tr': {'home': 'Ana sayfa', 'team': 'Ekibimiz', 'areas': 'Çalışma Alanları', 'title': 'Unvan', 'edu': 'Eğitim',
           'area': 'Çalışma alanı', 'view': 'Profili görüntüle', 'req': 'Görüşme talep edin', 'back': 'Tüm ekibe dön',
           'scope': 'Bu alanda verdiğimiz hizmetler', 'other': 'Diğer çalışma alanları', 'detail': 'Sayfaya git',
           'addr': 'Adres', 'hours': 'Çalışma saatleri', 'map': 'Haritada göster', 'tel': 'Telefon', 'mail': 'E-posta',
           'kep': 'KEP', 'contact': 'İletişim', 'cta_btn': 'İletişime geçin', 'city': 'Şişli / İstanbul', 'about': 'Hakkımızda'},
    'en': {'home': 'Home', 'team': 'Our Team', 'areas': 'Practice Areas', 'title': 'Title', 'edu': 'Education',
           'area': 'Practice area', 'view': 'View profile', 'req': 'Request a meeting', 'back': 'Back to the team',
           'scope': 'Our services in this area', 'other': 'Other practice areas', 'detail': 'Go to page',
           'addr': 'Address', 'hours': 'Office hours', 'map': 'Show on map', 'tel': 'Telephone', 'mail': 'E-mail',
           'kep': 'Registered e-mail (KEP)', 'contact': 'Contact', 'cta_btn': 'Get in touch', 'city': 'Şişli, Istanbul', 'about': 'About'},
}
TEL, MAIL, KEP = (str(F(GEN, 'tr', k) or '').strip() for k in ('phone', 'email', 'kep'))
TELH = 'tel:' + re.sub(r'[^\d+]', '', TEL)


def cta_html(lang):
    return (f'<section class="sec dark cta">{GHOST}<div class="wrap in"><div><h2>{esc(F(GEN, lang, "cta_title"))}</h2>'
            f'<p>{esc(F(GEN, lang, "cta_text"))}</p></div><a class="btn" href="{url("iletisim", lang)}">{L[lang]["cta_btn"]}</a></div></section>')


CTA = {l: cta_html(l) for l in ('tr', 'en')}


def author_name(a, lang):
    return AUTHOR.get(a, FIRM[lang])


def author_url(a, lang):
    return url('ekip/' + SLUG_OF[a], lang) if a in SLUG_OF else url('hakkimizda', lang)


def initials(name):
    w = [x for x in re.sub(r'^(Stj\.?\s*)?Av\.\s*', '', name).split() if x]
    return (w[0][0] + w[-1][0]).upper() if len(w) > 1 else (w[0][:2].upper() if w else '')


def ph(m):
    photo = F(m['d'], 'tr', 'photo')
    img = f'<img src="{esc(photo)}" alt="" loading="lazy" style="object-position:center 18%">' if photo else ''
    return f'<div class="ph" aria-hidden="true">{MK}<span class="ini">{initials(m["name"])}</span>{img}</div>'


def member_card(m, lang):
    dl = ''.join(f'<div><dt>{L[lang][k]}</dt><dd>{esc(F(m["d"], lang, f))}</dd></div>' for k, f in (('edu', 'education'), ('area', 'area')) if F(m['d'], lang, f))
    return (f'<a class="member" href="{url("ekip/" + m["slug"], lang)}">{ph(m)}<p class="role">{esc(F(m["d"], lang, "role"))}</p>'
            f'<h3>{esc(m["name"])}</h3>{"<dl>" + dl + "</dl>" if dl else ""}<span class="go">{L[lang]["view"]}</span></a>')


def area_row(a, lang, i):
    return (f'<a class="prow" href="{url("calisma-alanlari/" + a["key"], lang)}"><span class="pn">{i:02d}</span>'
            f'<h3 class="pt">{esc(F(a["d"], lang, "title"))}</h3><p class="pd">{esc(F(a["d"], lang, "summary"))}</p><span class="pa" aria-hidden="true">→</span></a>')


def set_desc(soup, desc):
    for m in soup.head.find_all('meta'):
        if m.get('name') == 'description' or m.get('property') == 'og:description':
            m['content'] = desc


def frag(h):
    return BeautifulSoup(h, 'html.parser')


def fill(node, h):
    node.clear()
    node.append(frag(h))


# ------------------------------------------------------------------ 3. yazıları oku
posts = []
for fn in sorted(os.listdir(CONTENT)) if os.path.isdir(CONTENT) else []:
    if not fn.endswith('.md'):
        continue
    raw = open(os.path.join(CONTENT, fn), encoding='utf-8').read()
    m = re.match(r'^---\s*\n(.*?)\n---\s*\n?(.*)$', raw, re.S)
    if not m:
        print('UYARI: ön bilgi (front matter) yok, atlandı:', fn)
        continue
    meta = yaml.safe_load(m.group(1)) or {}
    if meta.get('draft'):
        print('taslak, atlandı:', fn)
        continue
    if not meta.get('title'):
        print('UYARI: başlık yok, atlandı:', fn)
        continue
    lang = 'en' if str(meta.get('lang', 'tr')).lower().startswith('en') else 'tr'
    key = fn[:-3]
    p = {
        'key': key, 'slug': slugify(key) or slugify(meta['title']), 'lang': lang,
        'title': str(meta['title']).strip(), 'desc': ' '.join(str(meta.get('description') or '').split()),
        'date': to_date(meta.get('date') or date.today()),
        'updated': to_date(meta['updated']) if meta.get('updated') else None,
        'author': str(meta.get('author') or 'ortaklik'), 'cat': meta.get('category') if meta.get('category') in AREAS else None,
        'image': meta.get('image') or '', 'image_alt': meta.get('image_alt') or '',
        'translation': meta.get('translation') or '', 'body': m.group(2),
    }
    p['url'] = url('blog/' + p['slug'], lang)
    posts.append(p)

seen = {}
for p in posts:  # aynı adres iki kez üretilmesin
    k = (p['lang'], p['slug'])
    if k in seen:
        seen[k] += 1
        p['slug'] += f'-{seen[k]}'
        p['url'] = url('blog/' + p['slug'], p['lang'])
    else:
        seen[k] = 1
posts.sort(key=lambda p: (p['date'], p['title']), reverse=True)
by_key = {p['key']: p for p in posts}
for p in posts:
    t = by_key.get(p['translation'])
    if not t:  # karşı taraftan bağlanmış olabilir
        t = next((o for o in posts if o['translation'] == p['key']), None)
    p['tr_pair'] = t if t and t['lang'] != p['lang'] else None


def md_render(text):
    md = markdown.Markdown(extensions=['extra', 'sane_lists', 'toc'],
                           extension_configs={'toc': {'slugify': lambda v, sep: slugify(v), 'toc_depth': '2-3'}})
    out = md.convert(text)
    return out, md.toc_tokens


for p in posts:
    p['html'], toc = md_render(p['body'])
    p['toc'] = [(t['id'], t['name'], 2) for t in toc] if len(toc) >= 2 else []
    if p['toc']:
        p['toc'] = []
        for t in toc:
            p['toc'].append((t['id'], html.unescape(t['name']), 2))
            for c in t.get('children', []):
                p['toc'].append((c['id'], html.unescape(c['name']), 3))
    words = len(re.sub(r'<[^>]+>', ' ', p['html']).split())
    p['minutes'] = max(1, math.ceil(words / 200))
    if not p['desc']:
        txt = ' '.join(re.sub(r'<[^>]+>', ' ', p['html']).split())
        p['desc'] = (txt[:157].rsplit(' ', 1)[0] + '…') if len(txt) > 160 else txt

print(f'yazı: {len(posts)} (tr {sum(p["lang"]=="tr" for p in posts)}, en {sum(p["lang"]=="en" for p in posts)})')

# ------------------------------------------------------------------ 4. menüye Blog ekle (tüm sayfalar)
def add_nav(soup, lang, current=False):
    bl = url('blog', lang)
    for sel in ('nav.main', '#mnav', 'footer .fgrid'):
        box = soup.select_one(sel)
        if not box:
            continue
        links = [a for a in box.find_all('a', href=True) if a['href'] == url('iletisim', lang)]
        ref = links[-1] if links else None
        if sel == 'footer .fgrid':
            ref = next((a for a in box.select('a.fl') if a['href'] == url('iletisim', lang)), None)
        if ref is None or box.find('a', href=bl):
            continue
        a = soup.new_tag('a', href=bl)
        if 'fl' in (ref.get('class') or []):
            a['class'] = 'fl'
        a.string = UI[lang]['nav']
        ref.insert_before(a)
    if current:
        set_current(soup, lang, current)


def set_current(soup, lang, nav):
    target = url(nav, lang)
    for a in soup.select('nav.main a, #mnav a, footer a.fl'):
        if a.has_attr('aria-current'):
            del a['aria-current']
        if a.get('href') == target:
            a['aria-current'] = 'page'


def site_bits(soup, lang):
    fg = soup.select_one('footer .fgrid')
    if fg:
        cols = fg.find_all('div', recursive=False)
        if len(cols) >= 3:
            cols[1].p.clear()
            cols[1].p.append(frag('<br>'.join(esc(x) for x in lines(F(GEN, 'tr', 'address')))))
            links = ([f'<a href="{TELH}">{esc(TEL)}</a>'] if TEL else []) + ([f'<a href="mailto:{esc(MAIL)}">{esc(MAIL)}</a>'] if MAIL else [])
            cols[2].p.clear()
            cols[2].p.append(frag('<br>'.join(links) if links else f'<a href="{url("iletisim", lang)}">{L[lang]["contact"]}</a>'))
    lp = soup.select_one('footer .legal p')
    if lp and F(GEN, lang, 'footer_note'):
        lp.string = F(GEN, lang, 'footer_note')
    for c in soup.select('main section.cta'):
        c.replace_with(frag(CTA[lang]))


for dp, _, fs in os.walk(OUT):
    if os.sep + 'admin' in dp:
        continue
    for fn in fs:
        if fn.endswith('.html'):
            rel = os.path.relpath(os.path.join(dp, fn), OUT)
            soup = read_html(rel)
            lg = 'en' if soup.html.get('lang') == 'en' else 'tr'
            add_nav(soup, lg)
            site_bits(soup, lg)
            write_html(rel, soup)


# ------------------------------------------------------------------ 5. sayfa şablonu
def pubrow(p, lang):
    img = ''
    if p['image']:
        img = f'<figure class="photo thumb"><img src="{esc(p["image"])}" alt="" loading="lazy"></figure>'
    cat = f'<div class="meta"><span>{esc(AREA_NAME[lang][p["cat"]])}</span></div>' if p['cat'] else ''
    return (f'<a class="pubrow{" has-img" if img else ""}" data-cat="{p["cat"] or ""}" href="{p["url"]}">'
            f'<time datetime="{p["date"].isoformat()}">{p["date"].strftime("%d.%m.%Y")}</time>'
            f'<div>{cat}<h3>{esc(p["title"])}</h3><p>{esc(p["desc"])}</p><div class="meta"><span>{esc(author_name(p["author"], lang))}</span></div></div>'
            f'{img}<span aria-hidden="true">↗</span></a>')


def page(lang, path, title, desc, main_html, alt_urls, og_type='website', og_image=None, jsonld=None, extra_head='', scripts='', nav='blog'):
    soup = read_html(url('hakkimizda', lang).lstrip('/') + 'index.html')
    head = soup.head
    head.title.string = title
    for t in head.find_all(['meta', 'link', 'script']):
        if t.name == 'meta' and (t.get('name') in ('description', 'twitter:card') or (t.get('property') or '').startswith(('og:', 'article:'))):
            t.decompose()
        elif t.name == 'link' and t.get('rel') in (['canonical'], ['alternate']):
            t.decompose()
        elif t.name == 'script' and t.get('type') == 'application/ld+json':
            t.decompose()
    full = BASE + path
    img = og_image or BASE + '/img/og.jpg'
    h = f'<meta name="description" content="{esc(desc)}"><link rel="canonical" href="{full}">'
    for l, u in alt_urls.items():
        h += f'<link rel="alternate" hreflang="{l}" href="{BASE}{u}">'
    if 'tr' in alt_urls:
        h += f'<link rel="alternate" hreflang="x-default" href="{BASE}{alt_urls["tr"]}">'
    h += (f'<meta property="og:type" content="{og_type}"><meta property="og:site_name" content="{FIRM[lang]}">'
          f'<meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}">'
          f'<meta property="og:url" content="{full}"><meta property="og:image" content="{esc(img)}">'
          f'<meta property="og:locale" content="{"tr_TR" if lang == "tr" else "en_US"}"><meta name="twitter:card" content="summary_large_image">')
    h += f'<link rel="alternate" type="application/rss+xml" title="{esc(UI[lang]["rss"])}" href="{url("blog", lang)}rss.xml">'
    h += extra_head
    for j in (jsonld or []):
        h += '<script type="application/ld+json">' + json.dumps(j, ensure_ascii=False).replace('</', '<\\/') + '</script>'
    for node in reversed(BeautifulSoup(h, 'html.parser').contents):
        head.title.insert_after(node)
    main = soup.find('main')
    main.clear()
    main.append(BeautifulSoup(main_html, 'html.parser'))
    add_nav(soup, lang, current=nav)
    other = 'en' if lang == 'tr' else 'tr'
    for a in soup.select('.lang a'):
        l = a.get('hreflang')
        a['href'] = alt_urls.get(l) or url('blog', l)
    if scripts:
        soup.body.append(BeautifulSoup(scripts, 'html.parser'))
    write_html(path.lstrip('/') + 'index.html', soup)


LVL3 = ' class="lvl3"'
ORG = {'@type': 'LegalService', 'name': FIRM['tr'], 'alternateName': FIRM['en'], 'url': BASE + '/', 'image': BASE + '/img/og.jpg'}

# ------------------------------------------------------------------ 5b. sabit sayfaları panel verisiyle güncelle, ekip ve alan sayfalarını üret
SUFFIX = {'tr': ' Işık Kara Avukatlık Ortaklığı, Şişli / İstanbul.', 'en': ' Işık Kara Law Partnership, Şişli, Istanbul.'}
for lang in ('tr', 'en'):
    P = lambda r: url(r, lang).lstrip('/') + 'index.html'
    # ana sayfa
    s = read_html(P(''))
    fill(s.select_one('section.hero h1'), ' '.join(f'<span class="hl">{esc(x)}</span>' for x in lines(F(HOME, lang, 'hero_title'))))
    s.select_one('p.lede').string = F(HOME, lang, 'lede')
    im = s.select_one('.hero-photo img')
    im['src'] = F(HOME, 'tr', 'hero_image') or im['src']
    im['alt'] = F(HOME, lang, 'hero_alt')
    ab = s.select_one('.about')
    ab.h2.string = F(ABOUT, lang, 'about_title')
    ps = ab.select('.txt p')
    ps[0].string, ps[1].string = F(ABOUT, lang, 'about_1'), F(ABOUT, lang, 'about_2')
    fill(s.select_one('main .plist'), ''.join(area_row(a, lang, i + 1) for i, a in enumerate(AREA_LIST)))
    fill(s.select_one('main .team'), ''.join(member_card(m, lang) for m in MEMBERS))
    set_desc(s, F(HOME, lang, 'lede'))
    for sc in s.head.find_all('script', type='application/ld+json'):
        j = json.loads(sc.string)
        if TEL: j['telephone'] = TEL
        if MAIL: j['email'] = MAIL
        sc.string = json.dumps(j, ensure_ascii=False)
    write_html(P(''), s)
    # hakkımızda
    s = read_html(P('hakkimizda'))
    s.select_one('.phead p:not(.crumb)').string = F(ABOUT, lang, 'about_lead')
    ab = s.select_one('.about')
    ab.h2.string = F(ABOUT, lang, 'about_title')
    ps = ab.select('.txt p')
    ps[0].string, ps[1].string = F(ABOUT, lang, 'about_1'), F(ABOUT, lang, 'about_2')
    dk = s.select_one('section.sec.dark:not(.cta)')
    dk.h2.string = F(ABOUT, lang, 'steps_title')
    dk.select_one('.sub').string = F(ABOUT, lang, 'steps_sub')
    fill(dk.select_one('.steps'), ''.join(f'<div class="step"><span class="n">{i + 1}</span><h3>{esc(st.get("title", ""))}</h3><p>{esc(st.get("text", ""))}</p></div>'
                                          for i, st in enumerate(F(ABOUT, lang, 'steps', []) or [])))
    set_desc(s, F(ABOUT, lang, 'about_lead') + SUFFIX[lang])
    write_html(P('hakkimizda'), s)
    # ekip
    s = read_html(P('ekip'))
    s.select_one('.phead p:not(.crumb)').string = F(TEAMP, lang, 'team_lead')
    if F(TEAMP, 'tr', 'team_image'):
        s.select_one('.phead img.bg')['src'] = F(TEAMP, 'tr', 'team_image')
    fill(s.select_one('main .team'), ''.join(member_card(m, lang) for m in MEMBERS))
    set_desc(s, F(TEAMP, lang, 'team_lead') + SUFFIX[lang])
    write_html(P('ekip'), s)
    # çalışma alanları
    s = read_html(P('calisma-alanlari'))
    s.select_one('.phead p:not(.crumb)').string = F(AREAP, lang, 'areas_lead')
    fill(s.select_one('main .plist'), ''.join(
        f'<details class="prow-d" id="ca-{a["key"]}"><summary class="prow"><span class="pn">{i + 1:02d}</span><h3 class="pt">{esc(F(a["d"], lang, "title"))}</h3>'
        f'<p class="pd">{esc(F(a["d"], lang, "summary"))}</p><span class="pa" aria-hidden="true"></span></summary><div class="pbody"><ul>'
        + ''.join(f'<li>{esc(x)}</li>' for x in (F(a['d'], lang, 'services', []) or []))
        + f'<li style="list-style:none;margin-top:6px;margin-left:-18px"><a class="tlink" href="{url("calisma-alanlari/" + a["key"], lang)}">{L[lang]["detail"]}</a></li></ul></div></details>'
        for i, a in enumerate(AREA_LIST)))
    set_desc(s, F(AREAP, lang, 'areas_lead') + SUFFIX[lang])
    write_html(P('calisma-alanlari'), s)
    # iletişim
    s = read_html(P('iletisim'))
    s.select_one('.phead p:not(.crumb)').string = F(GEN, lang, 'contact_lead')
    addr = '<br>'.join(esc(x) for x in lines(F(GEN, 'tr', 'address')))
    mp = F(GEN, 'tr', 'map_url')
    rows = f'<div><dt>{L[lang]["addr"]}</dt><dd>{addr}' + (f'<br><a class="map" href="{esc(mp)}" target="_blank" rel="noopener">{L[lang]["map"]}</a>' if mp else '') + '</dd></div>'
    if TEL: rows += f'<div><dt>{L[lang]["tel"]}</dt><dd><a href="{TELH}">{esc(TEL)}</a></dd></div>'
    if MAIL: rows += f'<div><dt>{L[lang]["mail"]}</dt><dd><a href="mailto:{esc(MAIL)}">{esc(MAIL)}</a></dd></div>'
    if KEP: rows += f'<div><dt>{L[lang]["kep"]}</dt><dd>{esc(KEP)}</dd></div>'
    if F(GEN, lang, 'hours'): rows += f'<div><dt>{L[lang]["hours"]}</dt><dd>{esc(F(GEN, lang, "hours"))}</dd></div>'
    fill(s.select_one('.cinfo dl'), rows)
    set_desc(s, F(GEN, lang, 'contact_lead') + SUFFIX[lang])
    write_html(P('iletisim'), s)

    # ekip üyesi sayfaları
    for m in MEMBERS:
        d = m['d']
        dl = ''.join(f'<div><dt>{L[lang][k]}</dt><dd>{esc(F(d, lang, f))}</dd></div>' for k, f in (('title', 'role'), ('edu', 'education'), ('area', 'area')) if F(d, lang, f))
        bio = md(F(d, lang, 'bio'))
        main = (f'<div class="page" data-route="ekip/{m["slug"]}" data-nav="ekip"><section class="phead">{GHOST}<div class="wrap in"><p class="crumb">'
                f'<a href="{url("", lang)}">{L[lang]["home"]}</a><span aria-hidden="true">/</span><a href="{url("ekip", lang)}">{L[lang]["team"]}</a></p>'
                f'<h1>{esc(m["name"])}</h1><p>{esc(F(d, lang, "role"))}</p></div></section>'
                f'<section class="sec white"><div class="wrap profile">{ph(m)}<div class="b">{"<dl>" + dl + "</dl>" if dl else ""}'
                f'{"<div class=" + chr(34) + "doc" + chr(34) + ">" + bio + "</div>" if bio else ""}'
                f'<div class="actions"><a class="btn solid" href="{url("iletisim", lang)}">{L[lang]["req"]}</a><a class="tlink" href="{url("ekip", lang)}">{L[lang]["back"]}</a></div></div></div></section></div>')
        role = F(d, lang, 'role')
        desc = (f'{m["name"]}, {role}. {FIRM[lang]}, Şişli / İstanbul.' if lang == 'tr' else f'{m["name"]}, {role}. {FIRM[lang]}, Şişli, Istanbul.')
        page(lang, url('ekip/' + m['slug'], lang), f'{m["name"]} | {FIRM[lang]}', desc, main,
             {l: url('ekip/' + m['slug'], l) for l in ('tr', 'en')}, nav='ekip',
             og_image=(BASE + F(d, 'tr', 'photo')) if str(F(d, 'tr', 'photo')).startswith('/') else None)

    # çalışma alanı sayfaları
    for a in AREA_LIST:
        d = a['d']
        t, sm = F(d, lang, 'title'), F(d, lang, 'summary')
        lis = ''.join(f'<li>{esc(x)}</li>' for x in (F(d, lang, 'services', []) or []))
        body = md(F(d, lang, 'body'))
        others = ''.join(area_row(o, lang, i + 1) for i, o in enumerate(AREA_LIST) if o is not a)
        main = (f'<div class="page" data-route="calisma-alanlari/{a["key"]}" data-nav="calisma-alanlari"><section class="phead">{GHOST}<div class="wrap in">'
                f'<p class="crumb"><a href="{url("", lang)}">{L[lang]["home"]}</a><span aria-hidden="true">/</span><a href="{url("calisma-alanlari", lang)}">{L[lang]["areas"]}</a></p>'
                f'<h1>{esc(t)}</h1><p>{esc(sm)}</p></div></section>'
                f'<section class="sec white"><div class="wrap"><div class="doc">{body}{"<h2>" + L[lang]["scope"] + "</h2><ul>" + lis + "</ul>" if lis else ""}</div></div></section>'
                f'<section class="sec alt"><div class="wrap"><div class="head row"><h2>{L[lang]["other"]}</h2></div><div class="plist">{others}</div></div></section>'
                f'{CTA[lang]}</div>')
        title = f'{t} | {FIRM[lang]}, İstanbul' if lang == 'tr' else f'{t} | {FIRM[lang]}, Istanbul'
        desc = sm + (' Şişli / İstanbul’da avukatlık ve hukuki danışmanlık.' if lang == 'tr' else ' Legal advice and representation in Şişli, Istanbul.')
        page(lang, url('calisma-alanlari/' + a['key'], lang), title, desc, main, {l: url('calisma-alanlari/' + a['key'], l) for l in ('tr', 'en')}, nav='calisma-alanlari')


# ------------------------------------------------------------------ 6. liste sayfaları
for lang in ('tr', 'en'):
    ui = UI[lang]
    lp = [p for p in posts if p['lang'] == lang]
    used = [a for a in AREAS if any(p['cat'] == a for p in lp)]
    if lp:
        opts = ''.join(f'<option value="{a}">{esc(AREA_NAME[lang][a])}</option>' for a in used)
        body = (f'<div class="filters"><label><span>{ui["search"]}</span><input id="pubSearch" type="search"></label>'
                f'<label><span>{ui["cat"]}</span><select id="pubCat"><option value="">{ui["all"]}</option>{opts}</select></label></div>'
                f'<div id="pubList">{"".join(pubrow(p, lang) for p in lp)}</div><p id="noResults" hidden>{ui["none"]}</p>')
    else:
        body = f'<p class="blog-empty">{ui["empty"]}</p>'
    main = (f'<div class="page" data-route="blog" data-nav="blog"><section class="phead">{GHOST}<div class="wrap in">'
            f'<h1>{ui["title"]}</h1><p>{ui["lead"]}</p></div></section>'
            f'<section class="sec white"><div class="wrap">{body}</div></section>{CTA[lang]}</div>')
    ld = [{'@context': 'https://schema.org', '@type': 'Blog', 'name': ui['rss'], 'url': BASE + url('blog', lang), 'inLanguage': lang,
           'publisher': ORG, 'blogPost': [{'@type': 'BlogPosting', 'headline': p['title'], 'url': BASE + p['url'],
                                           'datePublished': p['date'].isoformat()} for p in lp[:20]]}]
    page(lang, url('blog', lang), f'{ui["title"]} | {FIRM[lang]}', f'{ui["lead"]}. {FIRM[lang]}, Şişli / İstanbul.' if lang == 'tr' else f'{ui["lead"]}. {FIRM[lang]}, Şişli, Istanbul.',
         main, {'tr': url('blog', 'tr'), 'en': url('blog', 'en')}, jsonld=ld,
         extra_head='' if lp else '<meta name="robots" content="noindex, follow">',
         scripts='<script src="/assets/blog.js" defer></script>' if lp else '')

# ------------------------------------------------------------------ 7. yazı sayfaları
for p in posts:
    lang, ui = p['lang'], UI[p['lang']]
    crumb = f'<a href="{url("blog", lang)}">{ui["title"]}</a>'
    if p['cat']:
        crumb += f'<span aria-hidden="true">/</span><a href="{url("calisma-alanlari/" + p["cat"], lang)}">{esc(AREA_NAME[lang][p["cat"]])}</a>'
    meta = (f'<time datetime="{p["date"].isoformat()}">{fmt_date(p["date"], lang)}</time> · '
            f'<a href="{author_url(p["author"], lang)}">{esc(author_name(p["author"], lang))}</a> · {p["minutes"]} {ui["min"]}')
    cover = ''
    if p['image']:
        cover = f'<div class="wrap"><figure class="photo cover"><img src="{esc(p["image"])}" alt="{esc(p["image_alt"])}"></figure></div>'
    toc = ''
    if p['toc']:
        toc = f'<aside class="toc"><strong>{ui["contents"]}</strong>' + ''.join(
            f'<a href="#{i}"{LVL3 if lv == 3 else ""}>{esc(n)}</a>' for i, n, lv in p['toc']) + '</aside>'
    rel = [o for o in posts if o['lang'] == lang and o is not p and o['cat'] and o['cat'] == p['cat']]
    rel += [o for o in posts if o['lang'] == lang and o is not p and o not in rel]
    related = ''
    if rel:
        related = (f'<section class="sec alt"><div class="wrap"><div class="head row"><h2>{ui["related"]}</h2>'
                   f'<a class="tlink" href="{url("blog", lang)}">{ui["allposts"]}</a></div>'
                   f'<div>{"".join(pubrow(o, lang) for o in rel[:3])}</div></div></section>')
    main = (f'<div class="page" data-route="blog/{p["slug"]}" data-nav="blog">'
            f'<section class="phead articlehead">{GHOST}<div class="wrap in"><p class="crumb">{crumb}</p>'
            f'<h1>{esc(p["title"])}</h1><p>{esc(p["desc"])}</p><div class="meta">{meta}</div></div></section>'
            f'<section class="sec white">{cover}<div class="wrap reading{"" if toc else " notoc"}">{toc}'
            f'<article>{p["html"]}<p class="sample">{ui["disc"]}</p></article></div></section>'
            f'{related}{CTA[lang]}</div>')
    alts = {lang: p['url']}
    if p['tr_pair']:
        alts[p['tr_pair']['lang']] = p['tr_pair']['url']
    img_abs = (p['image'] if p['image'].startswith('http') else BASE + p['image']) if p['image'] else None
    art = {'@context': 'https://schema.org', '@type': 'BlogPosting', 'headline': p['title'][:110], 'description': p['desc'],
           'datePublished': p['date'].isoformat(), 'dateModified': (p['updated'] or p['date']).isoformat(), 'inLanguage': lang,
           'mainEntityOfPage': BASE + p['url'], 'image': img_abs or BASE + '/img/og.jpg',
           'author': {'@type': 'Person', 'name': author_name(p['author'], lang), 'url': BASE + author_url(p['author'], lang)}
           if p['author'] in AUTHOR else ORG, 'publisher': ORG}
    if p['cat']:
        art['articleSection'] = AREA_NAME[lang][p['cat']]
    crumbs = {'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [
        {'@type': 'ListItem', 'position': 1, 'name': ui['home'], 'item': BASE + url('', lang)},
        {'@type': 'ListItem', 'position': 2, 'name': ui['title'], 'item': BASE + url('blog', lang)},
        {'@type': 'ListItem', 'position': 3, 'name': p['title'], 'item': BASE + p['url']}]}
    extra = f'<meta property="article:published_time" content="{p["date"].isoformat()}">'
    if p['updated']:
        extra += f'<meta property="article:modified_time" content="{p["updated"].isoformat()}">'
    page(lang, p['url'], f'{p["title"]} | {FIRM[lang]}', p['desc'], main, alts, og_type='article', og_image=img_abs,
         jsonld=[art, crumbs], extra_head=extra)

# ------------------------------------------------------------------ 8. ana sayfa + çalışma alanı sayfalarına son yazılar
for lang in ('tr', 'en'):
    lp = [p for p in posts if p['lang'] == lang]
    if not lp:
        continue
    rel = url('', lang).lstrip('/') + 'index.html'
    soup = read_html(rel)
    sec = (f'<section class="sec white"><div class="wrap"><div class="head row"><h2>{UI[lang]["latest"]}</h2>'
           f'<a class="tlink" href="{url("blog", lang)}">{UI[lang]["allposts"]}</a></div><div>{"".join(pubrow(p, lang) for p in lp[:3])}</div></div></section>')
    cta = soup.select_one('main section.cta')
    (cta.insert_before if cta else soup.find('main').append)(BeautifulSoup(sec, 'html.parser'))
    write_html(rel, soup)
    for a in AREAS:
        ap = [p for p in lp if p['cat'] == a]
        if not ap:
            continue
        rel = url('calisma-alanlari/' + a, lang).lstrip('/') + 'index.html'
        soup = read_html(rel)
        more = f'{url("blog", lang)}?alan={a}'
        sec = (f'<section class="sec white"><div class="wrap"><div class="head row"><h2>{UI[lang]["area_posts"]}</h2>'
               f'<a class="tlink" href="{more}">{UI[lang]["allposts"]}</a></div><div>{"".join(pubrow(p, lang) for p in ap[:3])}</div></div></section>')
        alt = soup.select_one('main section.sec.alt')
        (alt.insert_before if alt else soup.find('main').append)(BeautifulSoup(sec, 'html.parser'))
        write_html(rel, soup)

# ------------------------------------------------------------------ 9. RSS
for lang in ('tr', 'en'):
    lp = [p for p in posts if p['lang'] == lang][:30]
    items = ''.join(
        f'<item><title>{esc(p["title"])}</title><link>{BASE}{p["url"]}</link><guid>{BASE}{p["url"]}</guid>'
        f'<pubDate>{format_datetime(datetime(p["date"].year, p["date"].month, p["date"].day, 9, tzinfo=timezone.utc))}</pubDate>'
        f'<description>{esc(p["desc"])}</description></item>' for p in lp)
    rss = (f'<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>{esc(UI[lang]["rss"])}</title>'
           f'<link>{BASE}{url("blog", lang)}</link><description>{esc(UI[lang]["lead"])}</description><language>{lang}</language>{items}</channel></rss>\n')
    os.makedirs(os.path.join(OUT, url('blog', lang).lstrip('/')), exist_ok=True)
    open(os.path.join(OUT, url('blog', lang).lstrip('/'), 'rss.xml'), 'w', encoding='utf-8').write(rss)

# ------------------------------------------------------------------ 10. site haritası + robots
def sm_url(tr_u, en_u, lang, last=None):
    loc = tr_u if lang == 'tr' else en_u
    alts = ''
    if tr_u and en_u:
        alts = f'<xhtml:link rel="alternate" hreflang="tr" href="{BASE}{tr_u}"/><xhtml:link rel="alternate" hreflang="en" href="{BASE}{en_u}"/>'
    return f'<url><loc>{BASE}{loc}</loc>{f"<lastmod>{last}</lastmod>" if last else ""}{alts}</url>'


sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">']
routes = ['', 'hakkimizda', 'calisma-alanlari'] + ['calisma-alanlari/' + a['key'] for a in AREA_LIST] + ['ekip'] + ['ekip/' + m['slug'] for m in MEMBERS] + ['iletisim', 'kvkk', 'cerez']
for r in routes:
    for lang in ('tr', 'en'):
        sm.append(sm_url(url(r, 'tr'), url(r, 'en'), lang))
for lang in ('tr', 'en'):
    if any(p['lang'] == lang for p in posts):
        sm.append(sm_url(url('blog', 'tr'), url('blog', 'en'), lang, max(p['date'] for p in posts if p['lang'] == lang).isoformat()))
for p in posts:
    alts = ''
    if p['tr_pair']:
        alts = (f'<xhtml:link rel="alternate" hreflang="{p["lang"]}" href="{BASE}{p["url"]}"/>'
                f'<xhtml:link rel="alternate" hreflang="{p["tr_pair"]["lang"]}" href="{BASE}{p["tr_pair"]["url"]}"/>')
    sm.append(f'<url><loc>{BASE}{p["url"]}</loc><lastmod>{(p["updated"] or p["date"]).isoformat()}</lastmod>{alts}</url>')
sm.append('</urlset>')
open(os.path.join(OUT, 'sitemap.xml'), 'w', encoding='utf-8').write('\n'.join(sm) + '\n')
rb = os.path.join(OUT, 'robots.txt')
r = open(rb, encoding='utf-8').read()
if 'Disallow: /admin/' not in r:
    r = r.replace('Allow: /\n', 'Allow: /\nDisallow: /admin/\n', 1)
open(rb, 'w', encoding='utf-8').write(r)

# ------------------------------------------------------------------ 10b. panel: yazar ve alan seçeneklerini güncel tut
cfg_path = os.path.join(OUT, 'admin/config.yml')
cfg = yaml.safe_load(open(cfg_path, encoding='utf-8'))
for col in cfg['collections']:
    for f in col.get('fields', []):
        if col['name'] == 'blog' and f['name'] == 'author':
            f['options'] = [{'label': FIRM['tr'], 'value': 'ortaklik'}] + [{'label': m['name'], 'value': m['slug']} for m in MEMBERS]
        if col['name'] == 'blog' and f['name'] == 'category':
            f['options'] = [{'label': AREA_NAME['tr'][a], 'value': a} for a in AREAS]
yaml.safe_dump(cfg, open(cfg_path, 'w', encoding='utf-8'), allow_unicode=True, sort_keys=False, width=1000)

# ------------------------------------------------------------------ 11. büyük görselleri küçült
try:
    from PIL import Image, ImageOps
    for d, fn in [(d, f) for d in (os.path.join(OUT, 'img/blog'), os.path.join(OUT, 'img/yuklenen')) if os.path.isdir(d) for f in os.listdir(d)]:
        fp = os.path.join(d, fn)
        if not fn.lower().endswith(('.jpg', '.jpeg', '.png', '.webp')):
            continue
        try:
            im = Image.open(fp)
            im = ImageOps.exif_transpose(im)
            if im.width > 1600 or os.path.getsize(fp) > 600_000:
                im.thumbnail((1600, 1600))
                if fn.lower().endswith(('.jpg', '.jpeg')):
                    im.convert('RGB').save(fp, quality=82, optimize=True, progressive=True)
                else:
                    im.save(fp, optimize=True)
        except Exception as e:
            print('görsel işlenemedi:', fn, e)
except ImportError:
    print('Pillow yok; görseller olduğu gibi bırakıldı')

print('tamam ->', OUT)
