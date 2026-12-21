"""Türkiye'nin Efsane 11'i - sandık sayımı (harita sayımından TAMAMEN AYRI).

Kurallar (cihan, 15 Ara):
  - Sadece başlığında "Efsane 11" geçen videoların yorumları ve yanıtları okunur. Bu videolar haritaya SAYILMAZ
    (guncelle.py yt_cek bunları il oyundan çıkarır).
  - Geçerli oy: yorumdaki ilk 1-10 numarası (1️⃣..🔟 dahil). Numara yoksa ve yorum o haftanın TEK bir adayının adını
    içeriyorsa o adayın numarası sayılır.
  - Kişi başına GÜNDE 1 oy (cihan, 16 Ara 08:13: "her gün yeni yorum yeni oy"): kişinin o gün (TSİ) İLK geçerli oyu sayılır.
    Haritadaki kuralla aynı. Sandık açık kaldığı her gün yeniden oy verilebilir.
  - Oy, yorum zamanı hangi haftanın [acilis, kapanis] aralığındaysa o haftaya gider. Aralık dışındakiler sayılmaz.
  - Eşitlikte o sayıya İLK ulaşan aday önde.
  - Kanalın kendi yorumları sayılmaz. Gizli listedeki (oylar/gizli-ad.txt) kişilerin oyu sayılır, adı gösterilmez.
  - Kapanıştan sonra o haftanın sonucu efsane11/kesin-<hafta>.json olarak dondurulur; sonradan silinen ya da
    düzenlenen yorumlar sonucu değiştirmez.

Dosyalar:
  efsane11/ayar.json     : mevkiler, haftalar (acilis, kapanis, adaylar) - elle yazılır
  oylar/efsane11-yt.csv  : ham oy kayıtları (cid, video, hafta, no, kisi=özet, ad, zaman)
  efsane11/sonuc.json    : sitenin okuduğu sonuç
"""
import csv, datetime, json, re
from collections import defaultdict
from pathlib import Path

K = Path(__file__).resolve().parent.parent
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from veri import V   # ham kayıtlar gizli depoda (cihan 21 Ara)
O = V / 'oylar'
E = V / 'efsane11'          # ayar, kesin-N, son_video: gizli
SONUC = K / 'efsane11' / 'sonuc.json'   # sitenin okuduğu sonuç: herkese açık
TZ = datetime.timezone(datetime.timedelta(hours=3))
HAM = O / 'efsane11-yt.csv'
ALAN = ['cid', 'video', 'hafta', 'no', 'kisi', 'ad', 'zaman', 'p', 'link']   # p: yt / ig / fb; link: Facebook'ta yorumun adresi
KEYCAP = {'🔟': ' 10 '}
KEYCAP.update({f'{i}️⃣': f' {i} ' for i in range(10)})
KEYCAP.update({f'{i}⃣': f' {i} ' for i in range(10)})
NO_RE = re.compile(r'(?<![0-9])(10|[1-9])(?![0-9]|[.,:/-][0-9])')


def _kat(s):
    import unicodedata
    s = s.replace('İ', 'i').replace('I', 'ı').lower()
    s = s.translate(str.maketrans('çğıöşüâîû', 'cgiosuaiu'))
    return unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode()


def efsane_mi(baslik):
    return 'efsane 11' in _kat(baslik or '').replace("'", ' ')


def ayar():
    return json.loads((E / 'ayar.json').read_text(encoding='utf-8'))


def hafta_bul(a, zaman):
    for h in a['haftalar']:
        if h.get('acilis') and h['acilis'] <= zaman <= h['kapanis']:
            return h
    return None


def oy_coz(metin, adaylar):
    """Yorumdan numara (1-10) çıkarır; yoksa tek bir aday adından numara. Bulamazsa None."""
    t = metin or ''
    for k, v in KEYCAP.items():
        t = t.replace(k, v)
    m = NO_RE.search(t)
    if m:
        return int(m.group(1))
    bulunan = isim_eslesen(t, adaylar)
    return bulunan.pop() if len(bulunan) == 1 else None


