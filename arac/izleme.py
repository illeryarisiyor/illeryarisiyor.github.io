"""Performans ve risk ölçümü (cihan 16 Ara: "risk olduğunda bana haber ver"). Saatlik işte çalışır, izleme/durum.json yazar.
Bir bulut görevi günde birkaç kez bu dosyayı okur; 'riskler' boş değilse cihan'a bildirim gönderir."""
import csv, datetime, json
from collections import Counter
from pathlib import Path
K = Path(__file__).resolve().parent.parent
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from veri import V   # ham kayıtlar gizli depoda (cihan 21 Ara)
O, I = V / 'oylar', V / 'izleme'
TZ = datetime.timezone(datetime.timedelta(hours=3))
ESIK = {'gunluk_yorum': 500, 'saatlik_yorum': 150, 'kota_yuzde': 70, 'data_kb': 1500, 'elle_bekleyen': 40}


def oku(f):
    return list(csv.DictReader(open(f, encoding='utf-8-sig'))) if f.exists() else []


def olc(bilgi=None):
    simdi = datetime.datetime.now(TZ)
    bugun, dun = simdi.strftime('%Y-%m-%d'), (simdi - datetime.timedelta(days=1)).strftime('%Y-%m-%d')
    satir = []
    for ad, pl in (('yt-api.csv', 'youtube'), ('ig-api.csv', 'instagram'), ('fb-api.csv', 'facebook'), ('pc.csv', 'youtube'), ('efsane11-yt.csv', 'efsane')):
        satir += [(r.get('zaman', ''), pl) for r in oku(O / ad)]
    gun = Counter(z[:10] for z, _ in satir)
    plat = Counter(p for z, p in satir if z[:10] == bugun)
    saat = Counter(z[:13] for z, _ in satir if z[:10] in (bugun, dun))
    kota = json.loads((I / 'kota.json').read_text(encoding='utf-8')) if (I / 'kota.json').exists() else {}
    kgun = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=8)).strftime('%Y-%m-%d')
    data_kb = round((K / 'data.json').stat().st_size / 1024) if (K / 'data.json').exists() else 0
    d = {'olculdu': simdi.strftime('%Y-%m-%dT%H:%M'), 'bugun_oy': gun.get(bugun, 0), 'dun_oy': gun.get(dun, 0),
         'bugun_platform': dict(plat), 'en_yogun_saat': max(saat.items(), key=lambda x: x[1]) if saat else None,
         'son7gun': {g: gun.get(g, 0) for g in [(simdi - datetime.timedelta(days=i)).strftime('%Y-%m-%d') for i in range(6, -1, -1)]},
         'youtube_kota_bugun': kota.get(kgun, 0), 'youtube_kota_yuzde': round(kota.get(kgun, 0) / 100),
         'data_json_kb': data_kb, **(bilgi or {})}
    r = []
    if d['bugun_oy'] >= ESIK['gunluk_yorum']:
        r.append(f"Yorum akını: bugün {d['bugun_oy']} oy yorumu (eşik {ESIK['gunluk_yorum']}). 'Yorum akını' planına geçme zamanı olabilir.")
    if d['en_yogun_saat'] and d['en_yogun_saat'][1] >= ESIK['saatlik_yorum']:
        r.append(f"Tek saatte {d['en_yogun_saat'][1]} oy ({d['en_yogun_saat'][0]}:00): bir video patlamış olabilir ya da toplu sahte oy.")
    if d['youtube_kota_yuzde'] >= ESIK['kota_yuzde']:
        r.append(f"YouTube kotası %{d['youtube_kota_yuzde']} doldu: cevaplar seçici yapılmalı.")
    if data_kb >= ESIK['data_kb']:
        r.append(f"data.json {data_kb} KB: harita telefonda yavaşlayabilir, adlar il il bölünmeli.")
    if (bilgi or {}).get('elle_bekleyen', 0) >= ESIK['elle_bekleyen']:
        r.append(f"{bilgi['elle_bekleyen']} yorum elle cevap bekliyor.")
    for h in (bilgi or {}).get('hatalar', []):
        r.append('Hata: ' + h)
    d['riskler'] = r
    I.mkdir(exist_ok=True)
    (I / 'durum.json').write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding='utf-8')
    print('izleme:', d['bugun_oy'], 'oy bugün | kota %', d['youtube_kota_yuzde'], '| data', data_kb, 'KB | risk', len(r))
    return d


if __name__ == '__main__':
    import sys
    hatalar = []
    for f in sys.argv[1:]:   # iş adımlarının çıktıları: hata satırları toplanır
        p = Path(f)
        if p.exists():
            for l in p.read_text(encoding='utf-8', errors='replace').splitlines():
                if 'hatası' in l or 'Traceback' in l or 'YANLIŞ' in l or 'okunamadı' in l:
                    hatalar.append(l.strip()[:160])
    elle = 0
    for f in sys.argv[1:]:
        p = Path(f)
        if p.exists():
            import re
            for m in re.finditer(r'(\d+) (?:yorum elle bakılmak|elle bakılacak)', p.read_text(encoding='utf-8', errors='replace')):
                elle += int(m.group(1))
    olc({'hatalar': hatalar[:5], 'elle_bekleyen': elle})
