"""TAŞ-KAĞIT-MAKAS turları (cihan 21 Ara: "canlı haritada yeni sonuca göre şekillensin", "kimler o oyu vermiş gösterelim").
Saatlik "Harita guncelle" işinde çalışır (guncelle.yml).

  - "Ankara Makas" gibi yorumları okur (YouTube + Instagram), zamanına göre turlara dağıtır, tkm/turlar.json'u yazar (tkm.html okur).
  - Oy: kişi başına TURDA 1 (cihan 22 Ara: "her kişi için oy 1 kez, birden fazla yazsa da 1 kez sayılır"); ilk geçerli yorum sayılır.
    Farklı platform farklı kişi demektir (cihan 22 Ara): YouTube ve Instagram ayrı sayılır. İlin eli en çok yazılan el; eşitlikte önce yazılan.
  - Tur kapanıp okuma tamamlanınca sayım dondurulur (gizli depo: tkm/tur-NN.json); sonradan silinen/yazılan yorum sonucu değiştirmez.
  - Hamiyet'in eli gizli depodaki tkm/kilit.json'dadır; YALNIZ o turun videosu herkese açık olunca turlar.json'a girer.
    Bu depo ve iş günlüğü herkese açık: el, kazanan/kaybeden sayısı ya da kişi adı günlüğe ASLA yazdırılmaz.
Gizli depo (veri/tkm): ayar.json (turlar + kaynaklar), kilit.json, tur-NN.json (donmuş sayım), oylar.csv (adlı ham oylar).
Kullanım: python arac/tkm_tur.py [--cikti KLASOR]   (--cikti: deneme, her şey o klasöre yazılır)"""
import csv, datetime, hashlib, json, os, re, sys, urllib.error, urllib.parse, urllib.request
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import guncelle as G  # noqa: E402
import kota as K  # noqa: E402
import yanit as Y  # noqa: E402
from tkm_evet import graph  # noqa: E402
from veri import V  # noqa: E402  gizli depo

D = V / 'tkm'
SITE = Path(__file__).resolve().parent.parent / 'tkm'
ALAN = ['platform', 'kisi_ozet', 'ad', 'il', 'el', 'zaman', 'video', 'tur']
HS = ['tas', 'kagit', 'makas']
EL = [('tas', r'tas+|✊|👊|🪨'), ('kagit', r'kag+[iı]?t+|kagi|✋|🖐|📄'), ('makas', r'makas+|makkas|✌|✂')]
AY = ['Ocak', 'Şubat', 'Mart', 'Nisan', 'Mayıs', 'Haziran', 'Temmuz', 'Ağustos', 'Eylül', 'Ekim', 'Kasım', 'Aralık']
PLAKA = {il: str(i + 1) for i, il in enumerate(G.ILLER)}


def ayikla(metin):
    """(il, el) ya da None. Tek el ve tek il yazılmış olmalı."""
    k = G.kat(metin or '')
    eller = [e for e, r in EL if any(re.search(p if not p[0].isalpha() else r'(?<![a-z])' + p + r'(?![a-z])', k if p[0].isalpha() else metin or '')
                                     for p in r.split('|'))]
    if len(eller) != 1:
        return None
    temiz = re.sub(r'(?<![a-z])(tas+|kag+i?t+|kagi|makas+|makkas|eve+t+)(?![a-z])', ' ', k)
    iller, _ = G.iller_bul_esnek(temiz)
    return (iller[0], eller[0]) if len(iller) == 1 else None


def tsi(z):
    z = re.sub(r'\+0000$', '+00:00', z.replace('Z', '+00:00'))
    return datetime.datetime.fromisoformat(z).astimezone(G.TZ).isoformat(timespec='seconds')


def oz(p, kim):
    return hashlib.sha256(f'{p}:{kim}'.encode()).hexdigest()[:16]


# ---------------- okuma ----------------
_TOK = None


