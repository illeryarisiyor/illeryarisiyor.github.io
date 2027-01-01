"""Sitedeki sekmelerin altındaki "Bölümler" kutusunun verisi: videolar.json (cihan 27 Ara: her sekmede kendi serisi, tarihe göre izlenir).

YouTube API KULLANMAZ, kota harcamaz: serilerin herkese açık RSS akışları (feeds/videos.xml) ve kanal sayfası okunur.
Akış en yeni 15 bölümü verir; eskiler videolar.json'da birikir. Yeni bölüm, video serinin oynatma listesindeyse kendiliğinden girer.
Yalnız HERKESE AÇIK video yazılır: planlı/özel video akışta yoktur; liste dışı video, kanalın kendi sayfasında görünmediği için alınmaz.
Okunamayan seri eski haliyle kalır, dosya hiçbir zaman boşaltılmaz.

Kullanım:  python arac/videolar.py [--cikti DOSYA]"""
import datetime, json, re, sys, time, urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

K = Path(__file__).resolve().parent.parent
KANAL = 'UChQdKHcoI7gbrTQy7-_eVIg'
TZ = datetime.timezone(datetime.timedelta(hours=3))
AKIS = 'https://www.youtube.com/feeds/videos.xml?'
SAYFA = 'https://www.youtube.com/@illeryarisiyor/'
AKIS_SINIRI = 15
# (anahtar, oynatma listesi, sitede görünen ad). Sayfalar data-bolumler="anahtar,anahtar" ile seçer; "hepsi" = bu sıra + yeni listeler.
SERILER = [
    ('bulusuyor', 'PLcRfwFa6howk', '🗺️ İller Buluşuyor'),
    ('tkm', 'PLC3651Hdqn5M', '✊ Taş-Kağıt-Makas'),
    ('dev', 'PLLEGYav3Eh3s', '👹 Devi Uyandır'),
    ('efsane11', 'PLERUwLtLWatE', '⚽ Efsane 11'),
    ('karate', 'PLaL2dGn93IZY', '🥋 İller Karatesi'),
    ('destekci', 'PLMtDKhVzYwoQ', '💛 Sadık Destekçiler'),
    ('yilbasi', 'PLQ9hfFZCwJ9Y', '🎄 Kapı Çalıyor!'),
    ('pazar', 'PLADv2oR344WA', '🎄 Yılbaşı Pazarı'),
    ('divan', 'PLPMGYgkF8i-8', '⚖️ İller Divanı'),
    ('dertlesiyor', 'PLN4z0HA0xLwI', '💬 İller Dertleşiyor'),
    ('destan', 'PLOkOixBYvu6w', '📜 İller Destanı'),
    ('ilsesi', 'PLfib6VYypNeI', '🎤 İl Sesi'),
    ('sive', 'PLLv5gk6tgfJI', '🗣️ Şive Düellosu'),
    ('yarisiyor', 'PLSdAkY5939vU', '🍲 İller Yarışıyor'),
    ('kapisiyor', 'PLMEZ2S98BX1I', '🥊 İller Kapışıyor'),
    ('ondekim', 'PLaufU5RMLHW4', '🏆 Önde Kim?'),
]
# Bölüm sırasıyla dizilen listeler: liste akışı hep ilk 15 bölümü verir, yeniler kanalın kendi akışından başlığa bakılarak eklenir; bilinen bölüm düşürülmez.
SIRALI = {'karate': 'i̇ller karatesi'}
# Aynı serinin ayrı oynatma listesindeki kısaları (1 Oca 2027): sitede tek seri kalır, ayrı seri olarak eklenmez.
EK_LISTE = {'karate': 'PLBRjL8dbnaFM'}
NS = {'a': 'http://www.w3.org/2005/Atom', 'yt': 'http://www.youtube.com/xml/schemas/2015'}


def getir(url):
    for bekle in (3, 8, None):
        try:
            r = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0', 'Accept-Language': 'tr'})
            return urllib.request.urlopen(r, timeout=20).read().decode('utf-8', 'replace')
        except Exception:
            if bekle is None:
                raise
            time.sleep(bekle)


def temiz(baslik):
    """Başlıktaki #etiketleri atar."""
    return re.sub(r'\s+', ' ', re.sub(r'#[^\s#]+', '', baslik)).strip(' |')


def akis(sorgu):
    """RSS akışı -> [{id, t (TSİ), ad, d (dikey mi)}]; aynı video listede iki kez olabilir."""
    out = {}
    for e in ET.fromstring(getir(AKIS + sorgu)).findall('a:entry', NS):
        v = e.findtext('yt:videoId', '', NS)
        if not re.fullmatch(r'[\w-]{11}', v) or e.findtext('yt:channelId', KANAL, NS) not in (KANAL, KANAL[2:]):
            continue
        t = datetime.datetime.fromisoformat(e.findtext('a:published', '', NS)).astimezone(TZ)
        url = e.find('a:link', NS)
        out[v] = {'id': v, 't': t.strftime('%Y-%m-%dT%H:%M'), 'ad': temiz(e.findtext('a:title', '', NS)),
                  'd': int(url is not None and '/shorts/' in url.get('href', ''))}
    return list(out.values())


