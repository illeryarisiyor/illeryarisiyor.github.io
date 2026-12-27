"""Sitede görünen adların rütbesi: rutbe.json (cihan 27 Ara 2026: "rütbeyi o zaman sitemizede yayalım").
Hesap videodakiyle aynı: kişi (platform + hesap) herhangi bir oyuna kaç FARKLI gün yazdıysa; günde en fazla 1, düşmez.
Ham kayıtlar gizli depodan okunur (VERI_DIR ya da veri/). Açık depoya YALNIZ sitede zaten yazan adların rütbe sırası gider
(1 = Komşu ... 11 = Baş Tacı; Konuk yazılmaz, dosyada olmayan ad Konuk'tur). Gün sayısı ve gizlenen adlar yazılmaz.
Saatlik işte harita, TKM ve ek oyun adımlarından SONRA çalışır. Kayıt eksikse dosyaya dokunmaz, eski rütbeler kalır."""
import csv, hashlib, json, os
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

K = Path(__file__).resolve().parent.parent
V = Path(os.environ.get('VERI_DIR') or (K / 'veri')).resolve()
GUNLER = [1, 2, 5, 8, 12, 18, 25, 40, 60, 90, 180, 365]
AD = ['Konuk', 'Komşu', 'Çaydaş', 'Hemşehri', 'Gönüldaş', 'Sırdaş', 'Yiğit', 'Usta', 'Bilge', 'Kahraman', 'Çınar', 'Baş Tacı']
KAYIT = ['oylar/pc.csv', 'oylar/yt-api.csv', 'oylar/ig-api.csv', 'oylar/fb-api.csv', 'tkm/oylar.csv', 'dev/oylar.csv', 'oylar/efsane11-yt.csv']
KOD = {'youtube': 'yt', 'instagram': 'ig', 'facebook': 'fb', 'tiktok': 'tt', '': 'yt'}


def sira(n): return max(i for i, g in enumerate(GUNLER) if g <= max(1, n))
def yalin(ad): return ad.strip().lstrip('@')
def ozet(ad): return hashlib.sha256(yalin(ad).lower().encode()).hexdigest()


def gunler():
    """{(yt|ig|fb|tt, kişi özeti): farklı gün kümesi}"""
    d = defaultdict(set)
    for f in KAYIT:
        if not (V / f).exists():
            if f.endswith('fb-api.csv'): continue
            raise SystemExit(f'{f} yok: rütbe eksik çıkardı, rutbe.json değişmedi')
        with open(V / f, encoding='utf-8-sig', newline='') as h:
            for r in csv.DictReader(h):
                z = (r.get('zaman') or '')[:10]
                kisi = (r.get('kisi') or '').strip() or (ozet(r['ad']) if (r.get('ad') or '').strip() else '')
                p = (r.get('platform') or r.get('p') or '').strip().lower()
                if z and kisi: d[KOD.get(p, p), kisi].add(z)
    return d


def sitedeki_adlar():
    """Sitenin gösterdiği dosyalarda geçen (platform, ad) ikilileri."""
    s = set()

    def gez(o):
        if isinstance(o, dict):
            if isinstance(o.get('ad'), str) and o.get('p') in ('yt', 'ig', 'fb', 'tt'): s.add((o['p'], yalin(o['ad'])))
            for v in o.values(): gez(v)
        elif isinstance(o, list):
            for v in o: gez(v)
        elif isinstance(o, str) and o[:3] in ('yt:', 'ig:', 'fb:', 'tt:'): s.add((o[:2], yalin(o[3:])))
    for f in [K / 'data.json', K / 'efsane11/sonuc.json', K / 'tkm/turlar.json', *sorted((K / 'dev').glob('gunler*.json'))]:
        if f.exists(): gez(json.loads(f.read_text(encoding='utf-8')))
    return s


ADLA_ARAMA = True   # False: rutbeler.html yalnız haritayı ve sayıları gösterir, adlı dosya hiç yazılmaz


def yaz(ad, veri):
    y = K / ad
    eski = json.loads(y.read_text(encoding='utf-8')) if y.exists() else {}
    if {k: v for k, v in eski.items() if k != 'guncelleme'} == veri: return
    y.write_text(json.dumps({'guncelleme': datetime.now(timezone(timedelta(hours=3))).isoformat(timespec='seconds'), **veri}, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')


def ara_yaz(kisiler):
    """rutbe-ara.json: rutbeler.html'in arama verisi. Yalnız sitede zaten yazan adlar; her tur baştan yazılır, siteden çıkan ad buradan da çıkar.
    Satır: [platform, ad, rütbe sırası, sıradaki rütbeye kalan gün, [haritada yazdığı iller]]"""
    il = defaultdict(list)
    D = json.loads((K / 'data.json').read_text(encoding='utf-8'))
    for i, v in D.get('isteyenler', {}).items():
        for x in v['adlar']: il[x['p'], yalin(x['ad'])].append(i)
    L = [[p, a, sira(n), (GUNLER[sira(n) + 1] - max(1, n)) if sira(n) + 1 < len(GUNLER) else 0, il.get((p, a), [])] for p, a, n in kisiler]
    if ADLA_ARAMA: yaz('rutbe-ara.json', {'k': L})
    # rutbe-il.json: haritadaki sayılar, ad içermez. {iller: {plaka: [il adı, [rütbe başına kişi]]}, toplam: [...]}; iki ile yazan ikisinde de sayılır.
    say = lambda k: [sum(x[2] == i for x in k) for i in range(len(GUNLER))]
    yaz('rutbe-il.json', {'iller': {str(x['plaka']): [x['il'], say([k for k in L if x['il'] in k[4]])] for x in D['iller']}, 'toplam': say(L)})


def main():
    g = gunler(); bugun = datetime.now(timezone(timedelta(hours=3))).date().isoformat(); ek = defaultdict(set)
    for l in json.loads((V / 'oylar/adlar.json').read_text(encoding='utf-8')).values():
        for x in l:
            if x.get('k'): ek[x.get('p') or 'yt', yalin(x['ad'])].add(x['k'])
    c, out, yok = Counter(), {'yt': {}, 'ig': {}, 'fb': {}, 'tt': {}}, 0
    adlar = sitedeki_adlar(); kisiler = []
    for p, a in sorted(adlar):
        L = [g.get((p, h), ()) for h in {ozet(a)} | ek[p, a]]
        yok += not any(L); n = max(sum(z < bugun for z in x) for x in L); i = sira(n); c[i] += 1; kisiler.append((p, a, n))
        if i: out[p][a] = i
    if not adlar or yok > len(adlar) * .1:
        raise SystemExit(f'{len(adlar)} addan {yok} tanesi kayıtta yok: rutbe.json değişmedi')
    ara_yaz(kisiler)
    y = K / 'rutbe.json'; yeni = {p: v for p, v in out.items() if v}
    eski = json.loads(y.read_text(encoding='utf-8')) if y.exists() else {}
    print('sitedeki ad', len(adlar), '| kayıtta bulunmayan', yok, '|', {AD[i]: c[i] for i in sorted(c)})
    if {k: v for k, v in eski.items() if k != 'guncelleme'} == yeni: return
    y.write_text(json.dumps({'guncelleme': datetime.now(timezone(timedelta(hours=3))).isoformat(timespec='seconds'), **yeni}, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')


if __name__ == '__main__': main()
