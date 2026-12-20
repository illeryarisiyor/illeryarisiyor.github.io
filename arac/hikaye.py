"""Iller Yarisiyor - "YENI BOLUM YAYINDA!" hikayesi (cihan 20 Ara: onayli rutin, reklam yok).

YouTube'da bir video herkese acik hale gelince Instagram @illeryarisiyor.ai ve Facebook "Iller Yarisiyor" Sayfasi'nda
dikey (1080x1920) bir hikaye paylasir. Saatlik "Harita guncelle" isinde calisir (bilgisayar kapaliyken de).
SADECE Iller hesaplari: kisisel hesap ve "Cihan Test" sayfasi ASLA kullanilmaz (sayfa kimligi sabit kontrol edilir).

Tetik: kanalin yuklemeler listesi (playlistItems, 1 birim). API anahtariyla bu liste yalnizca HERKESE ACIK videolari
verir; planli/gizli videolar gorunmez. hikaye/durum.json'daki 'gorulen' listesinde olmayan yeni bir video = yeni yayina
girmis video. Ilk calismada liste sadece kaydedilir, geriye donuk paylasim YAPILMAZ.

  python arac/hikaye.py              normal tur (Actions)
  python arac/hikaye.py --dene ID    o video icin hemen hikaye (elle deneme; ayni video iki kez paylasilmaz)
  python arac/hikaye.py --gorsel ID  sadece gorseli uretir (hikaye/onizleme-ID.jpg), paylasmaz
Ortam: YT_API_KEY, IG_TOKEN (Sayfa erisim belirteci), IG_ID.
"""
import datetime, io, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageFilter

K = Path(__file__).resolve().parent.parent
H = K / 'hikaye'
DURUM = H / 'durum.json'
KANAL = 'UChQdKHcoI7gbrTQy7-_eVIg'          # Iller Yarisiyor
SAYFA = '1509286022266889'                   # Iller Yarisiyor Facebook Sayfasi (Cihan Test DEGIL)
G = 'https://graph.facebook.com/v22.0'
EN_ESKI_SAAT = 48     # yayin tarihi bundan eskiyse (ornegin eski video yeniden acildiysa) paylasma
TUR_BASINA = 2        # bir turda en fazla bu kadar hikaye

W, HH = 1080, 1920
BG, BG2, INK, YEL, RED, TXT = (28, 18, 54), (42, 27, 78), (30, 18, 46), (255, 210, 63), (229, 37, 30), (244, 238, 255)


def log(*a):
    print(time.strftime('%H:%M:%S'), '[hikaye]', *a, flush=True)


# ---------------- istekler ----------------
def _istek(url, veri=None, govde=None, basliklar=None):
    if govde is None and veri is not None:
        govde = urllib.parse.urlencode(veri).encode()
    req = urllib.request.Request(url, data=govde, headers=basliklar or {}, method='POST' if govde is not None else 'GET')
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise RuntimeError(f'hata {e.code}: {e.read().decode(errors="replace")[:400]}')


def yt(yol, **p):
    try:
        import kota
        kota.ekle(1)
    except Exception:
        pass
    p['key'] = os.environ['YT_API_KEY']
    return _istek(f'https://www.googleapis.com/youtube/v3/{yol}?' + urllib.parse.urlencode(p))


def fb(yol, veri=None, **p):
    p['access_token'] = os.environ['IG_TOKEN']
    return _istek(f'{G}/{yol}?' + urllib.parse.urlencode(p), veri)


def fb_post(yol, veri):
    return _istek(f'{G}/{yol}', dict(veri, access_token=os.environ['IG_TOKEN']))


def hesap_kontrol():
    me = fb('me', fields='id,name')
    if me.get('id') != SAYFA:
        sys.exit(f'YANLIS SAYFA ({me.get("name")!r}) - hikaye paylasilmadi')
    u = fb(os.environ['IG_ID'], fields='username').get('username', '')
    if not u.lower().startswith('illeryarisiyor'):
        sys.exit(f'YANLIS INSTAGRAM HESABI ({u!r}) - hikaye paylasilmadi')
    return me['name'], u


# ---------------- gorsel ----------------
def _font(boyut):
    return ImageFont.truetype(str(K / 'fredoka.ttf'), boyut)