def yt(yol, **p):
    global _TOK
    if os.environ.get('YT_API_KEY'):
        K.ekle(1)
        url = f'https://www.googleapis.com/youtube/v3/{yol}?' + urllib.parse.urlencode(dict(p, key=os.environ['YT_API_KEY']))
        return json.loads(urllib.request.urlopen(url, timeout=30).read())
    _TOK = _TOK or Y.token()
    if not _TOK:
        raise RuntimeError('YouTube kimliği yok')
    return Y.yt(_TOK, yol, **p)


def sayfala(yol, **p):
    tok = None
    while True:
        r = yt(yol, **p, **({'pageToken': tok} if tok else {}))
        yield from r.get('items', [])
        tok = r.get('nextPageToken')
        if not tok:
            return


def baslik_tkm(s):
    return 'tas kagit makas' in re.sub(r'[^a-z]+', ' ', G.kat(s or ''))


def yt_oku(kaynak):
    vids = list(kaynak['youtube'])
    # sonuç videoları da oy toplar: başlığında Taş-Kağıt-Makas geçen herkese açık videolar (API anahtarı yalnız herkese açıkları verir)
    son = yt('playlistItems', part='contentDetails,snippet', playlistId='UU' + G.KANAL[2:], maxResults=50).get('items', [])
    vids += [v['contentDetails']['videoId'] for v in son if baslik_tkm(v['snippet']['title']) and v['contentDetails']['videoId'] not in vids]
    for v in vids:
        try:
            dizi = list(sayfala('commentThreads', part='snippet,replies', videoId=v, maxResults=100, textFormat='plainText'))
        except urllib.error.HTTPError as e:
            if e.code in (403, 404) and v not in kaynak['youtube']:
                continue   # yorumu kapalı ya da henüz yayında olmayan video
            raise
        for th in dizi:
            cs = [th['snippet']['topLevelComment']]
            ic = (th.get('replies') or {}).get('comments', [])
            n = th['snippet'].get('totalReplyCount', 0)
            if n:
                cs += ic if len(ic) >= n else list(sayfala('comments', part='snippet', parentId=th['id'], maxResults=100, textFormat='plainText'))
            for c in cs:
                s = c['snippet']
                kim = (s.get('authorChannelId') or {}).get('value') or s.get('authorDisplayName')
                if kim and kim != G.KANAL:
                    yield 'youtube', v, kim, s.get('authorDisplayName') or '', s.get('textDisplay') or '', s['publishedAt']


def ig_sayfa(tok, yol, **p):
    son = None
    while True:
        r = graph(tok, yol, **p, **({'after': son} if son else {}))
        yield from r.get('data', [])
        son = ((r.get('paging') or {}).get('cursors') or {}).get('after')
        if not son or not (r.get('paging') or {}).get('next'):
            return


def ig_oku(kaynak):
    tok, igid = os.environ.get('IG_TOKEN'), os.environ.get('IG_ID')
    if not tok or not igid:
        raise RuntimeError('Instagram kimliği yok')
    kendi = (graph(tok, igid, fields='username').get('username') or '').lower()
    if not kendi.startswith('illeryarisiyor'):
        raise RuntimeError('yanlış Instagram hesabı')
    bas = tuple(G.kat(b) for b in kaynak['instagram_baslik'])
    for m in graph(tok, f'{igid}/media', fields='id,caption', limit=50).get('data', []):
        ilk = (m.get('caption') or '').split('\n')[0]
        if not (G.kat(ilk).startswith(bas) or baslik_tkm(ilk)):
            continue
        for c in ig_sayfa(tok, f"{m['id']}/comments", fields='id,text,username,timestamp,replies{id,text,username,timestamp}', limit=100):
            for y in [c] + (c.get('replies') or {}).get('data', []):
                ad = y.get('username') or ''
                if ad.lower() != kendi:
                    yield 'instagram', m['id'], ad or y['id'], ad, y.get('text') or '', y['timestamp']


