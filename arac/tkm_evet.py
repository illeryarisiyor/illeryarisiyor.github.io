"""TAŞ-KAĞIT-MAKAS "EVET" sayacı (cihan 18 Ara: "başlığa 100 yazarız, saatte bir güncelleriz"; "100 farklı kişi").
Saatlik "Harita guncelle" işinde, yorum cevabından sonra çalışır (guncelle.yml).

  - Tanıtım videosunun yorumlarında "evet" geçenleri sayar: YouTube (kanal kimliği), Facebook Reel (kullanıcı kimliği),
    Instagram Reel (kullanıcı adı). Platform + kişi + GÜN başına 1 (cihan 21 Ara: farklı günde yazan yeniden sayılır); kanalın/sayfanın kendi yorumu sayılmaz. Toplam tek sayı.
  - YouTube başlığındaki "EVET x/100" kısmını YALNIZ sayı değişince günceller (başlık dışındaki alanlar okunup aynen geri yazılır).
  - 100'e ulaşınca: tkm/EVET-100.txt bayrağı + başlık "EVET 100/100 ✅". İlk turu cihan başlatır (otomatik tur yok).
  - EVET yazana Hamiyet ağzından kısa cevap (isimle hitap yok, link yok). Saatte toplam en fazla 6 cevap: yanit.py'nin bu saat
    yazdığı cevaplar düşülür.
Durum: tkm/evet.json (sayılan kişiler özetlenmiş kimlikle, ad yazılmaz).
Kullanım: python arac/tkm_evet.py [--deneme]"""
import datetime, hashlib, json, os, re, sys, urllib.parse, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import guncelle as G  # noqa: E402
import kota as K  # noqa: E402
import yanit as Y  # noqa: E402

YT_VIDEOLAR = ['oVSYnVLQVAg', '-Y5wL4he1yE']   # 18 Ara uzun tanıtım, 20 Ara kısa tanıtım (toplam tek sayı, kişi 1 kez)
YT_VIDEO = YT_VIDEOLAR[0]
FB_VIDEOLAR = {}   # 21 Ara (cihan): Facebook bırakıldı, okunmuyor/cevaplanmıyor. Eski: 4649917968660537, 1853785672622702
IG_BASLIK = "ilin hamiyet'i yenebilir mi"  # Instagram gönderisi açıklamasının ilk satırı (kat() ile)
HEDEF = 100
from veri import V   # gizli depo (cihan 21 Ara)
D = V / 'tkm'
DURUM = D / 'evet.json'
BAYRAK = D / 'EVET-100.txt'
EVET_RE = re.compile(r'(?<![a-z])eve+t+(?![a-z])')
SAAT_AZAMI = 10000   # cihan 21 Ara: saatlik sinir kaldirildi
# cihan 18 Ara 21:48: cevap yalnız paylaşım 24 saatten yeniyken; SAYIM her zaman sürer
CEVAP = [
    "Kaydını aldım evladım, 100 kişi olunca başlıyoruz! 🔔",
    "Evetini yazdım evladım! Yüz kişi olunca iller yarışmaya başlıyor, zili açmayı unutma 🔔",
    "Aldım evladım, sayaç bir arttı! Yüz kişiyi bulunca elimi açıyorum 🔔",
    "Sayıldın evladım! Yüz kişi olalım, sonra bakalım hangi il beni yenecek 🔔",
]


def gun(z):
    """API zamanini (UTC, Z/+0000) TSI gunune cevirir: 'YYYY-MM-DD'."""
    z = z.replace('Z', '+00:00')
    if z[-5] in '+-' and z[-3] != ':':
        z = z[:-2] + ':' + z[-2:]
    return datetime.datetime.fromisoformat(z).astimezone(G.TZ).strftime('%Y-%m-%d')


def h(s):
    return hashlib.sha256(s.encode()).hexdigest()[:16]


def evet_mi(metin):
    return bool(EVET_RE.search(G.kat(metin or '')))


def sec(cid):
    return CEVAP[int(hashlib.sha256(cid.encode()).hexdigest(), 16) % len(CEVAP)]


def bu_saat_yanit():
    """yanit.py'nin son 50 dakikada yazdığı cevap sayısı (saatte 6 sınırı ortak)."""
    try:
        sinir = (datetime.datetime.now(G.TZ) - datetime.timedelta(minutes=50)).strftime('%Y-%m-%dT%H:%M:%S')
        return sum(1 for r in G.oku(Y.LOG) if r.get('zaman', '') >= sinir)
    except Exception:
        return 0