def _kapsam():
    try:
        from fontTools.ttLib import TTFont
        return set(TTFont(str(K / 'fredoka.ttf')).getBestCmap())
    except Exception:
        return None


def temiz_baslik(t):
    t = re.sub(r'#\w+', '', t)
    t = re.sub(r'\s*\|\s*', ' | ', t)
    kap = _kapsam()
    if kap:
        t = ''.join(c for c in t if ord(c) in kap or c == ' ')
    t = re.sub(r'\s+', ' ', t).strip(' |-')
    return t


def _sar(ciz, metin, font, genislik):
    satir, s = [], ''
    for k in metin.split():
        d = (s + ' ' + k).strip()
        if ciz.textlength(d, font=font) <= genislik:
            s = d
        else:
            if s:
                satir.append(s)
            s = k
    if s:
        satir.append(s)
    return satir


def _yazi(ciz, xy, metin, font, renk, kalin=8, golge=True):
    x, y = xy
    if golge:
        ciz.text((x, y + 8), metin, font=font, fill=INK, anchor='mm', stroke_width=kalin, stroke_fill=INK)
    ciz.text((x, y), metin, font=font, fill=renk, anchor='mm', stroke_width=kalin, stroke_fill=INK)


def _kapak(vid):
    for ad in ('oar2.jpg', 'maxresdefault.jpg', 'hq720.jpg', 'hqdefault.jpg'):
        try:
            with urllib.request.urlopen(f'https://i.ytimg.com/vi/{vid}/{ad}', timeout=30) as r:
                im = Image.open(io.BytesIO(r.read())).convert('RGB')
            if im.width >= 400:
                return im
        except Exception:
            continue
    raise RuntimeError('kapak indirilemedi')


def gorsel(vid, baslik):
    im = Image.new('RGB', (W, HH), BG)
    c = ImageDraw.Draw(im)
    # sitedeki gibi isinlar
    import math
    ox, oy = W / 2, 560
    for i in range(0, 360, 16):
        a1, a2 = math.radians(i), math.radians(i + 8)
        c.polygon([(ox, oy), (ox + 3000 * math.cos(a1), oy + 3000 * math.sin(a1)), (ox + 3000 * math.cos(a2), oy + 3000 * math.sin(a2))], fill=BG2)

    # ust serit: YENI BOLUM YAYINDA!  (IG ust 250 px profil/cubuk alani: bos birakildi)
    c.rounded_rectangle((90, 262, 990, 412), radius=75, fill=RED, outline=INK, width=10)
    f = _font(66); kel = "YENİ BÖLÜM YOUTUBE'DA!".split(); ara = 28   # fontun boslugu dar: kelimeler ayri dizilir
    gen = [c.textlength(k, font=f) for k in kel]; x = W / 2 - (sum(gen) + ara * (len(kel) - 1)) / 2
    for k, g in zip(kel, gen):
        _yazi(c, (x + g / 2, 334), k, f, YEL, kalin=7); x += g + ara

    kap = _kapak(vid)
    dikey = kap.height > kap.width
    if dikey:
        kw, kh = 480, 853
        ky = 440
    else:
        kw, kh = 980, 551
        ky = 560
    kap = kap.resize((kw, kh), Image.LANCZOS)
    kx = (W - kw) // 2
    golge = Image.new('L', (W, HH), 0)
    ImageDraw.Draw(golge).rounded_rectangle((kx, ky + 18, kx + kw, ky + kh + 18), radius=36, fill=170)
    im.paste(INK, (0, 0), golge.filter(ImageFilter.GaussianBlur(10)))
    maske = Image.new('L', (kw, kh), 0)
    ImageDraw.Draw(maske).rounded_rectangle((0, 0, kw - 1, kh - 1), radius=32, fill=255)
    im.paste(kap, (kx, ky), maske)
    c = ImageDraw.Draw(im)
    c.rounded_rectangle((kx - 5, ky - 5, kx + kw + 5, ky + kh + 5), radius=36, outline=INK, width=10)
    # oynat dugmesi: kartin alt kenarinda (icerigi kapatmasin)
    px, py, r = W / 2, ky + kh, 54
    c.ellipse((px - r, py - r, px + r, py + r), fill=RED, outline=INK, width=8)
    c.polygon([(px - 16, py - 27), (px - 16, py + 27), (px + 30, py)], fill='white')

    # baslik
    y0 = ky + kh + 70
    alt_sinir = 1515
    for boyut in (66, 60, 54, 48, 44):
        f = _font(boyut)
        satir = _sar(c, baslik, f, 940)
        if y0 + len(satir) * (boyut + 14) <= alt_sinir and len(satir) <= (2 if dikey else 4):
            break
    satir = satir[:2 if dikey else 4]
    y = y0 + (boyut + 14) / 2
    for s in satir:
        _yazi(c, (W / 2, y), s, f, TXT, kalin=6, golge=False)
        y += boyut + 14

    # alt cagri (IG alt 250 px cevap alani: bos birakildi)
    c.rounded_rectangle((150, 1530, 930, 1650), radius=60, fill=YEL, outline=INK, width=9)
    _yazi(c, (W / 2 + 34, 1588), 'Abone ol, zili aç!', _font(58), INK, kalin=0, golge=False)
    zx, zy = 248, 1588   # zil
    c.pieslice((zx - 32, zy - 38, zx + 32, zy + 26), 180, 360, fill=RED, outline=INK, width=4)
    c.rectangle((zx - 32, zy - 6, zx + 32, zy + 14), fill=RED, outline=INK, width=4)
    c.rounded_rectangle((zx - 42, zy + 10, zx + 42, zy + 22), radius=6, fill=RED, outline=INK, width=4)
    c.ellipse((zx - 10, zy + 20, zx + 10, zy + 38), fill=INK)
    c.ellipse((zx - 7, zy - 50, zx + 7, zy - 36), fill=INK)
    _yazi(c, (W / 2, 1700), 'Link profilde: YouTube İller Yarışıyor', _font(42), TXT, kalin=5, golge=False)
    buf = io.BytesIO()
    im.save(buf, 'JPEG', quality=92)
    return buf.getvalue()


