"""TAŞ-KAĞIT-MAKAS turları (cihan 21 Ara: "canlı haritada yeni sonuca göre şekillensin", "kimler o oyu vermiş gösterelim").
Saatlik "Harita guncelle" işinde çalışır (guncelle.yml).

  - "Ankara Makas" gibi yorumları okur (YouTube + Instagram), zamanına göre turlara dağıtır, tkm/turlar.json'u yazar (tkm.html okur).
  - Oy: kişi başına TURDA 1 (cihan 22 Ara: "her kişi için oy 1 kez, birden fazla yazsa da 1 kez sayılır"); ilk geçerli yorum sayılır.
    Farklı platform farklı kişi demektir (cihan 22 Ara): YouTube ve Instagram ayrı sayılır. İlin eli en çok yazılan el; eşitlikte önce yazılan.
  - Ayrı yorumlar birleşir (cihan 22 Ara: "ankara yazıyor, sonra bir tane daha mesaj oluşturup makas yapıyor, onları birleştir"):
    aynı platform + kişi + turda yalnız il yazan yorum ile yalnız el yazan yorum tek oydur (sıra fark etmez), saati sonraki yorumunkidir.
    Birden çok FARKLI il yazıp hangisi olduğu belli olmayan birleştirilmez. BIRLESIK_ILK'ten önceki turlara uygulanmaz.
  - Turda hiç il yazmayıp yalnız el yazanın ili haritadaki ilk kaydından alınır (cihan 28 Ara; KAYITLI_ILK'ten itibaren). Kaydı yoksa oy sayılmaz.
  - Tur kapanıp okuma tamamlanınca sayım dondurulur (gizli depo: tkm/tur-NN.json); sonradan silinen/yazılan yorum sonucu değiştirmez.
  - Hamiyet'in eli gizli depodaki tkm/kilit.json'dadır; YALNIZ o turun videosu herkese açık olunca turlar.json'a girer.
    Bu depo ve iş günlüğü herkese açık: el, kazanan/kaybeden sayısı ya da kişi adı günlüğe ASLA yazdırılmaz.
Gizli depo (veri/tkm): ayar.json (turlar + kaynaklar), kilit.json, tur-NN.json (donmuş sayım), oylar.csv (adlı ham oylar).
Kullanım: python arac/tkm_tur.py [--cikti KLASOR]   (--cikti: deneme, her şey o klasöre yazılır)"""
import csv, datetime, hashlib, json, os, re, sys, unicodedata, urllib.error, urllib.parse, urllib.request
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
ALAN = ['platform', 'kisi_ozet', 'ad', 'il', 'el', 'zaman', 'video', 'tur', 'birlesik']   # birlesik=1: il ve el ayrı yorumlardan; değilse boş
KAYITLI_ILK = 8   # bu turdan itibaren yalnız el yazanın ili kayıtlarımızdan alınır (cihan 28 Ara: "eğer bizde ili daha önce kayıtlıysa kendisi yazmadıysa bile biz onu kullanalım")
BIRLESIK_ILK = 2   # 1. tur birleştirme kuralından önce açıklandı
HS = ['tas', 'kagit', 'makas']
EL = [('tas', r'tas+|✊|👊|🪨'), ('kagit', r'kag+[iı]?t+|kagi|✋|🖐|📄'), ('makas', r'makas+|makkas|✌|✂')]
AY = ['Ocak', 'Şubat', 'Mart', 'Nisan', 'Mayıs', 'Haziran', 'Temmuz', 'Ağustos', 'Eylül', 'Ekim', 'Kasım', 'Aralık']
PLAKA = {il: str(i + 1) for i, il in enumerate(G.ILLER)}


ETIKET_RE = re.compile(r'^[\s\u200b-\u200f\u2060\ufeff]*@[iıİI]llerYar[iıİI]s[iıİI]yor(?:\.ai)?([^\W\d_]+)(?!\w)', re.I)


def bitisik_il(metin):
    """Kanal etiketine boşluksuz yazılan il: '@illeryarisiyorTekirdağ kağıt' -> ['Tekirdağ'] (cihan 26 Ara: başka kelimenin içi il sanılmasın).
    Yalnız etikete yapışık ilk kelime, o da tam olarak il adıysa; ek ('Vanda'), yazım tahmini ve başka @adlar sayılmaz."""
    m = ETIKET_RE.match(metin or '')
    il = G.ADLAR.get(G.tekle(G.kat(m[1]))) if m else None
    return [il] if il else []


