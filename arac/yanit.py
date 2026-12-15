"""Hamiyet Teyze otomatik yorum cevabı (GitHub Actions, saatte bir). cihan, 15 Ara.

Sadece EMİN olunan yorumlara cevap verir, gerisini atlar (elle cevaplanır):
  - İl yorumu: kısa (<= 90 harf), soru değil, 1-2 il adı geçiyor  -> "<il> için oyun sayıldı" tarzı
  - Efsane 11 videosu: geçerli numara/aday adı ve sandık açık      -> "<aday> için oyun sandığa girdi" tarzı
Atlananlar: kanalın kendi yorumu, kanalın zaten cevap verdiği yorum, 48 saatten eski yorum, küfür/argo/siyaset geçen yorum,
uzun ya da soru içeren yorum. Cevaplar sabit, önceden denetlenmiş cümlelerden seçilir; yazanın adı ve sözü cevaba yazılmaz.
Kota: comments.insert 50 birim; çalıştırma başına en fazla AZAMI cevap.

Kullanım: python arac/yanit.py [--deneme]   (--deneme: göndermez, ne yazacağını gösterir)
Kimlik: YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN ortam değişkenleri ya da YT_TOKEN_DOSYA (token.json yolu).
"""
import csv, datetime, hashlib, json, os, re, sys, urllib.parse, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import guncelle as G  # noqa: E402
import efsane11 as E  # noqa: E402

KANAL = G.KANAL
TZ = G.TZ
AZAMI = 6
SURE_SAAT = 48
LOG = G.O / 'yanit-log.csv'

# Bunlar yorumda geçerse cevap verilmez (elle bakılır). KOK: kelime başı eşleşir; TAM: yalnız tam kelime.
KOK = ['siktir', 'orospu', 'yavsak', 'gerizekal', 'salak', 'aptal', 'serefsiz', 'kasar', 'ibne', 'pezevenk', 'kahpe',
       'dangalak', 'hayvan', 'kopek', 'kufur', 'erdogan', 'kilicdaroglu', 'imamoglu', 'bahceli', 'teror', 'secim',
       'hukumet', 'muhalefet', 'ermeni', 'suriyeli', 'deprem', 'sehit', 'cenaze', 'irkci', 'nefret', 'para kazan',
       'http', 'www', 'telegram', 'whatsapp', 'dem parti', 'iyi parti']
TAM = ['amk', 'aq', 'amq', 'mk', 'sik', 'sikim', 'pic', 'got', 'oc', 'lan', 'ulan', 'mal', 'bok', 'akp', 'chp', 'mhp', 'hdp',
       'pkk', 'kurt', 'olum', 'kaza', 'spam']
YASAK_RE = re.compile(r'(?<![a-z])(?:' + '|'.join(map(re.escape, KOK)) + r')|(?<![a-z])(?:' + '|'.join(map(re.escape, TAM)) + r')(?![a-z])')

