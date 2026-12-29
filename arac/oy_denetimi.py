"""ÜRETİM ÖNCESİ OY DENETİMİ (cihan 26 Ara: "bir daha bunun yaşanmaması için video üretilmeden önce kontrol ekleyebilir miyiz").
Sayımdan BAĞIMSIZ ikinci okuma: Instagram'da bir paylaşım 50 yorumu geçince sayım eskileri sessizce atlamıştı.

  python arac/oy_denetimi.py oku [--tamamla] [--gun-sayisi 14]   (kimlik ister; Actions'ta ya da bilgisayarda, sayımdan SONRA)
     Son videoların bütün yorum + yanıtlarını sonuna kadar okur ve veri/denetim/son.json yazar (gizli depo):
       gonderiler : platformun bildirdiği yorum sayısı, okunan, fark, tam (sonuna kadar okundu mu; biri bile değilse kontrol 2 döner), neden
       kayitsiz   : il yazdığı halde harita oylarında OLMAYAN yorumlar      -> --tamamla bunları kayda ekler, haritayı yeniden hesaplar
       ad_degisen : adını değiştirdiği için yeni kişi gibi görünen, oyu zaten sayılmış yorum sayısı (ad_degisen.py)
       oyun       : o oyunun kuralına göre GEÇERLİ ama kaydında olmayan oylar; tkm kişi + tur, efsane yorum, canavar kişi + gün başına
       elle_bak   : oya benzeyen ama oyunun çözemediği yorumlar (denetim sayımla aynı çözücüyü kullandığından bunları kendisi yakalayamaz)
     --gerekirse: yalnız dünün güvenilir okuması yoksa okur (okuma yarım kaldıysa sonraki saatlik turlar böylece kendiliğinden yeniden dener).
       Günde en çok 4 deneme; 11:00'den önce en çok 3 (YouTube kotası 11:00'de yenilenir). Denemeler: veri/denetim/deneme.json
  python arac/oy_denetimi.py kontrol GÜN [--oyun harita|efsane|tkm|canavar]   (kimlik ve internet istemez)
     GÜN'ün videosu üretilmeden önce çalışır. Çıkış 0: tamam. 1: eksik var, ÜRETME. 2: denetim yok/bayat, ÜRETME.
     Çıkış 0 olsa da 'UYARI' satırları videonun onay yazısına eklenir."""
import datetime, json, os, re, subprocess, sys, time, urllib.error
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ad_degisen  # noqa: E402
import guncelle as G  # noqa: E402
import tkm_tur as T  # noqa: E402  yt()/ig_sayfa()/graph(): sayfaları sonuna kadar okur

SON = G.V / 'denetim' / 'son.json'
GUNLUK_DENEME = 4  # --gerekirse: günde en çok bu kadar okuma, biri 11:00 ve sonrasına saklanır
PAY = 2            # platformun sayacı silinen/gizlenen yorumları da sayabiliyor: bu kadar fark uyarı bile olmaz


def tsi(z):
    return T.tsi(z)[:19]


def oyun_adi(yazi, ilk=None):
    if G.efsane11.efsane_mi((ilk if ilk is not None else yazi) or ''):
        return 'efsane'
    if G.ek_oyun.bu_mu(yazi or ''):
        return 'canavar'
    return 'tkm' if T.baslik_tkm(yazi) else 'harita'


def okuyucu():
    """oku(f): f() bir paylaşımı sonuna kadar okur. (yorumlar, okunan, tam, neden) döner; yarıda kalan paylaşım 'tam': False olur, asla sessizce geçilmez.
    Kota/yetki hatasından (403, 429) ya da üst üste 3 okunamayan paylaşımdan sonra kalanlara istek atılmaz, onlar da okunamadı yazılır."""
    d = {'dur': '', 'ust': 0}

    def oku(f):
        ys, say = [], [0]
        if d['dur']:
            return ys, 0, False, d['dur']
        for deneme in (1, 2):
            ys, say = [], [0]
            try:
                f(ys, say); d['ust'] = 0
                return ys, say[0], True, ''
            except Exception as e:                      # adres ve anahtar yazılmaz
                kod = getattr(e, 'code', '')
                if isinstance(e, urllib.error.HTTPError) and not say[0] and T.yorum_yok(e):
                    return ys, 0, True, 'yorumu kapalı ya da kaldırılmış'
                neden = f'{type(e).__name__} {kod}'.strip()
                if kod in (403, 429):
                    d['dur'] = neden
                    break
                if deneme == 1:
                    time.sleep(10)
        d['ust'] += 1
        if d['ust'] >= 3:
            d['dur'] = neden
        return ys, say[0], False, neden
    return oku