def isim_eslesen(metin, adaylar):
    """Yorumda adı geçen adayların numaraları (küme). Tekse oy sayılır; birden çoksa belirsizdir (rakam istenir)."""
    kt = ' ' + re.sub(r'[^a-z0-9]+', ' ', _kat(metin or '')) + ' '
    bulunan = set()
    for i, ad in enumerate(adaylar, 1):
        parca = _kat(ad).split()
        anahtarlar = {' '.join(parca), parca[-1]}
        # ilk ad sadece bu listede tekse anahtar olur (iki "Volkan" varsa "volkan" kimseyi seçmez)
        if sum(1 for x in adaylar if _kat(x).split()[0] == parca[0]) == 1:
            anahtarlar.add(parca[0])
        if any(f' {a} ' in kt for a in anahtarlar if len(a) >= 3):
            bulunan.add(i)
    # ortak ilk ad (ör. iki "Volkan"): tek başına yazılmışsa ikisi de aday sayılır -> belirsiz
    for i, ad in enumerate(adaylar, 1):
        ilk = _kat(ad).split()[0]
        if len(ilk) >= 3 and f' {ilk} ' in kt and sum(1 for x in adaylar if _kat(x).split()[0] == ilk) > 1:
            ayni = [j for j, x in enumerate(adaylar, 1) if _kat(x).split()[0] == ilk]
            if not any(j in bulunan for j in ayni):
                bulunan.update(ayni)
    return bulunan


def oku():
    return list(csv.DictReader(open(HAM, encoding='utf-8-sig'))) if HAM.exists() else []


def kaydet(yeni):
    """yeni: [{cid, video, kisi, ad, zaman, metin}] -> çözülüp ham dosyaya eklenir (cid tekil; eski kayıt korunur)."""
    a = ayar()
    eski = {r['cid']: r for r in oku()}
    n = 0
    for y in yeni:
        if y['cid'] in eski:
            continue
        h = hafta_bul(a, y['zaman'])
        if not h:
            continue
        no = oy_coz(y.get('metin', ''), h.get('adaylar', []))
        if not no:
            continue
        eski[y['cid']] = {'cid': y['cid'], 'video': y['video'], 'hafta': h['hafta'], 'no': no,
                          'kisi': y['kisi'], 'ad': y['ad'], 'zaman': y['zaman'],
                          'p': y.get('p') or _platform(y), 'link': y.get('link', '')}
        n += 1
    O.mkdir(exist_ok=True)
    with open(HAM, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=ALAN)
        w.writeheader()
        w.writerows(sorted(eski.values(), key=lambda r: r['zaman']))
    return n


def _gizli():
    f = O / 'gizli-ad.txt'
    return {x.strip() for x in f.read_text(encoding='utf-8').splitlines() if x.strip()} if f.exists() else set()


def hafta_hesapla(h, rows, gizli):
    ilk = {}   # (kişi, gün) -> o günün ilk geçerli oyu
    for r in sorted((r for r in rows if str(r['hafta']) == str(h['hafta'])), key=lambda r: r['zaman']):
        if (r['kisi'], r['zaman'][:10]) not in ilk:
            ilk[(r['kisi'], r['zaman'][:10])] = r
    oy = defaultdict(list)
    for r in ilk.values():
        oy[int(r['no'])].append(r)
    adaylar = []
    for i, ad in enumerate(h.get('adaylar', []), 1):
        rs = sorted(oy.get(i, []), key=lambda r: r['zaman'])
        adaylar.append({'no': i, 'ad': ad, 'oy': len(rs), '_son': rs[-1]['zaman'] if rs else '9',
                        'adlar': _adlar(rs, gizli),
                        'gunluk': _gunluk(rs)})
    sira = sorted([x for x in adaylar if x['oy']], key=lambda x: (-x['oy'], x['_son'], x['no']))
    for x in adaylar:
        x.pop('_son')
    # Gün gün sonuç (cihan 16 Ara: oylar tarihe göre tutulur, her gün sonuç videosu yapılır)
    gun_gun = {}
    for r in sorted(ilk.values(), key=lambda r: r['zaman']):
        g = gun_gun.setdefault(r['zaman'][:10], {'toplam': 0, 'oy': defaultdict(int), 'adlar': defaultdict(list)})
        g['toplam'] += 1
        g['oy'][int(r['no'])] += 1
        g['adlar'][int(r['no'])].append(r)
    for g in gun_gun.values():
        g['oy'] = {str(k): v for k, v in sorted(g['oy'].items())}
        g['adlar'] = {str(k): _adlar(v, gizli) for k, v in sorted(g['adlar'].items())}
    return {'toplam': len(ilk), 'adaylar': adaylar, 'gun_gun': dict(sorted(gun_gun.items())),
            'onde': [{'no': x['no'], 'ad': x['ad'], 'oy': x['oy']} for x in sira[:max(h.get('kac', 1), 3)]]}


