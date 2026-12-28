"""SİLİNEN YORUMUN KAYDI BİZDEN DE SİLİNSİN (cihan 27 Ara: "silinen yorum bizden de silinsin").
YouTube geliştirici kuralı III.E.4.d: okunan veri 30 günde bir ya yeniden okunup tazelenir ya silinir.

  python arac/silinen.py oku [--gerekirse]   bütün paylaşımları okur, her kaydın yorumunu arar, veri/izleme/kimlik.json yazar. HİÇBİR KAYIT SİLMEZ.
                                        --gerekirse: 11:00'den sonra günde bir (kota o saatte yenilenir); yarım kalırsa o gün en çok 3 deneme
  python arac/silinen.py rapor          (internetsiz) silinirse ne değişir: kişi, oy, il toplamı, taç. HİÇBİR ŞEY YAZMAZ.
  python arac/silinen.py geri-al        (internetsiz) son 7 günde silinenleri geri koyar
  python arac/silinen.py sil --onay     (internetsiz) silinmesi kesinleşen kayıtlardan kişiyi çıkarır; ardından sayım yeniden çalışmalı
      --saat N       yalnız saat N'den sonra ve günde bir kez
      --kimliksiz    yorumu hiç görülmemiş kayıtlar da (aşağıya bak)      --oyu-da-sil   ildeki isimsiz oy da kalmasın

Okunamayan yorum silinmiş SAYILMAZ. Bir kayıt ancak şöyle düşer:
  kesin      yorumun kimliği biliniyor, videosu yayında, yorum okumada yok, kimliğiyle tek tek sorulunca da yok; bu, EN AZ 2 ayrı günde görülmüş
  kimliksiz  kaydın yorumu ilk okumada da yoktu, hangi videoda olduğu bilinmiyor. Gizlenen videoda da olabilir: ayrı sayılır, ancak --kimliksiz ile düşer
  suresi     yorumu 21 gündür hiç görülmedi (gizlenen video, okunamayan platform): kural gereği kişi bilgisi tutulamaz
Ad değiştiren kişi silinmiş sayılmaz (yorum kimliği, yoksa ad_degisen.py'deki gibi aynı saniye). Kişinin aynı il için sayılan başka yorumu duruyorsa oy kalır.
Beklenenden çok kayıt düşecekse (TAVAN) hiçbir şey silinmez, elle bakılır (TAVANI_ASAN=1 ile geçilir).

Silinen kişinin adı, özeti, yorum kimliği ve saati gider. Oy, il ve gün toplamında rastgele bir işaretle isimsiz kalır (--oyu-da-sil: o da gider).
İş günlüğü herkese açıktır: yalnız sayı yazılır, ad ya da kimlik asla."""
import csv, datetime, json, os, secrets, sys, time, urllib.error
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import guncelle as G  # noqa: E402
import oy_denetimi as D  # noqa: E402

V = G.V
DURUM = V / 'izleme' / 'kimlik.json'
GERI = V / 'izleme' / 'silinen-geri.json'      # silinenlerin aslı: yanlış silme geri alınabilsin diye GERI_GUN gün durur
GERI_GUN = 7
GUN_SART = 2         # yokluk en az bu kadar ayrı günde görülmeli
SURE = 21            # gün; yedek 7 gün durur, 21 + 7 = 28 < 30
TAVAN = (20, .03)    # bir seferde en çok: 20 kayıt ya da kayıtların %3'ü (büyük olanı)
UZUN = {'yt': 'youtube', 'ig': 'instagram', 'fb': 'facebook', 'tt': 'tiktok'}
KISA = {v: k for k, v in UZUN.items()}
HARITA = ('pc.csv', 'yt-api.csv', 'ig-api.csv', 'fb-api.csv')


def tablo(yol):
    """(alanlar, satırlar)"""
    f = V / yol
    if not f.exists():
        return [], []
    with open(f, encoding='utf-8-sig', newline='') as h:
        r = csv.DictReader(h)
        return list(r.fieldnames or []), list(r)