def ig_hepsi(tok, yol, **p):
    """T.ig_sayfa gibi; devamı olduğu halde devam işareti gelmezse yarım liste dönmez, hata verir."""
    son = None
    while True:
        r = T.graph(tok, yol, **p, **({'after': son} if son else {}))
        if 'data' not in r:
            raise RuntimeError('yanıtta veri yok')
        yield from r['data']
        s = r.get('paging') or {}
        if not s.get('next'):
            return
        yeni = (s.get('cursors') or {}).get('after')
        if not yeni or yeni == son:
            raise RuntimeError('devam sayfası alınamadı')
        son = yeni


def yt_gonderiler(gunler):
    """(gönderi, yorumlar) üretir; yalnız herkese açık videolar."""
    sinir = (datetime.datetime.now(G.TZ) - datetime.timedelta(days=gunler)).isoformat()
    vids = {}
    for v in T.sayfala('playlistItems', part='contentDetails,snippet', playlistId='UU' + G.KANAL[2:], maxResults=50):
        t = v['contentDetails'].get('videoPublishedAt')
        if t:
            vids[v['contentDetails']['videoId']] = (v['snippet'].get('title') or '', tsi(t))
    ids, oku = [i for i, (_, t) in vids.items() if t >= sinir], okuyucu()
    for i in range(0, len(ids), 50):
        for x in T.yt('videos', part='statistics', id=','.join(ids[i:i + 50])).get('items', []):
            n = x['statistics'].get('commentCount')
            if n is None:      # yorumu kapalı
                continue
            g = {'p': 'youtube', 'id': x['id'], 'baslik': vids[x['id']][0], 'bildirilen': int(n)}

            def bir(ys, say, vid=x['id']):
                for th in T.sayfala('commentThreads', part='snippet,replies', videoId=vid, maxResults=100, textFormat='plainText'):
                    cs, ic, k = [th['snippet']['topLevelComment']], (th.get('replies') or {}).get('comments', []), th['snippet'].get('totalReplyCount', 0)
                    if k:
                        cs += ic if len(ic) >= k else list(T.sayfala('comments', part='snippet', parentId=th['id'], maxResults=100, textFormat='plainText'))
                    say[0] += len(cs)
                    for c in cs:
                        s = c['snippet']; ad = (s.get('authorDisplayName') or '').strip()
                        if ad and (s.get('authorChannelId') or {}).get('value') != G.KANAL:
                            ys.append((ad, s.get('textOriginal') or s.get('textDisplay') or '', tsi(s['publishedAt']), c['id']))
            ys, okunan, tam, neden = oku(bir) if int(n) else ([], 0, True, '')
            yield dict(g, okunan=okunan, tam=tam, neden=neden, oyun=oyun_adi(g['baslik'])), ys