def acik_videolar():
    """Herkese açık videolar, kanalın kendi sayfalarından: {1: Shorts sekmesi, 0: Videolar sekmesi, 'akis': kanal akışı}."""
    out = {}
    for k, is_ in ((1, lambda: set(re.findall(r'"videoId":"([\w-]{11})"', getir(SAYFA + 'shorts')))),
                   (0, lambda: set(re.findall(r'"videoId":"([\w-]{11})"', getir(SAYFA + 'videos')))),
                   ('akis', lambda: {v['id'] for v in akis('channel_id=' + KANAL)})):
        try:
            out[k] = is_()
        except Exception as e:
            print('videolar: açık video listesi eksik okundu:', type(e).__name__)
            out[k] = set()
    return out


def gizlenen(seriler, acik):
    """Sekmede görünen en eski videodan yeni olduğu halde kanal sayfasında olmayanlar: sonradan liste dışı yapılmış (akışta kalabilir)."""
    hepsi, gorunen = {v['id']: v for v in seriler}, set().union(*acik.values())
    out = set()
    for d in (1, 0):
        t = [v['t'] for v in hepsi.values() if v['id'] in acik[d]]
        if len(t) >= 3:                         # sekme okunamadıysa ya da biçimi değiştiyse kimse düşmez
            out |= {v['id'] for v in hepsi.values() if v['d'] == d and v['t'] > min(t) and v['id'] not in gorunen}
    return out


def yeni_listeler():
    """Kanalda sonradan açılan herkese açık oynatma listeleri: (anahtar, liste, ad). Yalnız "hepsi" görünümünde çıkar."""
    try:
        h = getir(SAYFA + 'playlists')
    except Exception:
        return []
    out, bilinen = [], {s[1] for s in SERILER} | set(EK_LISTE.values())
    for p in h.split('"lockupViewModel":')[1:]:
        c = re.search(r'"contentId":"(PL[\w-]+)"', p)
        t = re.search(r'"lockupMetadataViewModel":\{"title":\{"content":("(?:[^"\\]|\\.)+")', p)
        if c and t and c.group(1) not in bilinen:
            bilinen.add(c.group(1))
            out.append((c.group(1), c.group(1), json.loads(t.group(1))))
    return out


def birlestir(eski, yeni, acik):
    """Eski bölümler + akıştaki yeniler, en yeni üstte. Akışın kapsadığı aralıkta olup akışta olmayan (silinen/gizlenen) düşer."""
    bilinen, akista = {v['id'] for v in eski}, {v['id'] for v in yeni}
    for v in yeni:
        if v['id'] not in bilinen and v['id'] not in acik:
            print('videolar: kanal sayfasında görünmüyor, alınmadı:', v['id'])
    kalan = {v['id']: v for v in yeni if v['id'] in bilinen or v['id'] in acik}
    if len(yeni) >= AKIS_SINIRI - 1:            # akış dolu: ondan eskiler akışta görünmez, saklanır
        en_eski = min(v['t'] for v in yeni)
        kalan.update({v['id']: v for v in eski if v['id'] not in akista and v['t'] < en_eski})
    return sorted(kalan.values(), key=lambda v: v['t'], reverse=True)


def sirali(eski, yeni, kanal, anahtar, acik):
    kalan = {v['id']: v for v in eski}
    kalan.update({v['id']: v for v in yeni + [v for v in kanal if anahtar in v['ad'].lower()] if v['id'] in kalan or v['id'] in acik})
    return sorted(kalan.values(), key=lambda v: v['t'], reverse=True)          # sonradan gizlenen video calis() sonunda gizlenen() ile çıkar


def calis(cikti=None):
    f = Path(cikti or K / 'videolar.json')
    try:
        eski = {s['k']: s for s in json.loads((K / 'videolar.json').read_text(encoding='utf-8'))['seriler']}
    except Exception:
        eski = {}
    sekme, out = acik_videolar(), []
    acik = set().union(*sekme.values())
    liste = SERILER + yeni_listeler()
    liste += [(k, s['liste'], s['ad']) for k, s in eski.items() if k not in {x[0] for x in liste} | set(EK_LISTE.values())]
    for k, pl, ad in liste:
        once = eski.get(k, {}).get('v', [])
        try:
            yeni = akis('playlist_id=' + pl)
            if k in EK_LISTE:
                yeni += [v for v in akis('playlist_id=' + EK_LISTE[k]) if v['id'] not in {x['id'] for x in yeni}]
            if k in SIRALI:
                v = sirali(once, yeni, akis('channel_id=' + KANAL), SIRALI[k], acik)
            else:
                v = birlestir(once, yeni, acik) if yeni or not once else once   # boş gelen akış listeyi silmez
        except Exception as e:
            print(f'videolar: {ad} okunamadı, eskisi kaldı:', type(e).__name__, getattr(e, 'code', ''))
            v = once
        out.append({'k': k, 'ad': ad, 'liste': pl, 'v': v})
    gizli = gizlenen([v for s in out for v in s['v']], sekme)
    if gizli:
        print('videolar: artık herkese açık görünmüyor, çıkarıldı:', *sorted(gizli))
    for s in out:
        s['v'] = [v for v in s['v'] if v['id'] not in gizli]
    out = [s for s in out if s['v']]
    if not out:
        print('videolar: hiçbir seri okunamadı, dosyaya dokunulmadı')
        return
    f.write_text(json.dumps({'seriler': out}, ensure_ascii=False, indent=1), encoding='utf-8')
    print('videolar.json:', ', '.join(f"{s['k']} {len(s['v'])}" for s in out))


if __name__ == '__main__':
    a = sys.argv[1:]
    calis(a[1] if a[:1] == ['--cikti'] else None)