IL_CUMLE = [
    "{il} için oyun sayıldı evladım, eline sağlık! 🧡 Harita birkaç saat içinde güncellenir.",
    "Aldım oyunu, {il} bir adım daha öne çıktı! 💪 Haritaya bakmayı unutma: illeryarisiyor.github.io",
    "{il} sevdalısı gelmiş, hoş geldin! 🌸 Oyun sayıldı, yarın yine yaz ki {il} zirveye yürüsün.",
    "Ne güzel, {il} yine sahada! Oyunu deftere yazdım evladım. 🗺️",
    "Hamiyet Teyzen {il} için oyunu not etti! ✍️ Her gün yazarsan her gün bir oy daha.",
    "{il} için bir oy daha! Sağ olasın evladım, haritada yerini görürsün. 😊",
    "Oyun geldi, {il} sevindi! 🎉 Haritada adını görmek için: illeryarisiyor.github.io",
    "Gözüm aydın, {il} desteği tamam! 💛 Arkadaşlarına da söyle, {il} öne geçsin.",
    "Bak sen, {il} yine iş başında! 🙌 Oyun sayıldı evladım, yarın da bekliyorum.",
    "{il} için gelen oya bayıldım! 🌷 Haritada nasıl renklendiğini birlikte göreceğiz.",
]
IKI_IL_CUMLE = [
    "{il} ve {il2} için oylarını aldım evladım! 🧡 İkisi de haritada yerini bulacak.",
    "Hem {il} hem {il2}, gönlün geniş maşallah! 😊 İkisine de oyun sayıldı.",
    "{il} ile {il2} desteği deftere yazıldı! ✍️ Harita birkaç saat içinde güncellenir.",
]
EFS_CUMLE = [
    "{no} numara, {ad}! 🗳️ Oyun sandığa girdi evladım. Cumartesi sandık açılınca adın videoda!",
    "Aldım oyunu: {ad} için sandığa bir oy! ⚽ {kapanis} kadar arkadaşlarını da çağır.",
    "{ad} diyorsun ha, güzel seçim! 😊 Oyun sayıldı, cumartesi sonuçları birlikte göreceğiz.",
    "Sandığa attım evladım: {no} numara {ad}! Canlı sonuçlar: illeryarisiyor.github.io/efsane11.html",
    "Oyun kayda geçti! {ad} için bir oy daha. 🧡 Cumartesi sandık açılınca adını videoda arayacağım.",
    "{ad} sandığına bir oy düştü! ⚽ Bakalım {mevki} kim olacak, cumartesi hep birlikte göreceğiz.",
]
EFS_TEKRAR = [
    "İlk oyun {ad} için sayıldı evladım 😊 Kural böyle: bir kişi, bir oy. Arkadaşlarını çağırmayı unutma!",
    "Senin oyun zaten sandıkta: {ad}! ⚽ Her hafta bir oy hakkın var evladım.",
]
ABONE = [" Abone olmayı da unutma evladım! 🔔", " Bildirimleri açarsan yeni bölümleri kaçırmazsın! 🔔", ""]


def sec(liste, cid, tuz=''):
    return liste[int(hashlib.sha256((cid + tuz).encode()).hexdigest(), 16) % len(liste)]


# ---------------- YouTube ----------------
def token():
    cid, sec_, ref = os.environ.get('YT_CLIENT_ID'), os.environ.get('YT_CLIENT_SECRET'), os.environ.get('YT_REFRESH_TOKEN')
    if not ref and os.environ.get('YT_TOKEN_DOSYA'):
        t = json.loads(Path(os.environ['YT_TOKEN_DOSYA']).read_text(encoding='utf-8'))
        cid, sec_, ref = t['client_id'], t['client_secret'], t['refresh_token']
    if not ref:
        return None
    d = urllib.parse.urlencode({'client_id': cid, 'client_secret': sec_, 'refresh_token': ref, 'grant_type': 'refresh_token'}).encode()
    return json.loads(urllib.request.urlopen('https://oauth2.googleapis.com/token', d, timeout=30).read())['access_token']


def yt(tok, yol, govde=None, **p):
    url = f'https://www.googleapis.com/youtube/v3/{yol}?' + urllib.parse.urlencode(p)
    req = urllib.request.Request(url, data=json.dumps(govde).encode() if govde else None,
                                 headers={'Authorization': 'Bearer ' + tok, 'Content-Type': 'application/json'})
    return json.loads(urllib.request.urlopen(req, timeout=30).read())


def zaman(s):
    return datetime.datetime.fromisoformat(s.replace('Z', '+00:00')).astimezone(TZ)


# ---------------- karar ----------------
def temiz_mi(metin):
    return not YASAK_RE.search(' ' + G.kat(metin) + ' ')


def il_cevabi(metin, cid):
    if len(metin) > 90 or '?' in metin:
        return None
    iller = G.iller_bul(metin)
    if len(iller) == 1:
        c = sec(IL_CUMLE, cid).format(il=iller[0])
    elif len(iller) == 2:
        c = sec(IKI_IL_CUMLE, cid).format(il=iller[0], il2=iller[1])
    else:
        return None
    return c + sec(ABONE, cid, 'a')