def ig_gonderiler(gunler):
    tok, igid = os.environ.get('IG_TOKEN'), os.environ.get('IG_ID')
    if not tok or not igid:
        raise RuntimeError('Instagram kimliği yok')
    kendi = (T.graph(tok, igid, fields='username').get('username') or '').lower()
    if not kendi.startswith('illeryarisiyor'):
        raise RuntimeError('yanlış Instagram hesabı')
    sinir = (datetime.datetime.now(G.TZ) - datetime.timedelta(days=gunler)).isoformat()
    oku = okuyucu()
    for m in ig_hepsi(tok, f'{igid}/media', fields='id,caption,timestamp,permalink,comments_count', limit=50):
        if tsi(m['timestamp']) < sinir:
            return             # yeniden eskiye sıralı
        yazi = m.get('caption') or ''
        # yanıtlar yorumla birlikte gelir (yorum başına ayrı istek 800'ü geçiyordu); yalnız devamı varsa ayrıca okunur
        def bir(ys, say, mid=m['id']):
            for c in ig_hepsi(tok, f'{mid}/comments', fields='id,text,username,timestamp,replies.limit(50){id,text,username,timestamp}', limit=50):
                r = c.get('replies') or {}; alt = r.get('data') or []
                if (r.get('paging') or {}).get('next'):
                    alt = list(ig_hepsi(tok, f"{c['id']}/replies", fields='id,text,username,timestamp', limit=50))
                for y in [c] + alt:
                    say[0] += 1; ad = (y.get('username') or '').strip()
                    if ad and ad.lower() != kendi:
                        ys.append((ad, y.get('text') or '', tsi(y['timestamp']), 'ig' + y['id']))
        ys, okunan, tam, neden = oku(bir)
        yield {'p': 'instagram', 'id': m['id'], 'link': m.get('permalink'), 'baslik': yazi.split('\n')[0][:90], 'bildirilen': m.get('comments_count') or 0,
               'okunan': okunan, 'tam': tam, 'neden': neden, 'oyun': oyun_adi(yazi, yazi.split('\n')[0])}, ys


def kucuk(s):
    return (s or '').strip().lstrip('@').lower()


def kayitlar():
    """(harita kayıtları, oyun -> tekil oy birimleri). Birim: tkm (platform, ad, tur), efsane (yorum kimliği,), canavar (platform, ad, gün)."""
    harita = [r for f in ('pc.csv', 'yt-api.csv', 'ig-api.csv', 'fb-api.csv') for r in G.oku(G.O / f)]
    tkm, dev = G.oku(G.V / 'tkm' / 'oylar.csv'), G.oku(G.V / 'dev' / 'oylar.csv')
    birim = {'tkm': [((r['platform'], kucuk(r['ad']), int(r['tur'])), r['zaman'][:19]) for r in tkm],
             'canavar': [((r['platform'], kucuk(r['ad']), r['gun']), r['zaman'][:19]) for r in dev],
             'efsane': [((r['cid'],), r['zaman'][:19]) for r in G.efsane11.oku()]}
    return harita, birim


# geniş tarama: coz()'un tanımadığı bozuk el yazımları da elle bakılsın
EL_GENIS = re.compile(r'(?<![a-z])(?:tas|kag|mak)|[✊👊🤛🤜🪨🗿✋🖐🤚📄📃🧻✌✂]')


def tkm_bak(ys):
    """(oylar, elle bakılacaklar). Turlar ve birleştirme oyunun kendi kodundan; kişinin yorumları BÜTÜN TKM paylaşımlarından birlikte."""
    ayar = json.loads((G.V / 'tkm' / 'ayar.json').read_text(encoding='utf-8'))
    turlar, L, genis = T.turlar(ayar, datetime.datetime.now(G.TZ).isoformat(timespec='seconds')), [], []
    for y in ys:
        z = y['zaman'] + '+03:00'
        tur = next((t['tur'] for t in turlar if (not t['bas'] or t['bas'] < z) and z <= t['bit']), None)
        if tur is None:
            continue
        y = dict(y, birim=(y['platform'], kucuk(y['ad']), tur)); iller, eller = T.coz(y['yorum'])
        if iller or eller:
            L.append({'platform': y['platform'], 'kisi_ozet': kucuk(y['ad']), 'ad': y['ad'], 'iller': iller, 'eller': eller, 'zaman': y['zaman'], 'video': y['gonderi'], 'tur': tur})
        if EL_GENIS.search(G.tekle(G.kat(y['yorum']))) or EL_GENIS.search(y['yorum']):
            genis.append(y)
    oy = [{'birim': (o['platform'], o['kisi_ozet'], o['tur']), 'platform': o['platform'], 'ad': o['ad'], 'zaman': o['zaman'], 'gonderi': o['video'],
           'yorum': f"{o['il']} {o['el']}"} for o in T.kayitli_ekle(L, T.oylari_cikar(L)[0], T.kayitli_iller())]
    return oy, genis