IL_EL_RE = re.compile(r'(?<![a-z0-9@._])([a-z]+?)(tas+|kag+i?t+|makas+)(?![a-z0-9@._])')


def ayir(metin):
    """Karşılaştırma metni: emoji ve simge boşluk olur ('Eskişehir🎉taş'), tam il adının sonuna yapışık el ayrılır ('Elazığtaş') (cihan 28 Ara).
    Elden önceki parçanın tamamı il adı değilse dokunulmaz: başka kelimenin içi il sayılmaz."""
    m = ''.join(' ' if ord(c) > 127 and unicodedata.category(c)[0] == 'S' else c for c in unicodedata.normalize('NFKC', metin or ''))
    return IL_EL_RE.sub(lambda x: f'{x[1]} {x[2]}' if G.tekle(x[1]) in G.ADLAR else x[0], G.kat(m))


def coz(metin):
    """(iller, eller): yorumda geçen il ve el listeleri."""
    k = ayir(metin)
    eller = [e for e, r in EL if any(re.search(p if not p[0].isalpha() else r'(?<![a-z])' + p + r'(?![a-z])', k if p[0].isalpha() else metin or '')
                                     for p in r.split('|'))]
    temiz = re.sub(r'(?<![a-z])(tas+|kag+i?t+|kagi|makas+|makkas|eve+t+)(?![a-z])', ' ', k)
    return G.iller_bul_esnek(temiz)[0] or bitisik_il(metin), eller


def kayitli_iller():
    """{(platform, ad özeti): il}: haritadaki kayıtlarda kişinin ilk yazdığı il. Haritaya oy eklemez."""
    ilk = {}
    for f in ('pc.csv', 'yt-api.csv', 'ig-api.csv'):
        for o in G.oku(G.O / f):
            k, il = (o['platform'].strip().lower(), o['kisi'].strip()), o['il'].strip()
            if il in G.ILLER and k[1] and (k not in ilk or o['zaman'] < ilk[k][0]):
                ilk[k] = (o['zaman'], il)
    return {k: il for k, (_, il) in ilk.items()}


def kayitli_ekle(yorumlar, oylar, kayitli):
    """Turda il yazmamış, yalnız el yazmış ve oyu olmayan kişi: ilk eli, kayıtlı iliyle oydur. Turda sonradan il yazarsa bu oy hiç oluşmaz, yazdığı il geçerlidir."""
    kim = lambda o: (o['tur'], o['platform'], o['kisi_ozet'])
    var, ilk = {kim(o) for o in oylar} | {kim(y) for y in yorumlar if y['iller']}, {}
    for y in yorumlar:
        if y['tur'] >= KAYITLI_ILK and len(y['eller']) == 1 and kim(y) not in var:
            ilk.setdefault(kim(y), y)
    ek = [dict({a: y[a] for a in ('platform', 'kisi_ozet', 'ad', 'zaman', 'video', 'tur')}, il=il, el=y['eller'][0], birlesik='')
          for y in ilk.values() if y['ad'] and (il := kayitli.get((y['platform'], G.ozet(y['ad']))))]
    return sorted(oylar + ek, key=lambda o: o['zaman'])


def oylari_cikar(yorumlar):
    """Zaman sıralı yorumlardan ('iller' ve 'eller' alanlı sözlükler) oylar ve birleştirilemeyen belirsiz (tur, platform, kişi) kümesi.
    Tek yorumda il + el = oy. Yalnız il ve yalnız el yazan yorumlar, kişinin o turda henüz oyu yoksa birleşir."""
    oylar, bekleyen = [], {}
    for y in yorumlar:
        iller, eller = y['iller'], y['eller']
        o = {a: y[a] for a in ('platform', 'kisi_ozet', 'ad', 'zaman', 'video', 'tur')}
        b = bekleyen.setdefault((y['tur'], y['platform'], y['kisi_ozet']), {'iller': [], 'el': None, 'oy': False})
        if len(iller) == 1 and len(eller) == 1:
            oylar.append(dict(o, il=iller[0], el=eller[0], birlesik='')); b['oy'] = True
            continue
        if b['oy'] or y['tur'] < BIRLESIK_ILK:
            continue
        if len(iller) == 1 and not eller:
            if iller[0] not in b['iller']:
                b['iller'].append(iller[0])
        elif len(eller) == 1 and not iller:
            b['el'] = b['el'] or eller[0]   # birden çok el yazdıysa ilki (ilk yazılan sayılır)
        else:
            continue
        if b['el'] and len(b['iller']) == 1:
            oylar.append(dict(o, il=b['iller'][0], el=b['el'], birlesik='1')); b['oy'] = True
    return oylar, {kim for kim, b in bekleyen.items() if not b['oy'] and b['el'] and len(b['iller']) > 1}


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
    """Başlık/açıklama Taş-Kağıt-Makas'tan mı? 'Taş-Kağıt-Makas', 'taş kağıt makas', '#taşkağıtmakas' ve 'TKM' hepsi olur."""
    k = G.kat(s or '')
    return 'taskagitmakas' in re.sub(r'[^a-z]+', '', k) or bool(re.search(r'(?<![a-z])tkm(?![a-z])', k))


