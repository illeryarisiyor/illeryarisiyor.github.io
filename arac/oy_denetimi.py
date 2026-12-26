"""ÜRETİM ÖNCESİ OY DENETİMİ (cihan 26 Ara: "bir daha bunun yaşanmaması için video üretilmeden önce kontrol ekleyebilir miyiz").
Sayımdan BAĞIMSIZ ikinci okuma: Instagram'da bir paylaşım 50 yorumu geçince sayım eskileri sessizce atlamıştı.

  python arac/oy_denetimi.py oku [--tamamla] [--gun-sayisi 14]   (kimlik ister; Actions'ta ya da bilgisayarda, sayımdan SONRA)
     Son videoların bütün yorum + yanıtlarını sonuna kadar okur ve veri/denetim/son.json yazar (gizli depo):
       gonderiler : platformun bildirdiği yorum sayısı, okunan, fark
       kayitsiz   : il yazdığı halde harita oylarında OLMAYAN yorumlar      -> --tamamla bunları kayda ekler, haritayı yeniden hesaplar
       ad_degisen : adını değiştirdiği için yeni kişi gibi görünen, oyu zaten sayılmış yorum sayısı (ad_degisen.py)
       oyun       : Efsane 11 / Taş-Kağıt-Makas / canavar videosuna o oyunun kuralına göre GEÇERLİ yazıp kaydında olmayanlar (elle bakılır)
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
PAY = 2            # platformun sayacı silinen/gizlenen yorumları da sayabiliyor: bu kadar fark uyarı bile olmaz


def tsi(z):
    return T.tsi(z)[:19]


def oyun_adi(yazi, ilk=None):
    if G.efsane11.efsane_mi((ilk if ilk is not None else yazi) or ''):
        return 'efsane'
    if G.ek_oyun.bu_mu(yazi or ''):
        return 'canavar'
    return 'tkm' if T.baslik_tkm(yazi) else 'harita'


def yt_gonderiler(gunler):
    """(gönderi, yorumlar) üretir; yalnız herkese açık videolar."""
    sinir = (datetime.datetime.now(G.TZ) - datetime.timedelta(days=gunler)).isoformat()
    vids = {}
    for v in T.sayfala('playlistItems', part='contentDetails,snippet', playlistId='UU' + G.KANAL[2:], maxResults=50):
        t = v['contentDetails'].get('videoPublishedAt')
        if t:
            vids[v['contentDetails']['videoId']] = (v['snippet'].get('title') or '', tsi(t))
    ids = [i for i, (_, t) in vids.items() if t >= sinir]
    for i in range(0, len(ids), 50):
        for x in T.yt('videos', part='statistics', id=','.join(ids[i:i + 50])).get('items', []):
            n = x['statistics'].get('commentCount')
            if n is None:      # yorumu kapalı
                continue
            g = {'p': 'youtube', 'id': x['id'], 'baslik': vids[x['id']][0], 'bildirilen': int(n)}
            ys, okunan = [], 0
            if int(n):
                for th in T.sayfala('commentThreads', part='snippet,replies', videoId=x['id'], maxResults=100, textFormat='plainText'):
                    cs, ic, k = [th['snippet']['topLevelComment']], (th.get('replies') or {}).get('comments', []), th['snippet'].get('totalReplyCount', 0)
                    if k:
                        cs += ic if len(ic) >= k else list(T.sayfala('comments', part='snippet', parentId=th['id'], maxResults=100, textFormat='plainText'))
                    okunan += len(cs)
                    for c in cs:
                        s = c['snippet']; ad = (s.get('authorDisplayName') or '').strip()
                        if ad and (s.get('authorChannelId') or {}).get('value') != G.KANAL:
                            ys.append((ad, s.get('textOriginal') or s.get('textDisplay') or '', tsi(s['publishedAt'])))
            yield dict(g, okunan=okunan, oyun=oyun_adi(g['baslik'])), ys


def ig_gonderiler(gunler):
    tok, igid = os.environ.get('IG_TOKEN'), os.environ.get('IG_ID')
    if not tok or not igid:
        raise RuntimeError('Instagram kimliği yok')
    kendi = (T.graph(tok, igid, fields='username').get('username') or '').lower()
    if not kendi.startswith('illeryarisiyor'):
        raise RuntimeError('yanlış Instagram hesabı')
    sinir = (datetime.datetime.now(G.TZ) - datetime.timedelta(days=gunler)).isoformat()
    for m in T.ig_sayfa(tok, f'{igid}/media', fields='id,caption,timestamp,permalink,comments_count', limit=50):
        if tsi(m['timestamp']) < sinir:
            return             # yeniden eskiye sıralı
        yazi = m.get('caption') or ''; ys, okunan = [], 0
        # yanıtlar yorumla birlikte gelir (yorum başına ayrı istek 800'ü geçiyordu); yalnız devamı varsa ayrıca okunur
        for c in T.ig_sayfa(tok, f"{m['id']}/comments", fields='id,text,username,timestamp,replies.limit(50){id,text,username,timestamp}', limit=50):
            r = c.get('replies') or {}; alt = r.get('data') or []
            if (r.get('paging') or {}).get('next'):
                alt = list(T.ig_sayfa(tok, f"{c['id']}/replies", fields='id,text,username,timestamp', limit=50))
            for y in [c] + alt:
                okunan += 1; ad = (y.get('username') or '').strip()
                if ad and ad.lower() != kendi:
                    ys.append((ad, y.get('text') or '', tsi(y['timestamp'])))
        yield {'p': 'instagram', 'id': m['id'], 'link': m.get('permalink'), 'baslik': yazi.split('\n')[0][:90], 'bildirilen': m.get('comments_count') or 0,
               'okunan': okunan, 'oyun': oyun_adi(yazi, yazi.split('\n')[0])}, ys


def kayitlar():
    harita = [r for f in ('pc.csv', 'yt-api.csv', 'ig-api.csv', 'fb-api.csv') for r in G.oku(G.O / f)]
    ad = lambda s: (s or '').strip().lstrip('@').lower()
    pl = lambda s: {'yt': 'youtube', 'ig': 'instagram'}.get(s, s)
    ham = {'efsane': [(pl(r['p'] or ('ig' if r['cid'].startswith('ig') else 'yt')), r) for r in G.efsane11.oku()],
           'tkm': [(r['platform'], r) for r in G.oku(G.V / 'tkm' / 'oylar.csv')],
           'canavar': [(r['platform'], r) for r in G.oku(G.V / 'dev' / 'oylar.csv')]}
    # kişi ya adıyla ya da (ad değiştirdiyse) yorumunun saniyesiyle bulunur
    oyun = {o: {(p, x) for p, r in L for x in (ad(r['ad']), r['zaman'][:19])} for o, L in ham.items()}
    return harita, oyun, ad


def gecerli(oyun, ys):
    """Bir kişinin o videodaki yorumlarından (metin, zaman) oyunun kendi kuralına göre oy olanlar."""
    ys = sorted(ys, key=lambda y: y[1])
    if oyun == 'efsane':
        a = G.efsane11.ayar()
        return [(m, t) for m, t in ys if (h := G.efsane11.hafta_bul(a, t)) and G.efsane11.oy_coz(m, h.get('adaylar', []))]
    if oyun == 'canavar':
        return [(m, t) for m, t in ys if T.Y.temiz_mi(m)]
    c = [(m, t, *T.coz(m)) for m, t in ys]
    c = [x for x in c if len(x[2]) <= 1 and len(x[3]) <= 1 and (x[2] or x[3])]      # birden çok il ya da el: belirsiz
    if len({x[2][0] for x in c if x[2]}) == 1 and any(x[3] for x in c):
        return [(' + '.join(x[0] for x in c), c[-1][1])]
    return []


def karsilastir(gonderiler):
    harita, oyun, ad = kayitlar()
    var, out, yorumlar, diger = {G.anahtar(r) for r in harita}, [], [], []
    for g, ys in gonderiler:
        out.append(dict(g, fark=g['bildirilen'] - g['okunan']))
        kisiler = {}
        for kisi, metin, t in ys:
            kisiler.setdefault(ad(kisi), (kisi, []))[1].append((metin, t))
            if g['oyun'] != 'efsane':
                for il in G.iller_bul_esnek(G.ek_oyun.haritaya(metin) if g['oyun'] == 'canavar' else metin)[0]:
                    yorumlar.append({'platform': g['p'], 'il': il, 'kisi': G.ozet(kisi), 'zaman': t, 'ad': kisi.lstrip('@'), 'gonderi': g['id']})
        for a, (kisi, y) in kisiler.items() if g['oyun'] in oyun else ():
            kayit = oyun[g['oyun']]
            if (g['p'], a) in kayit or any((g['p'], t) in kayit for _, t in y):
                continue
            diger += [{'oyun': g['oyun'], 'platform': g['p'], 'ad': kisi, 'gonderi': g['id'], 'zaman': t, 'yorum': m[:200]} for m, t in gecerli(g['oyun'], y)]
    degisen, kayitsiz = ad_degisen.bul(yorumlar, harita, G.anahtar), {}
    for r in sorted(yorumlar, key=lambda r: r['zaman']):
        k = G.anahtar(r)
        if k not in var and k not in degisen:
            kayitsiz.setdefault(k, r)
    return out, list(kayitsiz.values()), diger, len(degisen)


def tamamla(kayitsiz):
    """Eksik il oylarını sayımın kendi dosyalarına, kendi tarihleriyle ekler; haritayı yeniden hesaplar."""
    for p, f, k in (('youtube', 'yt-api.csv', 'yt'), ('instagram', 'ig-api.csv', 'ig')):
        y = [r for r in kayitsiz if r['platform'] == p]
        if y:
            G.yaz(G.O / f, G.birlestir(G.oku(G.O / f) + y)); G.ad_ekle([{'il': r['il'], 'ad': r['ad'], 'p': k} for r in y])
    subprocess.run([sys.executable, str(Path(__file__).with_name('guncelle.py'))], check=True)


def oku(gunler, tamam):
    basla = datetime.datetime.now(G.TZ).strftime('%Y-%m-%dT%H:%M:%S')
    hepsi, hata = [], []
    for ad, f in (('youtube', yt_gonderiler), ('instagram', ig_gonderiler)):
        for deneme in (1, 2):
            try:
                hepsi += list(f(gunler)); break
            except Exception as e:                      # adres ve anahtar yazılmaz
                if deneme == 2:
                    hata.append(f'{ad} okunamadı: {type(e).__name__} {getattr(e, "code", "")}'.strip())
                else:
                    time.sleep(10)
    out, kayitsiz, diger, degisen = karsilastir(hepsi)
    bulunan = len(kayitsiz)
    if tamam and kayitsiz:
        tamamla(kayitsiz); _, kayitsiz, *_ = karsilastir(hepsi)
    SON.parent.mkdir(exist_ok=True)
    SON.write_text(json.dumps({'basla': basla, 'hata': hata, 'gun_sayisi': gunler, 'tamamlanan': bulunan - len(kayitsiz), 'ad_degisen': degisen, 'gonderiler': out,
                               'kayitsiz': kayitsiz, 'oyun': diger}, ensure_ascii=False, indent=1), encoding='utf-8')
    fark = [g for g in out if g['fark'] > PAY]
    print(f"oy denetimi: {len(out)} gönderi, {sum(g['okunan'] for g in out)} yorum okundu, {bulunan} eksik oy bulundu, {bulunan - len(kayitsiz)} tamamlandı, {degisen} ad değişikliği, "
          f"{len(fark)} gönderide sayı farkı, hata: {hata or 'yok'}")


def kontrol(gun, oyun='harita'):
    if not SON.exists():
        print('DENETİM YOK: önce "oy_denetimi.py oku" çalışmalı'); return 2
    d = json.loads(SON.read_text(encoding='utf-8'))
    if d['basla'][:10] <= gun:
        print(f"DENETİM BAYAT: son okuma {d['basla']}, {gun} kapandıktan sonra olmalı"); return 2
    if d['hata']:
        print('DENETİM EKSİK:', '; '.join(d['hata'])); return 2
    harita = {G.anahtar(r) for r in kayitlar()[0]}; kod = 0
    eksik = [r for r in d['kayitsiz'] if r['zaman'][:10] <= gun and G.anahtar(r) not in harita]
    if eksik and oyun == 'harita':
        print(f'EKSİK: il yazmış {len(eksik)} kişi oylarda yok:', ', '.join(f"{r['il']} {n}" for r, n in ((dict(il=i), n) for i, n in Counter(r['il'] for r in eksik).items())))
        kod = 1
    for g in d['gonderiler']:
        if g['oyun'] == oyun or oyun == 'harita':
            if g['fark'] > PAY:
                print(f"UYARI: {g['p']} \"{g['baslik'][:50]}\" platform {g['bildirilen']} yorum bildiriyor, {g['okunan']} okunabildi")
    if oyun != 'harita':
        y = [r for r in d['oyun'] if r['oyun'] == oyun and r['zaman'][:10] == gun]
        if y:
            print(f'UYARI: {len({(r['platform'], r['ad']) for r in y})} kişi {gun} günü bu oyuna geçerli oy yazmış ama kaydında yok; yorumlarına bakılmalı (veri/denetim/son.json, "oyun")')
    if d['tamamlanan']:
        print(f"BİLGİ: {d['tamamlanan']} eksik oy denetimde bulunup eklendi")
    if not kod:
        print(f'DENETİM TAMAM ({gun}, {oyun}): okuma {d["basla"]}')
    return kod


if __name__ == '__main__':
    a = sys.argv[1:]
    al = lambda k, v: a[a.index(k) + 1] if k in a else v
    if a[:1] == ['oku']:
        oku(int(al('--gun-sayisi', 14)), '--tamamla' in a)
        G.kota.yaz()
    elif a[:1] == ['kontrol'] and len(a) > 1 and re.fullmatch(r'\d{4}-\d\d-\d\d', a[1]):
        sys.exit(kontrol(a[1], al('--oyun', 'harita')))
    else:
        sys.exit(__doc__)
