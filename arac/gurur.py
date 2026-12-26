"""İLLERİN GURUR TABLOSU (cihan 26 Ara): her ilin kazandığı kupalar, tarihleriyle. gurur.json'u yazar (gurur.html okur).
Saatlik "Harita guncelle" işinde guncelle.py ve tkm_tur.py'den SONRA çalışır.

Kupalar (her biri kendi simgesiyle):
  bulusuyor  O günün İller Buluşuyor bölümünde tacı takan il (gün sonunda toplam oyda 1. olan).
  yildiz     Günün yıldızı: o gün en çok oy alan il (oylar/sampiyonlar.csv).
  tkm        Taş-Kağıt-Makas sezon şampiyonu: 15 puana tek başına ilk ulaşan il (kural tkm.html ile aynı).

Kayıt: {gun: oyların günü, aciklama: açıklandığı an, kupa, il, plaka, ...}. Bir günün kupası, o günün Buluşuyor bölümünün yayın
saatinden ÖNCE gurur.json'a girmez (depo herkese açık). Tac gece ilk çalışmada dondurulur ve o saate kadar gizli depoda bekler
(oylar/tac.csv; yayından önce elle düzeltilebilir). gurur.json'a girmiş taç kaydı bir daha değişmez.
Kullanım: python arac/gurur.py"""
import csv, datetime, json, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import guncelle as G  # noqa: E402

HEDEF = 15
YENER = {'tas': 'makas', 'kagit': 'tas', 'makas': 'kagit'}
AY = ['Ocak', 'Şubat', 'Mart', 'Nisan', 'Mayıs', 'Haziran', 'Temmuz', 'Ağustos', 'Eylül', 'Ekim', 'Kasım', 'Aralık']
PLAKA = {il: i + 1 for i, il in enumerate(G.ILLER)}
SIRA = {'bulusuyor': 0, 'yildiz': 1, 'tkm': 2}


def tkm_acilis(yazi, simdi):
    """'26 Aralık 11:00' -> datetime (TSİ). Yıl yazmaz: şimdiye en yakın olan yıl."""
    m = re.fullmatch(r'\s*(\d{1,2})\s+(\S+)\s+(\d{1,2})[:.](\d{2})\s*', yazi or '')
    if not m or m[2] not in AY:
        return None
    aday = []
    for y in (simdi.year - 1, simdi.year, simdi.year + 1):
        try:
            aday.append(datetime.datetime(y, AY.index(m[2]) + 1, int(m[1]), int(m[3]), int(m[4]), tzinfo=simdi.tzinfo))
        except ValueError:   # 29 Şubat
            pass
    return min(aday, key=lambda a: abs(a - simdi)) if aday else None


def tkm_sampiyonlari(turlar):
    """[(tur, plaka, puan, sezon)]. tkm.html'deki sezon hesabı: G 3, B 1; en çok puan >= 15 ve tek başına ise şampiyon, sonra sıfırlanır.
    Yalnız Hamiyet'in elini açtığı turlar sayılır."""
    out, puan, sezon = [], {}, 1
    for t in turlar:
        h = t.get('hamiyet')
        if not h:
            continue
        for p, d in t['iller'].items():
            puan[p] = puan.get(p, 0) + (3 if YENER[d['e']] == h else 1 if d['e'] == h else 0)
        mx = max(puan.values(), default=0)
        tepe = [p for p, x in puan.items() if x == mx]
        if mx >= HEDEF and len(tepe) == 1:
            out.append((t, int(tepe[0]), mx, sezon))
            puan, sezon = {}, sezon + 1
    return out