def tablo_yaz(yol, alan, satir):
    g = V / (yol + '.yeni')
    with open(g, 'w', encoding='utf-8', newline='') as h:
        w = csv.DictWriter(h, fieldnames=alan); w.writeheader(); w.writerows(satir)
    os.replace(g, V / yol)


def json_oku(f, yoksa):
    return json.loads(f.read_text(encoding='utf-8')) if f.exists() else yoksa


def isimsiz(k):
    return k.startswith('silindi-')


def kayitlar():
    """anahtar -> {'p', 'kisi', 'zaman', 'cid', 'il': {(il, gün ya da '')}}. Aynı yorumdan çıkan harita/TKM/canavar kayıtları tek anahtardır."""
    out = {}

    def ekle(p, kisi, zaman, cid='', il=None):
        if p not in ('youtube', 'instagram') or isimsiz(kisi) or isimsiz(cid):
            return
        k = cid or f'{p}|{kisi}|{zaman[:19]}'
        r = out.setdefault(k, {'p': p, 'kisi': kisi, 'zaman': zaman[:19], 'cid': cid, 'il': set()})
        if il:
            r['il'].add(il)
    for f in HARITA:
        for r in tablo('oylar/' + f)[1]:
            ekle(r['platform'].strip().lower(), r['kisi'], r['zaman'], il=(r['il'], r['zaman'][:10] if r['zaman'][:10] >= G.GUNLUK_OY else ''))
    for r in tablo('tkm/oylar.csv')[1] + tablo('dev/oylar.csv')[1]:
        ekle(r['platform'], G.ozet(r['ad']) if r['ad'] else 'silindi-', r['zaman'])
    for r in G.efsane11.oku():
        ekle(UZUN.get(G.efsane11._platform(r)), r['kisi'], r['zaman'], r['cid'])
    for k, x in json_oku(V / 'tkm' / 'evet.json', {}).get('kisiler', {}).items():    # 'z' UTC; Instagram'da yorumun değil okumanın saati, aranamaz
        if x['p'] == 'youtube' and ':silindi-' not in k:
            ekle('youtube', 'evet:' + k, D.tsi(x['z'] + 'Z'))
    for r in tablo('yilbasi/adini-goremeyenler.csv')[1]:
        cid = r['yorum_id']
        if cid:
            ekle(r['platform'], G.ozet(r['kisi']), r['yorum_tarihi'], cid if r['platform'] == 'youtube' or cid.startswith('ig') else 'ig' + cid)
    return out


def yorum_var_mi(p, cidler):
    """Kimliğiyle sorar: {cid: True/False/None}. None = öğrenilemedi (silinmiş sayılmaz)."""
    out = dict.fromkeys(cidler)
    if p == 'youtube':
        for i in range(0, len(cidler), 50):
            b = cidler[i:i + 50]
            try:
                r = D.T.yt('comments', part='id', id=','.join(b), maxResults=100)
                if 'items' in r:
                    var = {x['id'] for x in r['items']}; out.update({c: c in var for c in b})
            except Exception as e:
                print('silinen: youtube kimlik sorgusu olmadı:', type(e).__name__, getattr(e, 'code', '')); break
        return out
    ust = 0
    for c in cidler:
        try:
            out[c] = bool(D.T.graph(os.environ.get('IG_TOKEN'), c[2:], fields='id').get('id')) or None; ust = 0
        except urllib.error.HTTPError as e:
            try:
                h = json.loads(e.read())['error']
            except Exception:
                h = {}
            if h.get('code') == 100 and h.get('error_subcode') == 33:      # nesne yok
                out[c] = False; ust = 0
            else:
                ust += 1
        except Exception:
            ust += 1
        if ust == 3:
            break
        time.sleep(.1)
    return out