def efsane_bak(ys):
    a, oy, genis = G.efsane11.ayar(), [], []
    for y in ys:
        h = G.efsane11.hafta_bul(a, y['zaman'])
        if not h:
            continue
        y = dict(y, birim=(y['cid'],)); aday = h.get('adaylar', [])
        if G.efsane11.oy_coz(y['yorum'], aday):
            oy.append(y); continue
        k = re.sub(r'[^a-z0-9]+', ' ', G.kat(y['yorum'])).split()
        adlar = {p for x in aday for p in re.sub(r'[^a-z]+', ' ', G.kat(x)).split() if len(p) >= 4}
        if any(w.isdigit() for w in k) or any(len(w) >= 4 and G._mesafe(w, p) <= 1 for w in k for p in adlar):
            genis.append(y)
    return oy, genis


def canavar_bak(ys):
    EK, f = G.ek_oyun.yukle(), G.V / 'dev' / 'ayar.json'
    if not EK or not f.exists():
        return [], []
    bolge = json.loads(f.read_text(encoding='utf-8'))['bolgeler'][-1]
    bas = (bolge.get('bas') or min((y['zaman'] for y in ys), default=''))[:10]
    oy = [dict(y, birim=(y['platform'], kucuk(y['ad']), y['zaman'][:10])) for y in ys
          if y['zaman'][:10] >= bas and (EK.coz(y['yorum'], bolge['id']) or T.Y.temiz_mi(y['yorum']))]
    genis = [{'birim': (r['platform'], kucuk(r['ad']), r['zaman'][:10]), 'platform': r['platform'], 'ad': r['ad'], 'zaman': r['zaman'][:19],
              'gonderi': r['video'], 'yorum': r['yorum']} for r in G.oku(G.V / 'dev' / 'emin-degil.csv')]
    return oy, genis


def tkm_kaynagi():
    """Başlığında oyunun adı geçmeyen TKM paylaşımları da (tkm/ayar.json: kaynaklar ve tur sonuç videoları) sayımdaki gibi tanınsın."""
    f = G.V / 'tkm' / 'ayar.json'
    if not f.exists():
        return lambda g: False
    a = json.loads(f.read_text(encoding='utf-8')); k = a.get('kaynak', {})
    ids = {*k.get('youtube', []), *(t.get('video') for t in a.get('turlar', []))}; bas = tuple(G.kat(b) for b in k.get('instagram_baslik', []))
    return lambda g: g['id'] in ids or (g['p'] == 'instagram' and bool(bas) and G.kat(g['baslik']).startswith(bas))


def oyun_karsilastir(oyunlar, birim):
    """(kayıtsız geçerli oylar, elle bakılacak yorumlar)."""
    eksik, elle = [], []
    for o, bak in (('tkm', tkm_bak), ('efsane', efsane_bak), ('canavar', canavar_bak)):
        ys = sorted(oyunlar.get(o, []), key=lambda y: y['zaman'])
        gorunen, var = {(y['platform'], kucuk(y['ad'])) for y in ys}, {b for b, _ in birim[o]}
        # ad değiştiren: aynı platform + saniyede kayıtlı ama artık görünmeyen kişi (efsane yorum kimliğiyle bulunur, gerekmez)
        eski = {(b[0], z, b[2]) for b, z in birim[o] if len(b) == 3 and b[:2] not in gorunen}
        oy, genis = bak(ys); kisi_saniye = {}
        for y in ys:
            kisi_saniye.setdefault((y['platform'], kucuk(y['ad'])), set()).add(y['zaman'])
        def kayitli(b):
            return b in var or (len(b) == 3 and any((b[0], z, b[2]) in eski for z in kisi_saniye.get(b[:2], ())))
        gor = set()
        for x in oy:
            if x['birim'] not in gor and not kayitli(x['birim']):
                gor.add(x['birim']); eksik.append(dict(x, oyun=o, yorum=x['yorum'][:200]))
        elle += [dict(x, oyun=o, yorum=x['yorum'][:200]) for x in genis if x['birim'] not in gor and not kayitli(x['birim'])]
    return eksik, elle