# ---------------- paylasim ----------------
def _cok_parcali(alanlar, dosya_adi, veri):
    sinir = 'hikaye' + str(int(time.time() * 1000))
    gov = b''
    for k, v in alanlar.items():
        gov += f'--{sinir}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    gov += (f'--{sinir}\r\nContent-Disposition: form-data; name="source"; filename="{dosya_adi}"\r\n'
            'Content-Type: image/jpeg\r\n\r\n').encode() + veri + f'\r\n--{sinir}--\r\n'.encode()
    return gov, {'Content-Type': f'multipart/form-data; boundary={sinir}'}


def fb_hikaye(jpg, vid):
    gov, bas = _cok_parcali({'published': 'false', 'access_token': os.environ['IG_TOKEN']}, f'{vid}.jpg', jpg)
    foto = _istek(f'{G}/{SAYFA}/photos', govde=gov, basliklar=bas)
    r = fb_post(f'{SAYFA}/photo_stories', {'photo_id': foto['id']})
    if not r.get('success', True) and not r.get('post_id'):
        raise RuntimeError(f'FB hikaye basarisiz: {r}')
    url = max(fb(foto['id'], fields='images').get('images', []), key=lambda x: x.get('width', 0)).get('source')
    return foto['id'], r.get('post_id'), url


def ig_hikaye(resim_url):
    igid = os.environ['IG_ID']
    k = fb_post(f'{igid}/media', {'media_type': 'STORIES', 'image_url': resim_url})
    st = {}
    for _ in range(36):
        st = fb(k['id'], fields='status_code')
        if st.get('status_code') in ('FINISHED', 'ERROR', 'EXPIRED'):
            break
        time.sleep(5)
    if st.get('status_code') != 'FINISHED':
        raise RuntimeError(f'IG kap durumu {st}')
    r = fb_post(f'{igid}/media_publish', {'creation_id': k['id']})
    return r['id']