def esle(kay, gonderiler, durum, bugun, sor=yorum_var_mi):
    """durum'u günceller. gonderiler: [(gönderi, [(ad, metin, zaman, cid)])], okunamayan platform hiç gelmez."""
    canli, kisi_saniye, saniye, kisi_il, video = {}, {}, defaultdict(list), {}, {}
    platform_tam = {p: True for p in {g['p'] for g, _ in gonderiler}}
    for g, ys in gonderiler:
        # 'neden' dolu ama tam: yorumu kapalı/kaldırılmış; orada bir şeyin yokluğu silindiğini göstermez
        saglam = g['tam'] and not g['neden']
        tamam = saglam and g['bildirilen'] - g['okunan'] <= max(D.PAY, g['bildirilen'] // 20)
        video[g['id']] = saglam
        platform_tam[g['p']] &= tamam or g['bildirilen'] == 0
        for ad, metin, t, cid in ys:
            y = (g['p'], G.ozet(ad), t[:19], cid, g['id'])
            canli[cid] = y; kisi_saniye[y[:3]] = y; saniye[g['p'], t[:19]].append(y)
            for il in G.iller_bul_esnek(G.ek_oyun.haritaya(metin) if g['oyun'] == 'canavar' else metin)[0]:
                kisi_il.setdefault((g['p'], y[1], il, t[:10]), y); kisi_il.setdefault((g['p'], y[1], il, ''), y)
    kayitli = {(r['p'], r['kisi'], r['zaman']) for r in kay.values()}
    yok = {}
    for k, r in kay.items():
        if r['p'] not in platform_tam:
            continue
        s = durum.get(k, {})
        y = canli.get(s.get('cid') or r['cid']) or kisi_saniye.get((r['p'], r['kisi'], r['zaman']))
        # ad değiştiren: aynı saniyede, kaydı olmayan bir ad
        y = y or next((x for x in saniye[r['p'], r['zaman']] if x[:3] not in kayitli or r['kisi'].startswith('evet:')), None)
        baska = r['il'] and all((r['p'], r['kisi'], il, gun) in kisi_il for il, gun in r['il'])
        if y:
            durum[k] = {'cid': y[3], 'video': y[4], 'gor': bugun}
        elif baska:      # yorumu yok ama aynı oyu başka yorumu da taşıyor
            durum[k] = dict(s, gor=bugun, yok=[])
        else:
            yok[k] = r
    for p in platform_tam:
        bilinen = {k: durum.get(k, {}).get('cid') or r['cid'] for k, r in yok.items() if r['p'] == p and (durum.get(k, {}).get('cid') or r['cid'])}
        cevap = sor(p, sorted(set(bilinen.values()))) if bilinen else {}
        for k, r in yok.items():
            if r['p'] != p:
                continue
            s = durum.setdefault(k, {'gor': r['zaman'][:10]}); c = bilinen.get(k)
            if c and cevap.get(c):
                s.update(gor=bugun, yok=[])
            elif (cevap.get(c) is False and video.get(s.get('video'), False)) if c and s.get('video') else (platform_tam[p] and (not c or cevap.get(c) is False)):
                s['yok'] = sorted({*s.get('yok', []), bugun})
            # öğrenilemediyse gün sayılmaz; görülmediği süre 'gor'dan işler
    for k in set(durum) - set(kay):
        del durum[k]
    return durum


def sinif(kay, durum, bugun):
    """{'kesin', 'kimliksiz', 'suresi', 'bekleyen', 'belirsiz'} -> anahtar kümesi (yalnız yorumu görülmeyenler)."""
    out = {a: set() for a in ('kesin', 'kimliksiz', 'suresi', 'bekleyen', 'belirsiz')}
    eski = (datetime.date.fromisoformat(bugun) - datetime.timedelta(days=SURE)).isoformat()
    for k, r in kay.items():
        s = durum.get(k)
        if s is None:                                    # hiç aranmadı
            out['suresi' if r['zaman'][:10] < eski else 'belirsiz'].add(k)
        elif s['gor'] < eski:
            out['suresi'].add(k)
        elif len(s.get('yok', [])) >= GUN_SART:
            out['kesin' if s.get('video') or r['cid'] else 'kimliksiz'].add(k)
        elif s.get('yok'):
            out['bekleyen'].add(k)
        elif s['gor'] < bugun and not s.get('cid'):
            out['belirsiz'].add(k)
    return out


def temizle(kay, sil, oyu_da):
    """Bellekte uygular: (dosya -> yeni içerik, sayılar). Hiçbir şey yazmaz."""
    uc = {(kay[k]['p'], kay[k]['kisi'], kay[k]['zaman']) for k in sil}      # harita, TKM, canavar satırları
    durum = json_oku(DURUM, {})
    cid = {kay[k]['cid'] or durum.get(k, {}).get('cid') for k in sil} - {None, ''}
    yaz, say = {}, Counter()
    ad_yok = lambda r: G.ozet(r['ad'])

    # Sayım, aynı kişinin aynı il ve gündeki iki satırını tek oy sayar. İsimsiz kalınca da öyle kalsın, yoksa toplam artar.
    harita = [r for f in HARITA for r in tablo('oylar/' + f)[1]]
    silinen = lambda r: (r['platform'].strip().lower(), r['kisi'], r['zaman'][:19]) in uc
    duran = {G.anahtar(r) for r in harita if not silinen(r)}
    isaret = {}

    def isle(yol, sec, bosalt, tut=lambda r: True):
        alan, L = tablo(yol); out = []
        for r in L:
            if tut(r) and sec(r):
                say[yol] += 1
                oy = G.anahtar(r) if yol[6:] in HARITA else None
                if oyu_da or oy in duran:
                    continue
                jeton = isaret.setdefault(oy, secrets.token_hex(8)) if oy else secrets.token_hex(8)
                r = dict(r, zaman=r['zaman'][:10] + 'T23:59:59' + r['zaman'][19:], **{a: '' for a in bosalt})
                r['kisi' if 'kisi' in r else 'kisi_ozet'] = 'silindi-' + jeton
                if 'cid' in r:
                    r['cid'] = 'silindi-' + secrets.token_hex(8)
            out.append(r)
        if say[yol]:
            yaz[yol] = (alan, out)
        return out
    kalan = [r for f in HARITA for r in isle('oylar/' + f, silinen, ())]
    # TKM/canavar: yalnız kapanmış tur ve günler; açık olan zaten her saat canlı yorumdan yeniden yazılır
    donan = json_oku(V / 'dev' / 'donan.json', {})
    for yol, kapali in (('tkm/oylar.csv', lambda r: (V / 'tkm' / f"tur-{int(r['tur']):02d}.json").exists()), ('dev/oylar.csv', lambda r: r['gun'] in donan)):
        isle(yol, lambda r: bool(r['ad']) and (r['platform'], ad_yok(r), r['zaman'][:19]) in uc, ('ad',), kapali)
    efs = isle('oylar/efsane11-yt.csv', lambda r: r['cid'] in cid, ('ad', 'link'))
    # yalnız kişiye ait listeler: satır gider
    for yol, alan_ in (('yilbasi/adini-goremeyenler.csv', 'yorum_id'), ('oylar/yanit-log.csv', 'cid')):
        alan, L = tablo(yol); out = [r for r in L if r[alan_] not in cid and 'ig' + r[alan_] not in cid]
        if len(out) < len(L):
            say[yol] = len(L) - len(out); yaz[yol] = (alan, out)
    # il altındaki ad: o ilde oyu kalmayan silinmiş kişi
    var = {(G.pk(r['platform']), r['il'].strip(), r['kisi']) for r in kalan}
    kisiler = {(KISA[p], k) for p, k, _ in uc}
    f = V / 'oylar' / 'adlar.json'; adlar = json_oku(f, {}); yeni = {}
    for il, L in adlar.items():
        M = [x for x in L if (x['p'], x.get('k') or G.ozet(x['ad'])) not in kisiler or (x['p'], il, x.get('k') or G.ozet(x['ad'])) in var]
        say['oylar/adlar.json'] += len(L) - len(M)
        if M:
            yeni[il] = M
    if say['oylar/adlar.json']:
        yaz['oylar/adlar.json'] = yeni
    # EVET sayacı: sayı kalır, özet kimlik rastgele işarete döner
    d = json_oku(V / 'tkm' / 'evet.json', {}); evet = {k[5:] for _, k, _ in uc if k.startswith('evet:')} & set(d.get('kisiler', {}))
    if evet:
        d['kisiler'] = {(f"yt:silindi-{secrets.token_hex(6)}:{k.rsplit(':', 1)[1]}" if k in evet else k): (dict(x, z=x['z'][:10] + 'T00:00:00') if k in evet else x)
                        for k, x in d['kisiler'].items()}
        say['tkm/evet.json'] = len(evet); yaz['tkm/evet.json'] = d
    # donmuş Efsane haftaları: sayılar kalır, o hafta oyu kalmayanın adı çıkar
    for f in sorted((V / 'efsane11').glob('kesin-*.json')):
        d = json_oku(f, {}); hafta = f.stem.split('-')[1]; n = 0
        kal = {(G.efsane11._platform(r), r['kisi']) for r in efs if str(r['hafta']) == hafta}
        for a in d.get('adaylar', []):
            M = [x for x in a.get('adlar', []) if (x['p'], G.ozet(x['ad'])) not in kisiler or (x['p'], G.ozet(x['ad'])) in kal]
            n += len(a.get('adlar', [])) - len(M); a['adlar'] = M
        if n:
            say[f'efsane11/{f.name}'] = n; yaz[f'efsane11/{f.name}'] = d
    # donmuş TKM turunun içindeki kişi listeleri (yalnız ilk tur dosyalarında var)
    for f in sorted((V / 'tkm').glob('tur-*.json')):
        d = json_oku(f, {}); n = 0
        for a in ('oylar', 'gecersiz', 'mukerrer_cikan'):
            if isinstance(d.get(a), list):
                M = [x for x in d[a] if not (isinstance(x, dict) and any((x.get('platform'), x.get('zaman', '')[:19]) == (p, z) for p, _, z in uc))]
                n += len(d[a]) - len(M); d[a] = M
        if n:
            say[f'tkm/{f.name}'] = n; yaz[f'tkm/{f.name}'] = d
    return yaz, say


def toplamlar(satirlar):
    v = G.hesapla(G.birlestir(satirlar))
    return {x['il']: x['oy'] for x in v['iller']}, v


def rapor_yaz(kay, sil, oyu_da):
    yaz, say = temizle(kay, sil, oyu_da)
    once = [r for f in HARITA for r in tablo('oylar/' + f)[1]]
    sonra = [r for f in HARITA for r in (yaz['oylar/' + f][1] if 'oylar/' + f in yaz else tablo('oylar/' + f)[1])]
    (a, va), (b, vb) = toplamlar(once), toplamlar(sonra)
    kisi = lambda L: {(r['platform'], r['kisi']) for r in L if not isimsiz(r['kisi'])}
    degisen = {il: (a[il], b[il]) for il in a if a[il] != b[il]}
    print(f"  {'oy da silinirse' if oyu_da else 'oy isimsiz kalırsa'}: toplam {sum(a.values())} -> {sum(b.values())}, değişen il {len(degisen)}, "
          f"1. il {va['lider']} -> {vb['lider']}, kaydı tamamen giden kişi {len(kisi(once) - kisi(sonra))}, bir kısmı giden {len({(kay[k]['p'], kay[k]['kisi']) for k in sil} & kisi(sonra))}")
    if degisen:
        print('   ', ', '.join(f'{il} {x}->{y}' for il, (x, y) in sorted(degisen.items(), key=lambda t: t[1][1] - t[1][0])[:15]))
    print('    satır:', dict(say) or 'yok')


def rapor(bugun):
    kay, durum = kayitlar(), json_oku(DURUM, {}); s = sinif(kay, durum, bugun)
    if os.environ.get('GITHUB_ACTIONS'):                 # çalışmanın özet sayfasında görünür; yalnız sayı
        print(f"::notice title=Silinen yorum okumasi::{len(kay)} kayit; " + ', '.join(f"{a} {len(x)} kayit/{len({(kay[k]['p'], kay[k]['kisi']) for k in x})} kisi" for a, x in s.items()))
    print(f"silinen: {len(kay)} kayıt, en eskisi {min((r['zaman'][:10] for r in kay.values()), default='-')} | yorumu duruyor {len(kay) - sum(map(len, s.values()))} | "
          + ' | '.join(f"{a} {len(x)} ({len({(kay[k]['p'], kay[k]['kisi']) for k in x})} kişi)" for a, x in s.items()))
    for ad, k in (('kesin + süresi dolan', s['kesin'] | s['suresi']), ('hepsi: kimliksiz ve bekleyen de', set().union(s['kesin'], s['suresi'], s['kimliksiz'], s['bekleyen']))):
        print(' ', ad, len(k))
        if k:
            for o in (False, True):
                rapor_yaz(kay, k, o)
    return kay, s


def oku(bugun):
    L = []
    for ad, f in (('youtube', D.yt_gonderiler), ('instagram', D.ig_gonderiler)):
        try:
            x = list(f(36500))
            if not x:
                raise RuntimeError('hiç paylaşım gelmedi')
            L += x; print(f"silinen: {ad} {len(x)} paylaşım, {sum(g['okunan'] for g, _ in x)} yorum, yarım okunan {sum(not g['tam'] for g, _ in x)}")
        except Exception as e:                           # adres ve anahtar yazılmaz; o platformun kayıtlarına bu turda dokunulmaz
            print(f'silinen: {ad} okunamadı: {type(e).__name__} {getattr(e, "code", "")}')
    tamam = {g['p'] for g, _ in L} == {'youtube', 'instagram'} and all(g['tam'] for g, _ in L)
    durum = esle(kayitlar(), L, json_oku(DURUM, {}), bugun)
    DURUM.parent.mkdir(exist_ok=True)
    g = DURUM.with_suffix('.yeni'); g.write_text(json.dumps(durum, ensure_ascii=False, indent=0, sort_keys=True), encoding='utf-8'); os.replace(g, DURUM)
    G.kota.yaz()
    return tamam


def gerekirse(simdi):
    f = DURUM.with_name('kimlik-son.json'); bugun = f'{simdi:%Y-%m-%d}'
    d = json_oku(f, {}); n = d.get('n', 0) if d.get('gun') == bugun else 0
    if simdi.hour < 11 or n >= 3 or (n and d.get('tamam')):
        return
    f.parent.mkdir(exist_ok=True)
    f.write_text(json.dumps({'gun': bugun, 'n': n + 1, 'tamam': False}), encoding='utf-8')      # yarıda ölen okuma da sayılsın
    f.write_text(json.dumps({'gun': bugun, 'n': n + 1, 'tamam': oku(bugun)}), encoding='utf-8')
    rapor(bugun)


def fark(yaz):
    """Değişen dosyaların geri alma kaydı: tabloda [eski satır, yeni satır ya da None], diğerlerinde eski içerik ve değişen anahtarlar."""
    out = {}
    for yol, x in yaz.items():
        if isinstance(x, tuple):
            eski, yeni = tablo(yol)[1], x[1]
            if len(eski) == len(yeni):
                out[yol] = [[a, b] for a, b in zip(eski, yeni) if a != b]
            else:
                kal = Counter(json.dumps(r, sort_keys=True) for r in yeni); out[yol] = []
                for r in eski:
                    k = json.dumps(r, sort_keys=True)
                    if kal[k]:
                        kal[k] -= 1
                    else:
                        out[yol].append([r, None])
                out[yol] += [[None, json.loads(k)] for k, n in kal.items() for _ in range(n)]      # silinenin yerine konan isimsiz satır
        else:
            eski = json_oku(V / yol, {})
            if yol == 'oylar/adlar.json':
                out[yol] = {il: [a for a in L if a not in x.get(il, [])] for il, L in eski.items() if L != x.get(il, [])}
            elif yol == 'tkm/evet.json':
                out[yol] = [[a, eski['kisiler'][a], b] for a, b in zip(eski['kisiler'], x['kisiler']) if a != b]
            else:
                out[yol] = eski                          # donmuş hafta/tur dosyası: bir daha değişmez
    return out


def geri_al():
    n = 0
    for d in reversed(json_oku(GERI, [])):
        for yol, x in d['fark'].items():
            if yol.endswith('.csv'):
                alan, L = tablo(yol)
                for eski, yeni in x:
                    if eski is None:
                        if yeni in L:
                            L.remove(yeni)
                    elif yeni in L:
                        L[L.index(yeni)] = eski; n += 1
                    elif yeni is None and eski not in L:
                        L.append(eski); n += 1
                tablo_yaz(yol, alan, L); continue
            su = json_oku(V / yol, {})
            if yol == 'oylar/adlar.json':
                for il, L in x.items():
                    su.setdefault(il, []).extend(a for a in L if a not in su.get(il, []))
            elif yol == 'tkm/evet.json':
                for a, v, b in x:
                    if su['kisiler'].pop(b, None):
                        su['kisiler'][a] = v
            else:
                su = x
            (V / yol).write_text(json.dumps(su, ensure_ascii=False, indent=0 if yol.endswith('adlar.json') else 1), encoding='utf-8')
    GERI.unlink(missing_ok=True); print(f'silinen: {n} satır geri kondu')


def geri_ayikla(bugun, yeni=None):
    L = json_oku(GERI, []); esik = (datetime.date.fromisoformat(bugun) - datetime.timedelta(days=GERI_GUN)).isoformat()
    K = [d for d in L if d['gun'] > esik] + ([{'gun': bugun, 'fark': yeni}] if yeni else [])
    if K != L:
        GERI.write_text(json.dumps(K, ensure_ascii=False, indent=0), encoding='utf-8') if K else GERI.unlink(missing_ok=True)


def sil(bugun, kimliksiz=False, oyu_da=False):
    geri_ayikla(bugun)
    kay, durum = kayitlar(), json_oku(DURUM, {}); s = sinif(kay, durum, bugun)
    k = s['kesin'] | s['suresi'] | (s['kimliksiz'] if kimliksiz else set())
    tavan = max(TAVAN[0], int(len(kay) * TAVAN[1]))
    if len(k) > tavan and os.environ.get('TAVANI_ASAN') != '1':
        print(f'::warning::silinen: {len(k)} kayıt düşecekti, tavan {tavan}. Hiçbir şey silinmedi, elle bakılmalı'); return 1
    if not k:
        print('silinen: düşecek kayıt yok'); return 0
    yaz, say = temizle(kay, k, oyu_da)
    geri_ayikla(bugun, fark(yaz))
    if not oyu_da:                                       # boş adlı oy hiçbir listede ya da kürsüde görünmesin
        f = V / 'oylar' / 'gizli-ad.txt'; bos = G.ozet(''); eski = f.read_text(encoding='utf-8') if f.exists() else ''
        if bos not in eski:
            f.write_text(eski + ('' if not eski or eski.endswith('\n') else '\n') + bos + '\n', encoding='utf-8')
    for yol, x in yaz.items():
        if isinstance(x, tuple):
            tablo_yaz(yol, *x)
        else:
            g = V / (yol + '.yeni'); g.write_text(json.dumps(x, ensure_ascii=False, indent=0 if yol.endswith('adlar.json') else 1), encoding='utf-8'); os.replace(g, V / yol)
    kalan = kayitlar()
    DURUM.write_text(json.dumps({a: x for a, x in durum.items() if a in kalan}, ensure_ascii=False, indent=0, sort_keys=True), encoding='utf-8')
    print(f'silinen: {len(k)} kayıttan kişi bilgisi çıkarıldı', dict(say)); return 0


if __name__ == '__main__':
    a, bugun = sys.argv[1:], datetime.datetime.now(G.TZ).strftime('%Y-%m-%d')
    if a[:1] == ['oku']:
        gerekirse(datetime.datetime.now(G.TZ)) if '--gerekirse' in a else oku(bugun)
    elif a[:1] == ['rapor']:
        rapor(bugun)
    elif a[:1] == ['geri-al']:
        geri_al()
    elif a[:1] == ['sil'] and '--onay' in a:
        if '--saat' in a:                                # okuma 11:00'de; arada sayılara bakılabilsin
            f = V / 'izleme' / 'silme-son.txt'; saat = datetime.datetime.now(G.TZ).hour
            if saat < int(a[a.index('--saat') + 1]) or (f.exists() and f.read_text().strip() == bugun):
                sys.exit(0)
            f.parent.mkdir(exist_ok=True); f.write_text(bugun)
        sys.exit(sil(bugun, '--kimliksiz' in a, '--oyu-da-sil' in a))
    else:
        sys.exit(__doc__)