KAYITLI_IL = '2026-12-27'      # bu oy gününden itibaren; önceki günlerin sayısı yayınlanmış videolarda


def kayitli_il(ilsiz, yorumlar, harita, bugun):
    """İlini yazmadan yorum yapanın ili daha önceki bir günden kayıtlıysa yorumu o ile oydur (cihan 28 Ara: "hepsi için geçerli").
    Yalnız kapanmış günler: kişi o gün il yazdıysa ek oy doğmaz, bu da ancak gün bitince bilinir. Birden çok ili olanda ilk kayıtlı il."""
    ilk, yazdi = {}, {(r['platform'], r['kisi'], r['zaman'][:10]) for r in yorumlar}
    for r in sorted(harita, key=lambda r: r['zaman']):
        p = r['platform'].strip().lower()
        ilk.setdefault((p, r['kisi']), r); yazdi.add((p, r['kisi'], r['zaman'][:10]))
    out = {}
    for y in sorted(ilsiz, key=lambda y: y['zaman']):
        gun, r = y['zaman'][:10], ilk.get((y['platform'], y['kisi']))
        if r and KAYITLI_IL <= gun < bugun and r['zaman'][:10] < gun and (y['platform'], y['kisi'], gun) not in yazdi:
            out.setdefault((y['platform'], y['kisi'], gun), dict(y, il=r['il'].strip(), kayitli_il=True))
    return list(out.values())


def karsilastir(gonderiler):
    harita, birim = kayitlar()
    var, out, yorumlar, oyunlar, tkm_mi = {G.anahtar(r) for r in harita}, [], [], {}, tkm_kaynagi()
    ilsiz = []
    for g, ys in gonderiler:
        if g['oyun'] == 'harita' and tkm_mi(g):
            g = dict(g, oyun='tkm')
        out.append(dict(g, fark=g['bildirilen'] - g['okunan']))
        for kisi, metin, t, cid in ys:
            if g['oyun'] in birim:
                oyunlar.setdefault(g['oyun'], []).append({'platform': g['p'], 'ad': kisi.lstrip('@'), 'zaman': t, 'cid': cid, 'gonderi': g['id'], 'yorum': metin})
            if g['oyun'] != 'efsane':
                y = {'platform': g['p'], 'kisi': G.ozet(kisi), 'zaman': t, 'ad': kisi.lstrip('@'), 'gonderi': g['id']}
                iller = G.iller_bul_esnek(G.ek_oyun.haritaya(metin) if g['oyun'] == 'canavar' else metin)[0]
                yorumlar += [dict(y, il=il) for il in iller]
                if not iller and not G.reddedilen(metin):   # ilini reddeden yorum kayıtlı ile de yazılmaz (29 Ara)
                    ilsiz.append(y)
    degisen, kayitsiz = ad_degisen.bul(yorumlar, harita, G.anahtar), {}
    for r in sorted(yorumlar, key=lambda r: r['zaman']):
        k = G.anahtar(r)
        if k not in var and k not in degisen:
            kayitsiz.setdefault(k, r)
    for r in kayitli_il(ilsiz, yorumlar, harita, datetime.datetime.now(G.TZ).strftime('%Y-%m-%d')):
        kayitsiz.setdefault(G.anahtar(r), r)
    return out, list(kayitsiz.values()), *oyun_karsilastir(oyunlar, birim), len(degisen)


def tamamla(kayitsiz):
    """Eksik il oylarını sayımın kendi dosyalarına, kendi tarihleriyle ekler; haritayı yeniden hesaplar."""
    for p, f, k in (('youtube', 'yt-api.csv', 'yt'), ('instagram', 'ig-api.csv', 'ig')):
        y = [r for r in kayitsiz if r['platform'] == p]
        if y:
            G.yaz(G.O / f, G.birlestir(G.oku(G.O / f) + y)); G.ad_ekle([{'il': r['il'], 'ad': r['ad'], 'p': k} for r in y])
    subprocess.run([sys.executable, str(Path(__file__).with_name('guncelle.py'))], check=True)