def paylas(vid, baslik, durum):
    kayit = durum['paylasilan'].setdefault(vid, {'baslik': baslik})
    jpg = gorsel(vid, temiz_baslik(baslik))
    H.mkdir(exist_ok=True)
    (H / f'{vid}.jpg').write_bytes(jpg)
    url = None
    if not kayit.get('fb'):
        try:
            foto, post, url = fb_hikaye(jpg, vid)
            kayit.update(fb=post or foto, fb_foto=foto, fb_zaman=_simdi())
            log(vid, 'FB hikaye paylasildi', post or foto)
        except Exception as e:
            kayit['fb_hata'] = str(e)[:300]; log(vid, 'FB HATA', e)
    if not kayit.get('ig'):
        adaylar = [u for u in (url, f'https://raw.githubusercontent.com/illeryarisiyor/illeryarisiyor.github.io/main/hikaye/{vid}.jpg') if u]
        for u in adaylar:
            try:
                kayit.update(ig=ig_hikaye(u), ig_zaman=_simdi()); kayit.pop('ig_hata', None)
                log(vid, 'IG hikaye paylasildi', kayit['ig']); break
            except Exception as e:
                kayit['ig_hata'] = str(e)[:300]; log(vid, 'IG HATA', e)
    kayit['deneme'] = kayit.get('deneme', 0) + 1


def _simdi():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')


def durum_oku():
    d = json.loads(DURUM.read_text(encoding='utf-8')) if DURUM.exists() else {}
    d.setdefault('gorulen', []); d.setdefault('paylasilan', {})
    return d


def durum_yaz(d):
    H.mkdir(exist_ok=True)
    d['gorulen'] = d['gorulen'][-300:]
    DURUM.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding='utf-8')


def tur():
    d = durum_oku()
    ilk = not DURUM.exists()
    r = yt('playlistItems', part='contentDetails,snippet', playlistId='UU' + KANAL[2:], maxResults=50)
    ogeler = [(i['contentDetails']['videoId'], i['snippet']['title'], i['contentDetails'].get('videoPublishedAt', '')) for i in r.get('items', [])]
    if ilk:
        d['gorulen'] = [v for v, _, _ in ogeler]; d['baslangic'] = _simdi()
        durum_yaz(d); log('ilk calisma: mevcut', len(ogeler), 'video kaydedildi, paylasim yok'); return
    yeni = [o for o in ogeler if o[0] not in d['gorulen']]
    # yarim kalanlar (FB ya da IG basarisiz, en fazla 3 deneme)
    yarim = [(v, k['baslik'], '') for v, k in d['paylasilan'].items() if (not k.get('fb') or not k.get('ig')) and k.get('deneme', 0) < 3]
    if not yeni and not yarim:
        log('yeni video yok'); return
    hesap_kontrol()
    simdi = datetime.datetime.now(datetime.timezone.utc)
    sayi = 0
    for vid, baslik, zaman in yeni:
        d['gorulen'].append(vid)
        try:
            yas = (simdi - datetime.datetime.fromisoformat(zaman.replace('Z', '+00:00'))).total_seconds() / 3600
        except Exception:
            yas = 0
        if yas > EN_ESKI_SAAT:
            log(vid, f'eski video ({yas:.0f} saat), paylasilmadi'); continue
        if sayi >= TUR_BASINA:
            d['gorulen'].remove(vid); continue   # sonraki tura kalsin
        paylas(vid, baslik, d); sayi += 1
        durum_yaz(d)
    for vid, baslik, _ in yarim:
        if vid not in [y[0] for y in yeni] and sayi < TUR_BASINA:
            paylas(vid, baslik, d); sayi += 1
    durum_yaz(d)


def dene(vid):
    if not DURUM.exists():
        tur()   # ilk kayit: mevcut liste 'gorulen' olur, boylece eski videolar sonra paylasilmaz
    d = durum_oku()
    k = d['paylasilan'].get(vid, {})
    if k.get('fb') and k.get('ig'):
        sys.exit(f'{vid}: hikaye zaten paylasildi')
    hesap_kontrol()
    v = yt('videos', part='snippet,status', id=vid).get('items', [])
    if not v or v[0]['status']['privacyStatus'] != 'public' or v[0]['snippet']['channelId'] != KANAL:
        sys.exit(f'{vid}: herkese acik Iller videosu degil')
    if vid not in d['gorulen']:
        d['gorulen'].append(vid)
    paylas(vid, v[0]['snippet']['title'], d)
    durum_yaz(d)


if __name__ == '__main__':
    a = sys.argv[1:]
    if a[:1] == ['--dene']:
        dene(a[1])
    elif a[:1] == ['--gorsel']:
        b = a[2] if len(a) > 2 else 'Deneme basligi'
        H.mkdir(exist_ok=True); (H / f'onizleme-{a[1]}.jpg').write_bytes(gorsel(a[1], temiz_baslik(b))); print('tamam')
    else:
        tur()