def tac_dondur(dun):
    """Dünün tacı: gün sonuna kadarki bütün oylarda 1. olan il. Günde bir kez yazılır, sonradan gelen oy değiştirmez."""
    f = G.O / 'tac.csv'
    rows = G.oku(f)
    if dun not in {r['gun'] for r in rows}:
        oylar = G.birlestir([r for a in ('pc', 'yt-api', 'ig-api', 'fb-api') for r in G.oku(G.O / f'{a}.csv')])
        v = G.hesapla([r for r in oylar if r.get('zaman', '')[:10] <= dun])
        if v['lider']:
            rows.append({'gun': dun, 'il': v['lider'], 'oy': v['ilk5'][0]['oy']})
            with open(f, 'w', encoding='utf-8', newline='') as h:
                w = csv.DictWriter(h, fieldnames=['gun', 'il', 'oy']); w.writeheader(); w.writerows(rows)
    return rows


def calis(simdi=None):
    simdi = simdi or datetime.datetime.now(G.TZ)
    f = G.K / 'gurur.json'
    eski = json.loads(f.read_text(encoding='utf-8'))['kayitlar'] if f.exists() else []
    bolum = {x['gun']: x for x in json.loads((G.K / 'kazananlar.json').read_text(encoding='utf-8'))}

    def yayin(gun):
        z = ((bolum.get(gun) or {}).get('bulusuyor') or {}).get('zaman')
        return datetime.datetime.fromisoformat(z) if z else datetime.datetime.combine(
            datetime.date.fromisoformat(gun) + datetime.timedelta(days=1), datetime.time(13), G.TZ)

    def kayit(gun, kupa, il, oy):
        url = ((bolum.get(gun) or {}).get('bulusuyor') or {}).get('url')
        return {'gun': gun, 'aciklama': yayin(gun).isoformat(timespec='minutes'), 'kupa': kupa, 'il': il, 'plaka': PLAKA[il], 'oy': int(oy),
                **({'video': url} if url else {})}

    tac = {x['gun']: x for x in eski if x['kupa'] == 'bulusuyor'}
    dun = (simdi.date() - datetime.timedelta(days=1)).isoformat()
    for r in tac_dondur(dun):
        if r['gun'] not in tac and yayin(r['gun']) <= simdi and r['il'] in PLAKA:
            tac[r['gun']] = kayit(r['gun'], 'bulusuyor', r['il'], r['oy'])
    out = [dict(x, **({'video': u} if (u := ((bolum.get(g) or {}).get('bulusuyor') or {}).get('url')) else {})) for g, x in tac.items()]
    out += [kayit(g, 'yildiz', x['il'], x['oy']) for g, x in bolum.items() if yayin(g) <= simdi and x['il'] in PLAKA]
    # TKM: tur sonucu zaten yalnız videosu yayına girince turlar.json'a açılır
    tk = G.K / 'tkm' / 'turlar.json'
    for t, p, puan, sezon in tkm_sampiyonlari(json.loads(tk.read_text(encoding='utf-8'))['turlar'] if tk.exists() else []):
        once = next((x for x in eski if x['kupa'] == 'tkm' and x['tur'] == t['tur']), None)   # tarih ilk yazıldığı gibi kalır
        a = datetime.datetime.fromisoformat(once['aciklama']) if once else tkm_acilis(t.get('acilis'), simdi) or simdi
        out.append({'gun': (a.date() - datetime.timedelta(days=1)).isoformat(), 'aciklama': a.isoformat(timespec='minutes'), 'kupa': 'tkm',
                    'il': G.ILLER[p - 1], 'plaka': p, 'puan': puan, 'tur': t['tur'], 'sezon': sezon})
    out.sort(key=lambda x: (x['gun'], -SIRA[x['kupa']]), reverse=True)
    # dünün kupaları henüz açıklanmadıysa takvimde yalnız saati görünür
    bek = {'gun': dun, 'zaman': yayin(dun).isoformat(timespec='minutes')} if yayin(dun) > simdi else None
    f.write_text(json.dumps({'guncelleme': simdi.isoformat(timespec='seconds'), 'bekleyen': bek, 'kayitlar': out}, ensure_ascii=False, indent=1),
                 encoding='utf-8')
    print(f'gurur.json: {len(out)} kupa, {len({x["il"] for x in out})} il')


if __name__ == '__main__':
    calis()