def eksilen(out):
    """Instagram bazen yorumların bir kısmını HATASIZ kesip verir (27 Ara 01:04: 835 yerine 147). Bir önceki okumaya göre belirgin azalan
    paylaşım 'tam' sayılmaz. Silinen birkaç yorum için pay bırakılır; 'en_cok' alanı en iyi okumayı sonraki turlara taşır."""
    try:
        once = {g['id']: max(g['okunan'], g.get('en_cok', 0)) for g in json.loads(SON.read_text(encoding='utf-8'))['gonderiler']}
    except (OSError, ValueError, KeyError):
        once = {}
    for g in out:
        eski = once.get(g['id'], 0)
        if g['tam'] and eski - g['okunan'] > max(5, eski // 20) and g['fark'] > PAY:
            g.update(tam=False, neden=f"yorumlar eksik geldi: önce {eski}, şimdi {g['okunan']}")
        g['en_cok'] = max(eski, g['okunan'])


def oku(gunler, tamam):
    basla = datetime.datetime.now(G.TZ).strftime('%Y-%m-%dT%H:%M:%S')
    hepsi, hata = [], []
    for ad, f in (('youtube', yt_gonderiler), ('instagram', ig_gonderiler)):
        for deneme in (1, 2):
            try:
                L = list(f(gunler))
                if not L:
                    raise RuntimeError('hiç paylaşım gelmedi')
                hepsi += L; break
            except Exception as e:                      # adres ve anahtar yazılmaz
                if deneme == 2:
                    hata.append(f'{ad} okunamadı: {type(e).__name__} {getattr(e, "code", "")}'.strip())
                else:
                    time.sleep(10)
    out, kayitsiz, diger, elle, degisen = karsilastir(hepsi)
    eksilen(out)
    bulunan = len(kayitsiz)
    if tamam:      # yalnız sonuna kadar okunan paylaşımların oyları eklenir; yarım kalanlar sonraki denemede okunur
        saglam = {g['id'] for g in out if g['tam']}
        ekle = [r for r in kayitsiz if r['gonderi'] in saglam]
        if ekle:
            tamamla(ekle); _, kayitsiz, *_ = karsilastir(hepsi)
    SON.parent.mkdir(exist_ok=True)
    SON.write_text(json.dumps({'basla': basla, 'hata': hata, 'gun_sayisi': gunler, 'tamamlanan': bulunan - len(kayitsiz), 'ad_degisen': degisen, 'gonderiler': out,
                               'kayitsiz': kayitsiz, 'oyun': diger, 'elle_bak': elle}, ensure_ascii=False, indent=1), encoding='utf-8')
    fark, yarim = [g for g in out if g['fark'] > PAY], [g for g in out if not g['tam']]
    print(f"oy denetimi: {len(out)} gönderi, {sum(g['okunan'] for g in out)} yorum okundu, {bulunan} eksik oy bulundu, {bulunan - len(kayitsiz)} tamamlandı, {degisen} ad değişikliği, "
          f"{len(fark)} gönderide sayı farkı, {len(yarim)} gönderi yarım okundu, oyunlarda {len(diger)} kayıtsız oy, elle bakılacak {len(elle)} yorum, hata: {hata or 'yok'}")


def guvenilmez(gun):
    """GÜN için güvenilir bir okuma yoksa nedeni, varsa ''."""
    if not SON.exists():
        return 'DENETİM YOK: önce "oy_denetimi.py oku" çalışmalı'
    d = json.loads(SON.read_text(encoding='utf-8'))
    if d['basla'][:10] <= gun:
        return f"DENETİM BAYAT: son okuma {d['basla']}, {gun} kapandıktan sonra olmalı"
    if d['hata']:
        return 'DENETİM EKSİK: ' + '; '.join(d['hata'])
    yarim = [g for g in d['gonderiler'] if g.get('tam') is not True]
    if yarim or not d['gonderiler']:
        return (f"DENETİM GÜVENİLMEZ, OKUMA YARIM: {len(yarim)} paylaşım eksiksiz okunamadı ("
                + ', '.join(f'{p} {n}' for p, n in Counter(g['p'] for g in yarim).items()) + ')')
    return ''


def deneme_hakki(simdi):
    """Bu turda okuma denenebilir mi; denenebilirse hakkı okumadan ÖNCE yazar (yarıda ölen okuma da sayılsın)."""
    p = SON.with_name('deneme.json')
    try:
        d = json.loads(p.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        d = {}
    saatler = d['saatler'] if d.get('gun') == f'{simdi:%Y-%m-%d}' else []
    if len(saatler) >= (GUNLUK_DENEME if simdi.hour >= 11 else GUNLUK_DENEME - 1):
        return False
    p.parent.mkdir(exist_ok=True)
    p.write_text(json.dumps({'gun': f'{simdi:%Y-%m-%d}', 'saatler': saatler + [f'{simdi:%H:%M}']}), encoding='utf-8')
    return True


def gerekli_mi(simdi):
    neden = guvenilmez(f'{simdi - datetime.timedelta(days=1):%Y-%m-%d}')
    if not neden:
        return False
    hak = deneme_hakki(simdi)
    print(('oy denetimi yeniden okunuyor: ' if hak else 'oy denetimi bu turda denenmedi (deneme hakkı doldu ya da 11:00 turuna saklandı): ') + neden)
    return hak


def kontrol(gun, oyun='harita'):
    neden = guvenilmez(gun)
    if neden:
        print(neden); return 2
    d = json.loads(SON.read_text(encoding='utf-8'))
    harita, birim = kayitlar(); harita = {G.anahtar(r) for r in harita}; kod = 0
    eksik = [r for r in d['kayitsiz'] if r['zaman'][:10] <= gun and G.anahtar(r) not in harita]
    if eksik and oyun == 'harita':
        print(f'EKSİK: il yazmış {len(eksik)} kişi oylarda yok:', ', '.join(f"{r['il']} {n}" for r, n in ((dict(il=i), n) for i, n in Counter(r['il'] for r in eksik).items())))
        kod = 1
    for g in d['gonderiler']:
        if g['oyun'] == oyun or oyun == 'harita':
            if g['fark'] > PAY:
                print(f"UYARI: {g['p']} \"{g['baslik'][:50]}\" platform {g['bildirilen']} yorum bildiriyor, {g['okunan']} okunabildi")
    if oyun != 'harita':
        var = {b for b, _ in birim[oyun]}          # denetimden sonra kaydedilmiş olabilir
        L = lambda alan: [r for r in d.get(alan, []) if r['oyun'] == oyun and r['zaman'][:10] == gun and tuple(r['birim']) not in var]
        y, elle = L('oyun'), L('elle_bak')
        if y:
            print(f'EKSİK: {gun} günü {len(y)} geçerli {oyun} oyu kayıtta yok (veri/denetim/son.json, "oyun")'); kod = 1
        if elle:
            print(f'UYARI: {len(elle)} yorum elle bakılmalı (veri/denetim/son.json, "elle_bak")')
    if d['tamamlanan']:
        print(f"BİLGİ: {d['tamamlanan']} eksik oy denetimde bulunup eklendi")
    if not kod:
        print(f'DENETİM TAMAM ({gun}, {oyun}): okuma {d["basla"]}')
    return kod


if __name__ == '__main__':
    a = sys.argv[1:]
    al = lambda k, v: a[a.index(k) + 1] if k in a else v
    if a[:1] == ['oku']:
        if '--gerekirse' not in a or gerekli_mi(datetime.datetime.now(G.TZ)):
            oku(int(al('--gun-sayisi', 14)), '--tamamla' in a)
            G.kota.yaz()
    elif a[:1] == ['kontrol'] and len(a) > 1 and re.fullmatch(r'\d{4}-\d\d-\d\d', a[1]):
        sys.exit(kontrol(a[1], al('--oyun', 'harita')))
    else:
        sys.exit(__doc__)