# ---------------- turlar ----------------
def turlar(ayar, simdi):
    """Başlamış turlar. ayar.json'da yazmayan turlar takvim günüdür (00:00-24:00 TSİ), sonucu ertesi gün 08:00."""
    out = [dict(t) for t in ayar['turlar']]
    while out[-1]['bit'] <= simdi:
        b = datetime.datetime.fromisoformat(out[-1]['bit'])
        s = b + datetime.timedelta(days=1)
        out.append({'tur': out[-1]['tur'] + 1, 'bas': out[-1]['bit'], 'bit': s.isoformat(timespec='seconds'),
                    'acilis': f'{s.day} {AY[s.month - 1]} 08:00', 'video': None})
    return [t for t in out if not t['bas'] or t['bas'] <= simdi]


def say(oylar):
    """il -> (sayım, el): en çok yazılan; eşitlikte önce yazılan."""
    gr = defaultdict(list)
    for o in sorted(oylar, key=lambda o: o['zaman']):
        gr[o['il']].append(o['el'])
    out = {}
    for il, L in gr.items():
        c = Counter(L); mx = max(c.values())
        out[il] = (dict(c), next(x for x in L if c[x] == mx))
    return out


def tekille(oylar):
    """Bir turun oyları: kişi başına ilk oy. Kişi = platform + hesap."""
    out, gorulen = [], set()
    for o in sorted(oylar, key=lambda o: o['zaman']):
        kim = (o['platform'], o['kisi_ozet'])
        if kim not in gorulen:
            gorulen.add(kim); out.append(o)
    return out


def oembed_acik(vid):
    """Kota harcamayan ikinci kontrol: 200 = herkese açık. 401/403/404 ve her tür hata = açık değil."""
    u = 'https://www.youtube.com/oembed?' + urllib.parse.urlencode({'url': f'https://www.youtube.com/watch?v={vid}', 'format': 'json'})
    try:
        with urllib.request.urlopen(u, timeout=20) as r:
            return r.status == 200
    except Exception:
        return False


def acik_mi(vid):
    """Video herkese açık mı? (planlı/özel video API anahtarıyla hiç dönmez)
    videos.list hata verirse (kota, 403, ağ) oEmbed'e bakılır; ikisi de 'açık' demezse el AÇILMAZ."""
    if not vid:
        return False
    try:
        v = yt('videos', part='status', id=vid).get('items', [])
        return bool(v) and v[0]['status'].get('privacyStatus') == 'public'
    except Exception as e:
        print('tkm tur: video durumu API ile okunamadı, oEmbed deneniyor:', type(e).__name__)
        return oembed_acik(vid)


def csv_oku():
    f = D / 'oylar.csv'
    if not f.exists():
        return []
    with open(f, encoding='utf-8', newline='') as h:
        return [dict(r, tur=int(r['tur'])) for r in csv.DictReader(h)]