def _platform(r):
    c = str(r.get('cid', ''))
    return r.get('p') or ('ig' if c.startswith('ig') else 'fb' if c.startswith('fb') else 'yt')


def _adlar(rs, gizli):
    """Sitede gösterilecek oy verenler: @ad + platform + profil linki (aynı kişi bir kez)."""
    out, gor = [], set()
    for r in rs:
        if r['kisi'] in gizli or not r.get('ad'):
            continue
        p, ad = _platform(r), r['ad'].lstrip('@')
        if (p, r['kisi']) in gor:
            continue
        gor.add((p, r['kisi']))
        if p == 'fb':   # Facebook kullanıcı adı vermez: ad soyad + yorumun linki
            out.append({'ad': r['ad'], 'p': p, 'link': r.get('link') or 'https://www.facebook.com/'})
            continue
        link = f'https://www.instagram.com/{ad}' if p == 'ig' else f'https://www.youtube.com/@{ad}'
        out.append({'ad': '@' + ad, 'p': p, 'link': link})
    return out


def _gunluk(rs):
    g = defaultdict(int)
    for r in rs:
        g[r['zaman'][:10]] += 1
    return dict(sorted(g.items()))


def son_video_yaz(son):
    """En son yay?nlanan Efsane 11 videosu (yayin, id) -> efsane11/son_video.json; sayfadaki 'Videoya git' d??mesi buna gider."""
    if not son or not son[1]:
        return
    d = {'id': son[1], 'url': f'https://youtube.com/shorts/{son[1]}', 'yayin': son[0]}
    f = E / 'son_video.json'
    s = json.dumps(d, ensure_ascii=False, indent=1)
    if not f.exists() or f.read_text(encoding='utf-8') != s:
        f.write_text(s, encoding='utf-8')


def hesapla_yaz(now=None):
    now = now or datetime.datetime.now(TZ)
    simdi = now.strftime('%Y-%m-%dT%H:%M:%S')
    a = ayar()
    rows, gizli = oku(), _gizli()
    haftalar, aktif = [], None
    for h in a['haftalar']:
        d = {k: h.get(k) for k in ('hafta', 'mevki', 'kac', 'acilis', 'kapanis', 'video')}
        if not h.get('acilis') or simdi < h['acilis']:
            d['durum'] = 'bekliyor'
        elif simdi <= h['kapanis']:
            d['durum'] = 'acik'
            aktif = h['hafta']
        else:
            d['durum'] = 'kapandi'
        if d['durum'] != 'bekliyor':
            kf = E / f"kesin-{h['hafta']}.json"
            if d['durum'] == 'kapandi' and kf.exists():
                d.update(json.loads(kf.read_text(encoding='utf-8')))
            else:
                d.update(hafta_hesapla(h, rows, gizli))
                if d['durum'] == 'kapandi':
                    kf.write_text(json.dumps({k: d[k] for k in ('toplam', 'adaylar', 'onde')}, ensure_ascii=False, indent=1),
                                  encoding='utf-8')
            gun_ad = ['Pazartesi', 'Salı', 'Çarşamba', 'Perşembe', 'Cuma', 'Cumartesi', 'Pazar']
            kp = datetime.datetime.fromisoformat(h['kapanis'])
            d['kapanis_metin'] = f"{kp.day} {a['aylar'][kp.month - 1]} {gun_ad[kp.weekday()]} gece 24:00"
        haftalar.append(d)
    out = {'guncelleme': now.strftime('%Y-%m-%dT%H:%M:%S+03:00'), 'guncelleme_metin': now.strftime('%d.%m.%Y %H:%M'),
           'aktif': aktif, 'mevkiler': a['mevkiler'], 'haftalar': haftalar}
    sv = E / 'son_video.json'
    if sv.exists():
        out['son_video'] = json.loads(sv.read_text(encoding='utf-8')).get('url')
    SONUC.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f"efsane11: aktif hafta {aktif}, ham oy {len(rows)}")
    return out