def yt_yorumlar(tok):
    out = []
    for vid in YT_VIDEOLAR:
        pt = None
        for _ in range(20):
            try:
                r = Y.yt(tok, 'commentThreads', part='snippet,replies', videoId=vid, maxResults=100, textFormat='plainText',
                         **({'pageToken': pt} if pt else {}))
            except Exception as e:   # planlı/özel videoda yorum okunamaz (403)
                print('tkm', vid, 'yorumlar okunamadı:', str(e)[:80]); break
            out += r.get('items', [])
            pt = r.get('nextPageToken')
            if not pt:
                break
    return out


def graph(tok, yol, veri=None, **p):
    p['access_token'] = tok
    req = urllib.request.Request('https://graph.facebook.com/v22.0/' + yol + '?' + urllib.parse.urlencode(p),
                                 data=urllib.parse.urlencode(veri).encode() if veri else None)
    return json.loads(urllib.request.urlopen(req, timeout=60).read())


def calis(deneme=False):
    D.mkdir(exist_ok=True)
    d = json.loads(DURUM.read_text(encoding='utf-8')) if DURUM.exists() else {'kisiler': {}, 'cevaplanan': [], 'baslik_sayi': 0}
    kisiler, cevaplanan = d['kisiler'], set(d.get('cevaplanan', []))
    # cihan 21 Ara: kisi + GUN basina 1 EVET. Eski (gunsuz) kayitlar atilir, yorumlardan gunlu olarak yeniden kurulur.
    kisiler = {k: v for k, v in kisiler.items() if k.count(':') == 2}
    simdi = datetime.datetime.now(G.TZ).strftime('%Y-%m-%dT%H:%M:%S')
    hak = max(0, SAAT_AZAMI - bu_saat_yanit())
    adaylar = []   # (platform, yorum_id, cevap_fn)
    tok = Y.token()
    # ---- YouTube
    if tok:
        try:
            for th in yt_yorumlar(tok):
                sn = th['snippet']['topLevelComment']['snippet']
                if Y.kendi_mi(sn) or not evet_mi(sn.get('textOriginal') or sn.get('textDisplay')):
                    continue
                kim = (sn.get('authorChannelId') or {}).get('value') or G.ozet(sn.get('authorDisplayName') or '')
                k = 'yt:' + h(kim) + ':' + gun(sn['publishedAt'])
                kisiler.setdefault(k, {'p': 'youtube', 'z': sn['publishedAt'][:19]})
                cid = th['id']
                bizim = any((c['snippet'].get('authorChannelId') or {}).get('value') == G.KANAL
                            for c in (th.get('replies') or {}).get('comments', []))
                # YouTube EVET cevabı yanit.py'de (en yeni önce, ortak saatte 6); burada yalnız sayım
        except Exception as e:
            print('tkm youtube okunamadı:', str(e)[:200])
    else:
        print('tkm: YT kimliği yok')
    # ---- Facebook + Instagram (aynı sayfa anahtarı)
    ftok, igid = os.environ.get('FB_TOKEN') or os.environ.get('IG_TOKEN'), os.environ.get('IG_ID')
    if ftok:
        try:
            sayfa = graph(ftok, 'me', fields='id')['id']
            for fbv, fbz in FB_VIDEOLAR.items():
              for c in graph(ftok, f'{fbv}/comments', filter='toplevel', limit=100,
                             fields='id,message,created_time,from{id},comments{from{id}}').get('data', []):
                fr = (c.get('from') or {}).get('id')
                if not fr or fr == sayfa or not evet_mi(c.get('message')):
                    continue
                kisiler.setdefault('fb:' + h(fr) + ':' + gun(c.get('created_time') or simdi + '+03:00'), {'p': 'facebook', 'z': simdi})['g'] = simdi[:10]   # g: yorum en son bu gun goruldu
                if not any((x.get('from') or {}).get('id') == sayfa for x in (c.get('comments') or {}).get('data', [])) and c['id'] not in cevaplanan:
                    adaylar.append(('fb', c['id'], lambda cid=c['id']: graph(ftok, f'{cid}/comments', {'message': sec(cid)}), fbz))
        except Exception as e:
            print('tkm facebook okunamadı:', str(e)[:200])
        if igid:
            try:
                kendi = (graph(ftok, igid, fields='username').get('username') or '').lower()
                for m in graph(ftok, f'{igid}/media', fields='id,caption,timestamp', limit=30).get('data', []):
                    if not G.kat((m.get('caption') or '').split('\n')[0]).startswith(G.kat(IG_BASLIK)):
                        continue
                    for c in G.ig_tumu(lambda yol, **p: graph(ftok, yol, **p), f"{m['id']}/comments", fields='id,text,username,timestamp,replies{username}', limit=100):
                        ad = (c.get('username') or '').lower()
                        if not ad or ad == kendi or not evet_mi(c.get('text')):
                            continue
                        kisiler.setdefault('ig:' + h(ad) + ':' + gun(c.get('timestamp') or simdi + '+03:00'), {'p': 'instagram', 'z': simdi})['g'] = simdi[:10]
                        if not any((r.get('username') or '').lower() == kendi for r in (c.get('replies') or {}).get('data', [])) and c['id'] not in cevaplanan:
                            adaylar.append(('ig', c['id'], lambda cid=c['id']: graph(ftok, f'{cid}/replies', {'message': sec(cid)}),
                                            datetime.datetime.strptime(m['timestamp'][:19], '%Y-%m-%dT%H:%M:%S').replace(tzinfo=datetime.timezone.utc).isoformat()))
            except Exception as e:
                print('tkm instagram okunamadı:', str(e)[:200])
    sayi = len(kisiler)
    # ---- cevaplar (saatte toplam 6)
    yazilan = 0
    taze = lambda z: datetime.datetime.now(G.TZ) - datetime.datetime.fromisoformat(z) < datetime.timedelta(hours=24)
    adaylar = [x[:3] for x in adaylar if taze(x[3])]
    for p, cid, fn in adaylar[:hak]:
        if deneme:
            print(f'[DENEME] {p} {cid} -> {sec(cid)}')
        else:
            try:
                fn(); cevaplanan.add(cid); yazilan += 1
            except Exception as e:
                print('tkm cevap hatası', p, str(e)[:150])
    # ---- başlık (yalnız sayı değişince)
    gos = min(sayi, HEDEF)
    bs = d.get('basliklar') or {YT_VIDEOLAR[0]: d.get('baslik_sayi')}
    for vid_ in (YT_VIDEOLAR if tok else []):
        if gos == bs.get(vid_) or not K.yazabilir(50):
            continue
        try:
            v = Y.yt(tok, 'videos', part='snippet', id=vid_).get('items', [])
            if v:
                sn = v[0]['snippet']
                yeni = re.sub(r'EVET \d+/100( ✅)?', f'EVET {gos}/100' + (' ✅' if gos >= HEDEF else ''), sn['title'])
                if yeni != sn['title']:
                    if deneme:
                        print('[DENEME] başlık ->', yeni)
                    else:
                        govde = {'id': vid_, 'snippet': {k: sn[k] for k in ('title', 'description', 'tags', 'categoryId',
                                                                             'defaultLanguage', 'defaultAudioLanguage') if k in sn}}
                        govde['snippet']['title'] = yeni
                        K.ekle(50)
                        urllib.request.urlopen(urllib.request.Request('https://www.googleapis.com/youtube/v3/videos?part=snippet',
                            data=json.dumps(govde).encode(), method='PUT', headers={'Authorization': 'Bearer ' + tok, 'Content-Type': 'application/json'}), timeout=30).read()
                        print('tkm başlık:', yeni)
                if not deneme:
                    bs[vid_] = gos; d['basliklar'] = bs; d['baslik_sayi'] = gos
        except Exception as e:
            print('tkm başlık güncellenemedi:', str(e)[:200])
    if sayi >= HEDEF and not BAYRAK.exists() and not deneme:
        BAYRAK.write_text(f'{simdi} EVET {sayi}/100 - 100 FARKLI KİŞİ TAMAM. İlk turu cihan başlatır.\n', encoding='utf-8')
        print('tkm: 100 EVET TAMAM! bayrak yazıldı')
    if not deneme:
        d.update(kisiler=kisiler, cevaplanan=sorted(cevaplanan), sayi=sayi, guncellendi=simdi)
        DURUM.write_text(json.dumps(d, ensure_ascii=False, indent=0), encoding='utf-8')
    per = {}
    for x in kisiler.values():
        per[x['p']] = per.get(x['p'], 0) + 1
    print(f'tkm EVET: {sayi}/100 farklı kişi {per} | {yazilan} cevap {"(deneme)" if deneme else ""} (hak {hak})')


if __name__ == '__main__':
    calis('--deneme' in sys.argv)
    K.yaz()