def yorum_yok(e):
    """403/404: yorumu kapalı ya da henüz yayında olmayan video. Kota dolması da 403'tür ama okuma hatasıdır, atlanmaz."""
    if e.code == 404:
        return True
    try:
        neden = json.loads(e.read())['error']['errors'][0]['reason']
    except Exception:
        return False
    return e.code == 403 and neden in ('commentsDisabled', 'forbidden')


def yt_oku(kaynak, sonuc=()):
    vids = list(dict.fromkeys([*kaynak['youtube'], *(v for v in sonuc if v)]))
    # sonuç videoları da oy toplar: başlığında Taş-Kağıt-Makas geçen herkese açık videolar (API anahtarı yalnız herkese açıkları verir)
    son = yt('playlistItems', part='contentDetails,snippet', playlistId='UU' + G.KANAL[2:], maxResults=50).get('items', [])
    vids += [v['contentDetails']['videoId'] for v in son if baslik_tkm(v['snippet']['title']) and v['contentDetails']['videoId'] not in vids]
    for v in vids:
        try:
            dizi = list(sayfala('commentThreads', part='snippet,replies', videoId=v, maxResults=100, textFormat='plainText'))
        except urllib.error.HTTPError as e:
            if v not in kaynak['youtube'] and yorum_yok(e):
                continue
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


def ig_oku(kaynak, sonuc=()):
    tok, igid = os.environ.get('IG_TOKEN'), os.environ.get('IG_ID')
    if not tok or not igid:
        raise RuntimeError('Instagram kimliği yok')
    kendi = (graph(tok, igid, fields='username').get('username') or '').lower()
    if not kendi.startswith('illeryarisiyor'):
        raise RuntimeError('yanlış Instagram hesabı')
    bas = tuple(G.kat(b) for b in kaynak['instagram_baslik'])
    for m in graph(tok, f'{igid}/media', fields='id,caption', limit=50).get('data', []):
        yazi = m.get('caption') or ''   # tamamı: sonuç Reels'inde ad yalnız etikette (#taşkağıtmakas) geçiyor (22 Ara)
        if not (G.kat(yazi).startswith(bas) or baslik_tkm(yazi)):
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
            L = list(oku(ayar['kaynak'], [t.get('video') for t in ayar['turlar']]))
            ham += L
            print(f'tkm tur: {p} {len(L)} yorum')
        except Exception as e:   # o platformun önceki kaydı korunur; hata metni adres/anahtar içerebilir, yazdırılmaz
            bozuk.add(p); print(f'tkm tur: {p} okunamadı: {type(e).__name__} {getattr(e, "code", "")}')
    eski = csv_oku()
    yorumlar = []
    for p, v, kim, ad, metin, z in sorted(ham, key=lambda x: tsi(x[5])):
        iller, eller = coz(metin)
        if not iller and not eller:
            continue
        z, kisi = tsi(z), oz(p, kim)
        tur = next((t['tur'] for t in T if (not t['bas'] or t['bas'] < z) and z <= t['bit']), None)
        if tur is None:
            continue
        yorumlar.append({'platform': p, 'kisi_ozet': kisi, 'ad': ad.strip().lstrip('@'), 'iller': iller, 'eller': eller, 'zaman': z, 'video': v, 'tur': tur})
    yeni, belirsiz = oylari_cikar(yorumlar)
    yeni = kayitli_ekle(yorumlar, yeni, kayitli_iller())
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
        if n >= BIRLESIK_ILK:
            print(f"tkm tur {n}: {sum(o.get('birlesik') == '1' for o in bu)} birleşik oy, {sum(k[0] == n for k in belirsiz)} belirsiz kişi birleştirilmedi")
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