def calis(cikti=None):
    simdi = datetime.datetime.now(G.TZ).isoformat(timespec='seconds')
    ayar = json.loads((D / 'ayar.json').read_text(encoding='utf-8'))
    T = turlar(ayar, simdi)
    ham, bozuk = [], set()
    for p, oku in (('youtube', yt_oku), ('instagram', ig_oku)):
        try:
            L = list(oku(ayar['kaynak']))
            ham += L
            print(f'tkm tur: {p} {len(L)} yorum')
        except Exception as e:   # o platformun önceki kaydı korunur; hata metni adres/anahtar içerebilir, yazdırılmaz
            bozuk.add(p); print(f'tkm tur: {p} okunamadı: {type(e).__name__} {getattr(e, "code", "")}')
    eski = csv_oku()
    yeni = []
    for p, v, kim, ad, metin, z in sorted(ham, key=lambda x: tsi(x[5])):
        a = ayikla(metin)
        if not a:
            continue
        z, kisi = tsi(z), oz(p, kim)
        tur = next((t['tur'] for t in T if (not t['bas'] or t['bas'] < z) and z <= t['bit']), None)
        if tur is None:
            continue
        yeni.append({'platform': p, 'kisi_ozet': kisi, 'ad': ad.strip().lstrip('@'), 'il': a[0], 'el': a[1], 'zaman': z, 'video': v, 'tur': tur})
    kilit = json.loads((D / 'kilit.json').read_text(encoding='utf-8'))
    gizli = G.gizli()
    oylar, cikan, donan = [], [], {}
    for t in T:
        n = t['tur']; f = D / f'tur-{n:02d}.json'
        don = json.loads(f.read_text(encoding='utf-8'))['iller'] if f.exists() else None
        bu = [o for o in eski if o['tur'] == n]
        if not (don and bu):   # donmuş ve kaydedilmiş tur yeniden hesaplanmaz
            bu = [o for o in yeni if o['tur'] == n] + [o for o in bu if o['platform'] in bozuk]
        n0 = len(bu); bu = tekille(bu)
        if n0 > len(bu):
            print(f'tkm tur {n}: {n0 - len(bu)} yinelenen oy sayılmadı')
        s = say(bu)
        if don:
            esit = {il: (x['sayim'], x['el']) for il, x in don.items()}
            if s != esit:
                print(f'tkm tur {n}: donmuş sayımdan farklı | il {len(s)}/{len(esit)}, oy {len(bu)}/{sum(sum(c.values()) for c, _ in esit.values())},'
                      f' farklı il {sum(s.get(il) != esit.get(il) for il in set(s) | set(esit))} -> donmuş sayım kullanıldı')
            else:
                print(f'tkm tur {n}: donmuş sayımla birebir')
            s = esit
        elif t['bit'] <= simdi and not bozuk:
            donan[f.name] = {'tur': n, 'alindi': simdi, 'iller': {il: {'plaka': int(PLAKA[il]), 'el': e, 'sayim': c} for il, (c, e) in s.items()}}
        bu.sort(key=lambda o: o['zaman'])
        oylar += bu
        iller = {}
        for il, (c, e) in sorted(s.items(), key=lambda x: int(PLAKA[x[0]])):
            k = {}
            for h in HS:
                ads = [{'youtube': 'yt', 'instagram': 'ig'}[o['platform']] + ':@' + o['ad'] for o in bu if o['il'] == il and o['el'] == h and o['ad'] and G.ozet(o['ad']) not in gizli]
                if ads[:c.get(h, 0)]:
                    k[h] = ads[:c.get(h, 0)]
            iller[PLAKA[il]] = {'c': {h: c.get(h, 0) for h in HS}, 'e': e, 'k': k}
        el = (kilit.get(str(n)) or {}).get('hamiyet')
        if el not in HS:
            print(f'tkm tur {n}: UYARI, Hamiyet kilidi yok')
        acik = t['bit'] <= simdi and el in HS and acik_mi(t.get('video'))
        if acik:
            nt = f"Kesin sonuç · Hamiyet {t['acilis']} videosunda açtı"
        elif t['bit'] <= simdi:
            nt = f"Oylar sayıldı · sonuç {t['acilis']} videosunda"
        else:
            g = datetime.datetime.fromisoformat(t['bit']) - datetime.timedelta(seconds=1)
            nt = f"{g.day} {AY[g.month - 1][:3]} 24:00'a kadar oy açık · eller her saat güncellenir"
        cikan.append({'tur': n, 'baslik': f'{n}. TUR', 'not': nt, 'acilis': t['acilis'], **({'hamiyet': el} if acik else {}), 'iller': iller})
        print(f"tkm tur {n}: {len(iller)} il, {sum(sum(x['c'].values()) for x in iller.values())} oy, "
              f"{sum(len(a) for x in iller.values() for a in x['k'].values())} ad, {'acik' if acik else 'kapali'}")
    ozel = Path(cikti) if cikti else D
    acikd = Path(cikti) if cikti else SITE
    with open(ozel / 'oylar.csv', 'w', encoding='utf-8', newline='') as h:
        w = csv.DictWriter(h, fieldnames=ALAN); w.writeheader(); w.writerows(oylar)
    for ad, x in donan.items():
        (ozel / ad).write_text(json.dumps(x, ensure_ascii=False, indent=1), encoding='utf-8')
    (acikd / 'turlar.json').write_text(json.dumps({'guncelleme': simdi, 'turlar': cikan}, ensure_ascii=False, indent=1), encoding='utf-8')


if __name__ == '__main__':
    a = sys.argv[1:]
    calis(a[1] if a[:1] == ['--cikti'] else None)
    if not a:
        K.yaz()