def efsane_cevabi(metin, cid, kisi, t, ham):
    if '?' in metin and len(metin) > 40:
        return None
    a = E.ayar()
    h = E.hafta_bul(a, t.strftime('%Y-%m-%dT%H:%M:%S'))
    if not h:
        return None
    no = E.oy_coz(metin, h.get('adaylar', []))
    if not no:
        return None
    onceki = sorted((r for r in ham if r['kisi'] == kisi and str(r['hafta']) == str(h['hafta'])), key=lambda r: r['zaman'])
    if onceki and onceki[0]['cid'] != cid:
        ilk = int(onceki[0]['no'])
        return sec(EFS_TEKRAR, cid).format(ad=h['adaylar'][ilk - 1])
    kp = datetime.datetime.fromisoformat(h['kapanis'])
    gun = ['Pazartesi', 'Salı', 'Çarşamba', 'Perşembe', 'Cuma', 'Cumartesi', 'Pazar'][kp.weekday()]
    return sec(EFS_CUMLE, cid).format(no=no, ad=h['adaylar'][no - 1], mevki=h['mevki'].lower(), kapanis=f'{gun} gece 24:00\'e')


def calis(deneme=False):
    tok = token()
    if not tok:
        print('YT kimliği yok (YT_REFRESH_TOKEN gizli anahtarı eklenmemiş): cevap verilmedi')
        return
    simdi = datetime.datetime.now(TZ)
    esik = simdi - datetime.timedelta(hours=SURE_SAAT)
    threads, pt = [], None
    for _ in range(3):  # en yeni 300 yorum dizisi
        r = yt(tok, 'commentThreads', part='snippet,replies', allThreadsRelatedToChannelId=KANAL, maxResults=100,
               order='time', textFormat='plainText', **({'pageToken': pt} if pt else {}))
        threads += r.get('items', [])
        pt = r.get('nextPageToken')
        if not pt or (threads and zaman(threads[-1]['snippet']['topLevelComment']['snippet']['publishedAt']) < esik):
            break
    vids = sorted({th['snippet'].get('videoId') for th in threads if th['snippet'].get('videoId')})
    baslik = {}
    for i in range(0, len(vids), 50):
        for v in yt(tok, 'videos', part='snippet', id=','.join(vids[i:i + 50])).get('items', []):
            baslik[v['id']] = v['snippet']['title']
    ham = E.oku()
    yapilan, atlanan = [], 0
    for th in sorted(threads, key=lambda x: x['snippet']['topLevelComment']['snippet']['publishedAt']):
        if len(yapilan) >= AZAMI:
            break
        ust = th['snippet']['topLevelComment']
        sn = ust['snippet']
        t = zaman(sn['publishedAt'])
        if t < esik or (sn.get('authorChannelId') or {}).get('value') == KANAL:
            continue
        cevaplar = (th.get('replies') or {}).get('comments', [])
        if any((c['snippet'].get('authorChannelId') or {}).get('value') == KANAL for c in cevaplar):
            continue
        if th['snippet'].get('totalReplyCount', 0) > len(cevaplar):
            continue  # uzun dizi: elle bakılır
        metin = sn.get('textOriginal') or sn.get('textDisplay') or ''
        if not temiz_mi(metin):
            atlanan += 1
            continue
        vid = th['snippet'].get('videoId', '')
        kisi = G.ozet((sn.get('authorDisplayName') or '').strip())
        if E.efsane_mi(baslik.get(vid, '')):
            cevap, tur = efsane_cevabi(metin, ust['id'], kisi, t, ham), 'efsane11'
        else:
            cevap, tur = il_cevabi(metin, ust['id']), 'il'
        if not cevap:
            atlanan += 1
            continue
        if deneme:
            print(f'[DENEME] {tur} | {vid} | yorum: {metin[:60]!r}\n          -> {cevap}')
        else:
            yt(tok, 'comments', govde={'snippet': {'parentId': th['id'], 'textOriginal': cevap}}, part='snippet')
        yapilan.append({'zaman': simdi.strftime('%Y-%m-%dT%H:%M:%S'), 'cid': ust['id'], 'video': vid, 'tur': tur})
    if yapilan and not deneme:
        yeni = not LOG.exists()
        with open(LOG, 'a', encoding='utf-8', newline='') as f:
            w = csv.DictWriter(f, fieldnames=['zaman', 'cid', 'video', 'tur'])
            if yeni:
                w.writeheader()
            w.writerows(yapilan)
    print(f'yanıt: {len(threads)} yorum dizisi okundu, {len(yapilan)} cevap {"(deneme, gönderilmedi)" if deneme else "gönderildi"}, '
          f'{atlanan} yorum elle bakılmak üzere atlandı')


if __name__ == '__main__':
    calis('--deneme' in sys.argv)
