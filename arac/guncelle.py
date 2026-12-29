"""İl Yarışı Haritası - ortak güncelleme betiği (GitHub Actions ve kanalın bilgisayarı aynı kodu çalıştırır).

Oy kuralı (sahibin kararı, 13 Ara): oy = katkı. Kişi başına, il başına, platform başına GÜNDE 1 oy; ertesi gün yeniden yazan ilin
oyunu yine artırır. Ad listelerinde herkes bir kez görünür. 13 Ara öncesi günler eski kuralla (toplamda 1 oy) sabit kalır:
o günlerin sayıları yayınlanmış videolarda var.

Oy kaynakları:
  oylar/pc.csv      : bilgisayardaki yorum turunun kayıtları; kişi adı YERİNE özet (sha256) tutulur
  oylar/yt-api.csv  : GitHub'ın YouTube Data API ile okuduğu yorumlar (--yt-cek); kişi adı yerine özet
  oylar/adlar.json  : sitede gösterilen herkese açık adlar (il -> [{ad, p, link}]), gizlenecekler hariç
Kayıtlar özet üzerinden birleştirilir (aynı platform+il+kişi+gün tek oy, en erken zaman geçerli).

Kullanım:  python arac/guncelle.py [--yt-cek]      (YT_API_KEY ortam değişkeni --yt-cek için gerekir)
Çıktı: data.json, oylar/sampiyonlar.csv
"""
import csv, datetime, hashlib, json, os, re, sys, time, unicodedata, urllib.error, urllib.parse, urllib.request
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # başka klasörden yüklense de (bulusuyor, kutu) efsane11 bulunsun
import ad_degisen  # noqa: E402
import efsane11  # noqa: E402
import ek_oyun  # noqa: E402  gizli depodaki ek oyun (yoksa etkisiz)
import kota  # noqa: E402  YouTube kota sayacı (izleme)  Efsane 11 sandığı: ayrı sayım (arac/efsane11.py)

K = Path(__file__).resolve().parent.parent          # site kökü
from veri import V   # ham kayıtlar gizli depoda (cihan 21 Ara)
O = V / 'oylar'
TZ = datetime.timezone(datetime.timedelta(hours=3))
KANAL = 'UChQdKHcoI7gbrTQy7-_eVIg'                   # İller Yarışıyor
ONDE_KIM_LISTE = 'https://www.youtube.com/playlist?list=PLaufU5RMLHW4'
SERI_ADLARI = ['İller Yarışıyor', 'İller Kapışıyor', 'Önde Kim?', 'İl Sesi', 'Şive Düellosu', 'İller Divanı', 'Altın Kutu']
AYLAR = ['Ocak', 'Şubat', 'Mart', 'Nisan', 'Mayıs', 'Haziran', 'Temmuz', 'Ağustos', 'Eylül', 'Ekim', 'Kasım', 'Aralık']
ABONE = " Abone olmayı da unutma evladım! 🔔"
ILLER = ['Adana', 'Adıyaman', 'Afyonkarahisar', 'Ağrı', 'Amasya', 'Ankara', 'Antalya', 'Artvin', 'Aydın', 'Balıkesir',
         'Bilecik', 'Bingöl', 'Bitlis', 'Bolu', 'Burdur', 'Bursa', 'Çanakkale', 'Çankırı', 'Çorum', 'Denizli',
         'Diyarbakır', 'Edirne', 'Elazığ', 'Erzincan', 'Erzurum', 'Eskişehir', 'Gaziantep', 'Giresun', 'Gümüşhane', 'Hakkari',
         'Hatay', 'Isparta', 'Mersin', 'İstanbul', 'İzmir', 'Kars', 'Kastamonu', 'Kayseri', 'Kırklareli', 'Kırşehir',
         'Kocaeli', 'Konya', 'Kütahya', 'Malatya', 'Manisa', 'Kahramanmaraş', 'Mardin', 'Muğla', 'Muş', 'Nevşehir',
         'Niğde', 'Ordu', 'Rize', 'Sakarya', 'Samsun', 'Siirt', 'Sinop', 'Sivas', 'Tekirdağ', 'Tokat',
         'Trabzon', 'Tunceli', 'Şanlıurfa', 'Uşak', 'Van', 'Yozgat', 'Zonguldak', 'Aksaray', 'Bayburt', 'Karaman',
         'Kırıkkale', 'Batman', 'Şırnak', 'Bartın', 'Ardahan', 'Iğdır', 'Yalova', 'Karabük', 'Kilis', 'Osmaniye', 'Düzce']
TAKMA = {'afyon': 'Afyonkarahisar', 'antep': 'Gaziantep', 'urfa': 'Şanlıurfa', 'maras': 'Kahramanmaraş',
         'gonya': 'Konya', 'icel': 'Mersin', 'dersim': 'Tunceli', 'izmit': 'Kocaeli', 'adapazari': 'Sakarya', 'hakkari': 'Hakkari'}
EKLER = r"(?:'?(?:li|lı|lu|lü|liyim|lıyım|luyum|lüyüm|liyiz|lıyız|luyuz|lüyüz|lilar|lılar|lular|lüler|liler|dan|den|tan|ten|"\
        r"da|de|ta|te|a|e|ya|ye|ı|i|u|ü|yı|yi|yu|yü|ın|in|un|ün|nın|nin|nun|nün|im|ım|um|üm|imiz|ımız|umuz|ümüz|cim|cım|cığım|ciğim))?"
ALAN = ['platform', 'il', 'kisi', 'zaman']  # kisi = ozet(ad)


KIRIL = str.maketrans({'а': 'a', 'б': 'b', 'в': 'v', 'г': 'g', 'д': 'd', 'е': 'e', 'ё': 'e', 'ж': 'j', 'з': 'z', 'и': 'i',
                       'й': 'y', 'к': 'k', 'л': 'l', 'м': 'm', 'н': 'n', 'о': 'o', 'п': 'p', 'р': 'r', 'с': 's', 'т': 't',
                       'у': 'u', 'ф': 'f', 'х': 'h', 'ц': 'ts', 'ч': 'c', 'ш': 's', 'щ': 's', 'ы': 'i', 'э': 'e', 'ю': 'yu',
                       'я': 'ya', 'ь': '', 'ъ': ''})   # cihan 21 Ara: 'Измир' -> izmir
KIRIL_RE = re.compile('[\u0400-\u04ff]')
TKM_KELIME = {'tas', 'kagit', 'kagt', 'makas', 'evet'}   # tahmin edilmez (cihan 21 Ara: 'Makas' Maraş sayılıyordu)


def kat(s):
    """Türkçe küçük harf + aksan kaldırma ('İzmir' -> 'izmir', 'Bingöl' -> 'bingol')."""
    s = unicodedata.normalize('NFKC', s)   # süslü harfler (kalın, el yazısı, geniş): düz harfe
    s = s.replace('İ', 'i').replace('I', 'ı').lower().translate(KIRIL)
    s = s.translate(str.maketrans('çğıöşüâîû', 'cgiosuaiu'))
    return unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode()


def tekle(s):
    """Art arda tekrarlanan harfleri teke indirir ('Mardinnnn' -> 'mardin', 'Hakkari' -> 'hakari')."""
    return re.sub(r'([a-z])\1+', r'\1', s)


ADLAR = {tekle(kat(il)): il for il in ILLER}
ADLAR.update({tekle(k): v for k, v in TAKMA.items()})
EKLER_K = kat(EKLER)
IL_RE = re.compile(r"(?<![a-z0-9])(" + '|'.join(sorted(map(re.escape, ADLAR), key=len, reverse=True)) + r")" + EKLER_K + r"(?![a-z0-9])")


# 'Siirt56', '42konya': ada bitişik yazılan plaka/sayı ayrılır (27 Ara); 3+ haneli sayı kullanıcı adı olabilir, ayrılmaz
_AD = '|'.join(sorted(map(re.escape, ADLAR), key=len, reverse=True))
PLAKA_BITISIK = re.compile(rf"(?<![a-z0-9@._])({_AD}|\d\d)(\d\d|{_AD})(?![a-z0-9._])")

ETIKET_RE = re.compile(r'^([\s\u200b-\u200f\u2060\ufeff]*@[iıİI]llerYar[iıİI]s[iıİI]yor(?:\.ai)?)([^\W\d_]+)(?!\w)', re.I)

def etiket_ayir(metin):
    """Kanal etiketine boşluksuz yazılan ilin önüne boşluk koyar: '@illeryarisiyorTekirdağ' -> '@illeryarisiyor Tekirdağ' (cihan 26 Ara).
    Yalnız etikete yapışık ilk kelimenin tamamı il adıysa; başka kelimenin içi ('vandal'), ekli yazım ve başka @adlar il sayılmaz."""
    m = ETIKET_RE.match(metin or '')
    return m[1] + ' ' + metin[m.start(2):] if m and tekle(kat(m[2])) in ADLAR else metin

# 29 Ara (cihan): ilini reddeden söz oy değildir: 'Konya değil', 'Konya oyum sayılmaz', 'Konya'dan bıktım', 'Van umurumda değil'.
# Yalnız ilin hemen ardından gelen açık söz rettir; reddedilen il yorumun başka yerinde geçse de sayılmaz. Soru ('Konya değil mi') ve 'oyum yok/sayılmadı' ret değildir.
RET = r"(?:degil|biktim|umurum(?:da)?|istemiyorum|istemem|sevmiyorum|sevmem|nefret ediyorum|oy (?:vermem|vermiyorum)|oyum (?:asla )?(?:sayilmaz|olamaz|degil))"
RET_RE = re.compile(r"(?<!sadece )(?<!yalniz )" + IL_RE.pattern + r"[ ,.:;!-]*" + RET + r"(?![a-z])(?! *m[iu](?![a-z]))")


def _il_metni(metin):
    return PLAKA_BITISIK.sub(r'\1 \2', tekle(kat(metin or '')))


def reddedilen(metin):
    """Yorumda açıkça reddedilen iller (küme)."""
    return {ADLAR[m.group(1)] for m in RET_RE.finditer(_il_metni(metin))}


def iller_bul(metin):
    return sorted({ADLAR[m.group(1)] for m in IL_RE.finditer(_il_metni(metin))} - reddedilen(metin))


def _mesafe(a, b):
    d = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        o, d[0] = d[0], i
        for j, cb in enumerate(b, 1):
            o, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, o + (ca != cb))
    return d[-1]


def il_tahmin(metin):
    """Yazımı bozuk TEK il (cihan 16 Ara: 'çıkarım yapabilirsin, düzeltip kabul edelim'): 'anasya'->Amasya, 'TEKİRDğğğ'/'tekir dağğğ'
    ->Tekirdağ. Güvenli olsun diye: yorum en fazla 2 kelime, birleşik hali >= 5 harf, en yakın il TEK ve 1 harf farklı
    (8+ harfte 2), il bir eksiyle başlıyorsa ek atılır. Kısa iller (Van, Muş, Kars...) ve sıradan kelimeler tahmin edilmez."""
    k = [x for x in re.sub(r'[^a-z ]', '', kat(metin)).split() if x not in TKM_KELIME]   # 'makas' -> Maraş sanılmasın
    if not 1 <= len(k) <= 2:
        return None
    w = tekle(''.join(k))
    if len(w) < 4:   # cihan 21 Ara: 'toka' -> Tokat (4 harf: yalnız 1 harf eksik/fazla, 5+ harfli il)
        return None
    skor = sorted((_mesafe(w, ad), il) for ad, il in ADLAR.items() if len(ad) >= 5)
    sinir = 2 if len(w) >= 8 else 1
    if skor and skor[0][0] <= sinir and (len(skor) == 1 or skor[1][0] > skor[0][0]):
        return skor[0][1]
    return None


def il_adaylar(metin):
    """Bozuk yazımda iki ile eşit yakınsa (sayılmaz) o iki il; yoksa [] (cihan 21 Ara: belirsizse sor)."""
    k = [x for x in re.sub(r'[^a-z ]', '', kat(metin)).split() if x not in TKM_KELIME]
    if not 1 <= len(k) <= 2:
        return []
    w = tekle(''.join(k))
    if len(w) < 4:
        return []
    skor = sorted({(_mesafe(w, ad), il) for ad, il in ADLAR.items() if len(ad) >= 5})
    sinir = 2 if len(w) >= 8 else 1
    if len(skor) >= 2 and skor[0][0] <= sinir and skor[1][0] == skor[0][0] and skor[0][1] != skor[1][1]:
        return [skor[0][1], skor[1][1]]
    return []


def iller_bul_esnek(metin):
    """(iller, tahmin_mi): önce kesin eşleşme, yoksa tek il tahmini."""
    metin = etiket_ayir(metin)
    b = iller_bul(metin)
    if b:
        return b, bool(KIRIL_RE.search(metin or '')) and len(b) == 1   # Kiril yazım: 'şunu mu demek istedin' cevabı
    t = None if reddedilen(metin) else il_tahmin(metin)
    return ([t], True) if t else ([], False)


def oku(f):
    return [r for r in csv.DictReader(open(f, encoding='utf-8-sig'))] if f.exists() else []


def yaz(f, rows):
    f.parent.mkdir(exist_ok=True)
    with open(f, 'w', encoding='utf-8', newline='') as h:
        w = csv.DictWriter(h, fieldnames=ALAN)
        w.writeheader()
        w.writerows({k: r.get(k, '') for k in ALAN} for r in rows)


# ---------------- YouTube Data API ----------------
def api(yol, **p):
    kota.ekle(1)   # okuma: 1 birim
    p['key'] = os.environ['YT_API_KEY']
    with urllib.request.urlopen(f'https://www.googleapis.com/youtube/v3/{yol}?' + urllib.parse.urlencode(p), timeout=30) as r:
        return json.loads(r.read().decode())


class YorumKapali(Exception):
    """Videonun yorumları kapalı ya da video kaldırılmış: okunacak bir şey yok."""


class KotaBitti(Exception):
    """Kota/hız sınırı kısa aralarla denenince de geçmedi: bu turda YouTube'a daha fazla istek atılmaz."""


def api_dene(yol, **p):
    """api(); kota, sunucu ve ağ hatasında kısa arayla 2 kez daha dener (26 Ara 19:07: reddedilen istek 14 sn sonra geçti)."""
    for bekle in (5, 15, None):
        try:
            return api(yol, **p)
        except Exception as e:
            neden, kod = '', getattr(e, 'code', 0)
            if isinstance(e, urllib.error.HTTPError):
                try:
                    neden = json.loads(e.read())['error']['errors'][0]['reason']
                except Exception:
                    pass
            if kod == 404 or neden == 'commentsDisabled':
                raise YorumKapali(f'HTTP {kod} {neden}'.strip()) from None
            kota_mi = kod == 429 or neden in ('quotaExceeded', 'dailyLimitExceeded', 'rateLimitExceeded', 'userRateLimitExceeded')
            if kod and kod < 500 and not kota_mi:
                raise RuntimeError(f'HTTP {kod} {neden}'.strip()) from None       # yeniden denemek işe yaramaz
            if bekle is None:
                if kota_mi:
                    raise KotaBitti(f'HTTP {kod} {neden}'.strip()) from None
                raise RuntimeError(f'{type(e).__name__} {kod or ""}'.strip()) from None
            time.sleep(bekle)


def tam_tarama_mi(cp, simdi):
    """Bu turda tam tarama yapılacak mı; yapılacaksa denemeyi okumadan ÖNCE yazar (yarıda ölen tarama da sayılsın).
    Gece 00:xx'te (ya da son yoksa); tamamlanamadıysa sonraki turlar yeniden dener: 11:00'den önce en çok 2, günde en çok 3 (kota 11:00'de yenilenir)."""
    if os.environ.get('YT_TAM') == '1':
        return True
    bugun = f'{simdi:%Y-%m-%d}'
    d = cp.get('tam_deneme') or {}
    n = d.get('n', 0) if d.get('gun') == bugun else 0
    yarim_kaldi = n > 0 and cp.get('tam_gun') != bugun
    if not (simdi.hour == 0 or yarim_kaldi or not cp.get('son')) or n >= (3 if simdi.hour >= 11 else 2):
        return False
    cp['tam_deneme'] = {'gun': bugun, 'n': n + 1}
    (O / 'yt-son.json').write_text(json.dumps(cp), encoding='utf-8')
    return True


def ad_degisen_ayikla(yeni, adlar):
    """Kullanıcı adını değiştirenlerin zaten sayılmış oyları yeni kişi gibi eklenmesin (ad_degisen.py). Eski kayıtlara dokunmaz."""
    d = ad_degisen.bul(yeni, [r for f in ('pc.csv', 'yt-api.csv', 'ig-api.csv') for r in oku(O / f)], anahtar)
    if not d:
        return yeni, adlar
    print(f'ad değişikliği: {len(d)} oy yeniden eklenmedi')
    kalan = [(y, a) for y, a in zip(yeni, adlar) if anahtar(y) not in d]
    return [y for y, _ in kalan], [a for _, a in kalan]


def yt_cek():
    """Kanalın herkese açık tüm videolarındaki yorum ve yanıtlardan il oylarını toplar (kanalın kendi yorumları hariç)."""
    vids, tok, efs, efs_son, eko = [], None, set(), [], set()
    cp = O / 'yt-son.json'
    durum = json.loads(cp.read_text(encoding='utf-8')) if cp.exists() else {}
    simdi = datetime.datetime.now(TZ)
    tam = tam_tarama_mi(durum, simdi)
    while True:
        r = api_dene('playlistItems', part='contentDetails,snippet', playlistId='UU' + KANAL[2:], maxResults=50, **({'pageToken': tok} if tok else {}))
        vids += [i['contentDetails']['videoId'] for i in r.get('items', [])]
        # başlığında "Efsane 11" geçen videolar haritaya SAYILMAZ; yorumları Efsane 11 sandığına gider (cihan, 15 Ara)
        efs |= {i['contentDetails']['videoId'] for i in r.get('items', []) if efsane11.efsane_mi(i['snippet'].get('title'))}
        eko |= {i['contentDetails']['videoId'] for i in r.get('items', []) if ek_oyun.bu_mu(i['snippet'].get('title'))}
        # 'Videoya git' d??mesi i?in: yaln?z yay?nlanm?? (videoPublishedAt olan) Efsane 11 videolar?; planl?/?zel say?lmaz
        efs_son += [(i['contentDetails']['videoPublishedAt'], i['contentDetails']['videoId']) for i in r.get('items', [])
                    if i['contentDetails'].get('videoPublishedAt') and efsane11.efsane_mi(i['snippet'].get('title'))]
        tok = r.get('nextPageToken')
        if not tok:
            break
    if not vids:
        raise RuntimeError('video listesi boş geldi')      # boş listeyle tarama 'tam' sayılmasın, 'son' ilerlemesin
    try:
        efsane11.son_video_yaz(max(efs_son) if efs_son else None)
    except Exception as e:
        print('efsane11 son video yaz?lamad?:', e)
    yeni, adlar, efs_yeni = [], [], []

    def ekle(sn, cid='', v=''):
        if (sn.get('authorChannelId') or {}).get('value') == KANAL:
            return
        ad = (sn.get('authorDisplayName') or '').strip()
        if not ad:
            return
        t = datetime.datetime.fromisoformat(sn['publishedAt'].replace('Z', '+00:00')).astimezone(TZ).strftime('%Y-%m-%dT%H:%M:%S')
        if v in efs:
            efs_yeni.append({'cid': cid, 'video': v, 'kisi': ozet(ad), 'ad': ad.lstrip('@'), 'p': 'yt', 'zaman': t,
                             'metin': sn.get('textOriginal') or sn.get('textDisplay') or ''})
            return
        metin = sn.get('textOriginal') or sn.get('textDisplay') or ''
        for il in iller_bul_esnek(ek_oyun.haritaya(etiket_ayir(metin)) if v in eko else metin)[0]:
            yeni.append({'platform': 'youtube', 'il': il, 'kisi': ozet(ad), 'zaman': t})
            adlar.append({'il': il, 'ad': ad.lstrip('@'), 'p': 'yt'})

    # 18 Ara (cihan onayı): ARTIMLI okuma. Her saat kanalın yorumları en yeniden eskiye okunur, bir önceki çalışmanın
    # gördüğü en yeni yorumdan 2 saat öncesine gelince durulur (checkpoint oylar/yt-son.json). Gece 00:xx TSİ'de (ya da
    # checkpoint yoksa / YT_TAM=1) eskisi gibi TAM tarama: eski yorumların altına sonradan yazılan cevaplar ve düzenlenen
    # yorumlar ancak tam taramada görünür. Kayıtlar birleştirilerek tutulduğu için (birlestir/kaydet) sonuç aynıdır.
    # 26 Ara (cihan: oy bir daha atlanmasın): yarıda kalan tam tarama 'tam' yazılmaz. Okunan oylar kaydedilir, yeni yorumlar yine artımlı
    # okunur, sonraki turlar tam taramayı yeniden dener (tam_tarama_mi). 'tam_gun': tam taraması hatasız biten son gün.
    son = durum.get('son')
    # cihan 21 Ara: tam sayım gece 00:xx'te (eskiden 03:xx). Gün 00:00'da kapanır; 00:05/00:17 turu dünün tüm oylarını
    # sayar, böylece Buluşuyor, Efsane 11 ve TKM sonuçları 01:00 render'ından önce kesinleşir.
    vset, en_yeni = set(vids), son or ''

    def artimli():
        nonlocal en_yeni
        sinir = (datetime.datetime.fromisoformat(son) - datetime.timedelta(hours=2)).strftime('%Y-%m-%dT%H:%M:%S')
        tok, sayfa = None, 0
        while sayfa < 30:
            r = api_dene('commentThreads', part='snippet,replies', allThreadsRelatedToChannelId=KANAL, order='time', maxResults=100,
                    textFormat='plainText', **({'pageToken': tok} if tok else {}))
            sayfa += 1
            bitti = False
            for th in r.get('items', []):
                v = th['snippet'].get('videoId', '')
                ust = th['snippet']['topLevelComment']['snippet']
                t = datetime.datetime.fromisoformat(ust['publishedAt'].replace('Z', '+00:00')).astimezone(TZ).strftime('%Y-%m-%dT%H:%M:%S')
                en_yeni = max(en_yeni, t)
                if t < sinir:
                    bitti = True
                    break
                if v not in vset:
                    continue
                ekle(ust, th['snippet']['topLevelComment']['id'], v)
                for c in (th.get('replies') or {}).get('comments', []):
                    ekle(c['snippet'], c['id'], v)
            tok = r.get('nextPageToken')
            if bitti or not tok:
                break
        print(f'youtube artımlı: {sayfa} sayfa (sınır {sinir})')

    def video_oku(v):
        tok = None
        while True:
            r = api_dene('commentThreads', part='snippet,replies', videoId=v, maxResults=100, textFormat='plainText',
                         **({'pageToken': tok} if tok else {}))
            for th in r.get('items', []):
                ust = th['snippet']['topLevelComment']['snippet']
                ekle(ust, th['snippet']['topLevelComment']['id'], v)
                yan = (th.get('replies') or {}).get('comments', [])
                for c in yan:
                    ekle(c['snippet'], c['id'], v)
                if th['snippet'].get('totalReplyCount', 0) > len(yan):
                    var, t2 = {c['id'] for c in yan}, None
                    while True:
                        try:
                            rr = api_dene('comments', part='snippet', parentId=th['id'], maxResults=100, textFormat='plainText',
                                          **({'pageToken': t2} if t2 else {}))
                        except YorumKapali:
                            break              # yorum bu arada silinmiş: yalnız bu yorum geçilir, videonun kalanı okunur
                        for c in rr.get('items', []):
                            if c['id'] not in var:
                                ekle(c['snippet'], c['id'], v)
                        t2 = rr.get('nextPageToken')
                        if not t2:
                            break
            tok = r.get('nextPageToken')
            if not tok:
                break

    eksik, ust_uste, neden = [], 0, ''
    for i, v in enumerate(vids if tam else []):
        try:
            video_oku(v)
            ust_uste = 0
        except YorumKapali:
            pass
        except Exception as e:
            eksik.append(v); ust_uste += 1; neden = str(e)
            if isinstance(e, KotaBitti) or ust_uste == 3:
                eksik += vids[i + 1:]        # kalanlara istek atılmaz
                break
    tamam = tam and not eksik
    if tam:
        print('youtube TAM tarama' if tamam else
              f'::error::YOUTUBE TAM TARAMA YARIM KALDI: {len(vids)} videodan {len(eksik)} tanesi okunamadı ({neden}). Okunanlar kaydedildi, sonraki turlar yeniden dener')
    hata = None
    if not tamam:
        try:
            if not son:
                raise RuntimeError('ilk tam tarama bitmeden artımlı okuma yapılamaz')
            artimli()
        except Exception as e:
            hata = e
    yeni, adlar = ad_degisen_ayikla(yeni, adlar)
    eski = oku(O / 'yt-api.csv')
    yaz(O / 'yt-api.csv', birlestir(eski + yeni))
    # yeni yorumların okuması yarıda kaldıysa 'son' ilerlemez: sonraki tur aynı yerden yeniden okur
    durum.update({'son': son if hata else max([en_yeni] + [y['zaman'] for y in yeni] + [y['zaman'] for y in efs_yeni]), 'tam': tamam,
                  'zaman': datetime.datetime.now(TZ).strftime('%Y-%m-%dT%H:%M:%S')})
    if tamam:
        durum['tam_gun'] = f'{simdi:%Y-%m-%d}'
    cp.write_text(json.dumps(durum), encoding='utf-8')
    ad_ekle(adlar)
    print(f'youtube api: {len(vids)} video, {len(yeni)} il eşleşmesi')
    try:
        print(f'efsane11: {len(efs)} video, {len(efs_yeni)} yorum, {efsane11.kaydet(efs_yeni)} yeni oy')
    except Exception as e:
        print('efsane11 kayıt hatası (harita etkilenmez):', e)
    if hata:
        raise hata


def ig_tumu(g, yol, **p):
    """Instagram listesinin bütün sayfaları: API bir seferde en çok 50 yorum verir, gerisi 'after' ile gelir.
    İlk sayfa okunamazsa hata yükselir; sonraki sayfa okunamazsa o ana kadar okunanlar döner."""
    out, son = [], None
    while True:
        try:
            r = g(yol, **p, **({'after': son} if son else {}))
        except Exception as e:
            if son is None:
                raise
            print('instagram: sonraki sayfa okunamadı', yol, str(e)[:120]); return out
        out += r.get('data', [])
        s = r.get('paging') or {}
        yeni = (s.get('cursors') or {}).get('after')
        if not s.get('next') or not yeni or yeni == son:
            return out
        son = yeni


def ig_cek():
    """Instagram (@illeryarisiyor.ai) Reels yorumları ve yanıtları (cihan 16 Ara: 'Instagram oyları da sayılsın').
    Aynı kurallar: il yazan -> harita oyu (platform 'instagram'); başlığında Efsane 11 geçen Reels -> Efsane sandığı.
    Kanalın kendi yorumları sayılmaz. Gizli anahtarlar: IG_TOKEN (sayfa izni), IG_ID."""
    tok, igid = os.environ.get('IG_TOKEN'), os.environ.get('IG_ID')
    if not tok or not igid:
        print('IG_TOKEN yok: Instagram okuması atlandı'); return
    G_ = 'https://graph.facebook.com/v22.0/'
    def g(yol, **p):
        p['access_token'] = tok
        return json.loads(urllib.request.urlopen(G_ + yol + '?' + urllib.parse.urlencode(p), timeout=60).read())
    yeni, adlar, efs = [], [], []
    kendi = (g(igid, fields='username').get('username') or '').lower()
    medya = ig_tumu(g, f'{igid}/media', fields='id,caption,timestamp', limit=50)   # bütün gönderiler: yalnız son 50'si okunursa eski ama hâlâ yazılan video sayılmaz
    for m in medya:
        ef = efsane11.efsane_mi((m.get('caption') or '').split('\n')[0])
        eko = ek_oyun.bu_mu(m.get('caption'))
        yorumlar = []
        try:
            ust = ig_tumu(g, f"{m['id']}/comments", fields='id,text,username,timestamp,replies{id,text,username,timestamp}', limit=100)
        except Exception:
            continue
        for c in ust:
            yorumlar.append(c); yorumlar += (c.get('replies') or {}).get('data', [])
        for c in yorumlar:
            ad = (c.get('username') or '').strip()
            if not ad or ad.lower() == kendi:
                continue
            t = datetime.datetime.strptime(c['timestamp'][:19], '%Y-%m-%dT%H:%M:%S').replace(tzinfo=datetime.timezone.utc).astimezone(TZ).strftime('%Y-%m-%dT%H:%M:%S')
            if ef:
                efs.append({'cid': 'ig' + c['id'], 'video': 'ig' + m['id'], 'kisi': ozet(ad), 'ad': ad, 'p': 'ig', 'zaman': t, 'metin': c.get('text') or ''})
                continue
            for il in iller_bul_esnek(ek_oyun.haritaya(etiket_ayir(c.get('text') or '')) if eko else c.get('text') or '')[0]:
                yeni.append({'platform': 'instagram', 'il': il, 'kisi': ozet(ad), 'zaman': t})
                adlar.append({'il': il, 'ad': ad, 'p': 'ig'})
    yeni, adlar = ad_degisen_ayikla(yeni, adlar)
    eski = oku(O / 'ig-api.csv')
    yaz(O / 'ig-api.csv', birlestir(eski + yeni))
    ad_ekle(adlar)
    try:
        n = efsane11.kaydet(efs)
    except Exception as e:
        n = f'hata {e}'
    print(f'instagram: {len(medya)} reels, {len(yeni)} il eşleşmesi, efsane11 {len(efs)} yorum / {n} yeni oy')


def fb_cek():
    """Facebook sayfası "İller Yarışıyor" Reels/video yorumları (cihan 16 Ara: Facebook'ta da yayınlayalım).
    Instagram'la aynı kurallar: il yazan -> harita oyu (platform 'facebook'); açıklamasında Efsane 11 geçen video -> Efsane sandığı.
    Anahtar: Instagram'la aynı sayfa anahtarı (FB_TOKEN ya da IG_TOKEN). Güvenlik: sayfanın bağlı Instagram'ı IG_ID değilse okumaz.
    Gereken sayfa izinleri: pages_read_engagement + pages_read_user_content (yorum yazanın adı için). İzin yoksa yorumlar atlanır.
    Facebook kullanıcı adı/profil linki vermez: listede ad soyad görünür, link yorumun kendisine gider."""
    tok, igid = os.environ.get('FB_TOKEN') or os.environ.get('IG_TOKEN'), os.environ.get('IG_ID')
    if not tok:
        print('FB anahtarı yok: Facebook okuması atlandı'); return
    G_ = 'https://graph.facebook.com/v22.0/'
    def g(yol, **p):
        p['access_token'] = tok
        return json.loads(urllib.request.urlopen(G_ + yol + '?' + urllib.parse.urlencode(p), timeout=60).read())
    me = g('me', fields='id,name,instagram_business_account')
    if igid and (me.get('instagram_business_account') or {}).get('id') != igid:
        print('YANLIŞ SAYFA, Facebook okuması yapılmadı'); return
    sayfa = me['id']
    vids, gor = [], set()
    for yol in (f'{sayfa}/video_reels', f'{sayfa}/videos'):
        try:
            for v in g(yol, fields='id,description,created_time', limit=50).get('data', []):
                if v['id'] not in gor:
                    gor.add(v['id']); vids.append(v)
        except Exception as e:
            print('facebook', yol.split('/')[-1], 'okunamadı:', str(e)[:150])
    yeni, adlar, efs, izinsiz = [], [], [], 0
    for v in vids:
        ef = efsane11.efsane_mi((v.get('description') or '').split('\n')[0])
        try:
            r = g(f"{v['id']}/comments", filter='toplevel', limit=100,
                  fields='id,message,created_time,permalink_url,from{id,name},comments{id,message,created_time,permalink_url,from{id,name}}')
        except Exception as e:
            print('facebook yorumlar okunamadı:', str(e)[:150]); continue
        ys = []
        for c in r.get('data', []):
            ys.append(c); ys += (c.get('comments') or {}).get('data', [])
        for c in ys:
            fr = c.get('from') or {}
            if not fr.get('id'):
                izinsiz += 1; continue
            if fr['id'] == sayfa:
                continue
            ad, k = (fr.get('name') or '').strip(), ozet('fb:' + fr['id'])
            t = datetime.datetime.strptime(c['created_time'][:19], '%Y-%m-%dT%H:%M:%S').replace(tzinfo=datetime.timezone.utc).astimezone(TZ).strftime('%Y-%m-%dT%H:%M:%S')
            link = c.get('permalink_url') or f"https://www.facebook.com/{v['id']}"
            if ef:
                efs.append({'cid': 'fb' + c['id'], 'video': 'fb' + v['id'], 'kisi': k, 'ad': ad, 'p': 'fb', 'link': link, 'zaman': t,
                            'metin': c.get('message') or ''})
                continue
            for il in iller_bul_esnek(c.get('message') or '')[0]:
                yeni.append({'platform': 'facebook', 'il': il, 'kisi': k, 'zaman': t})
                adlar.append({'il': il, 'ad': ad, 'p': 'fb', 'k': k, 'link': link})
    yaz(O / 'fb-api.csv', birlestir(oku(O / 'fb-api.csv') + yeni))
    ad_ekle(adlar)
    try:
        n = efsane11.kaydet(efs)
    except Exception as e:
        n = f'hata {e}'
    print(f'facebook: {len(vids)} video, {len(yeni)} il eşleşmesi, efsane11 {len(efs)} yorum / {n} yeni oy'
          + (f', {izinsiz} yorumda yazan bilgisi yok (pages_read_user_content izni gerekli)' if izinsiz else ''))


PLATFORM = {'tiktok': 'tt', 'instagram': 'ig', 'facebook': 'fb'}


def pk(platform):
    return PLATFORM.get((platform or '').strip().lower(), 'yt')


def gorunen(x):
    """Sitede görünen ad: YouTube/Instagram/TikTok '@kullanıcı', Facebook ad soyad."""
    return x['ad'] if x['p'] == 'fb' else '@' + x['ad']


def profil(x):
    if x.get('link'):
        return x['link']
    return {'tt': 'https://www.tiktok.com/@', 'ig': 'https://www.instagram.com/',
            'fb': 'https://www.facebook.com/'}.get(x['p'], 'https://www.youtube.com/@') + x['ad']


# ---------------- hesap ----------------
GUNLUK_OY = '2026-12-13'  # bu günden itibaren aynı kişi her yeni gün ilini yazarak bir oy daha ekler


def anahtar(r):
    k = (r['platform'].strip().lower(), r['il'].strip(), r['kisi'])
    gun = r.get('zaman', '')[:10]
    return k + (gun,) if gun >= GUNLUK_OY else k


def birlestir(rows):
    en = {}
    for r in rows:
        if r.get('il', '').strip() not in ILLER or not r.get('kisi', '').strip():
            continue
        k = anahtar(r)
        if k not in en or r.get('zaman', '') < en[k].get('zaman', ''):
            en[k] = r
    return sorted(en.values(), key=lambda r: (r.get('zaman', ''), r['il']))


def hesapla(rows, gun=None, toplam=None):
    if gun:
        rows = [r for r in rows if r.get('zaman', '')[:10] == gun]
    yt, tt, ig, fb, zaman = defaultdict(int), defaultdict(int), defaultdict(int), defaultdict(int), defaultdict(list)
    for r in rows:   # 16 Ara: TikTok bırakıldı (eski 4 oy sayılır), Instagram ve Facebook ayrı sayılır
        pl = r['platform'].strip().lower()
        (tt if pl == 'tiktok' else ig if pl == 'instagram' else fb if pl == 'facebook' else yt)[r['il']] += 1
        zaman[r['il']].append(r.get('zaman', ''))
    iller = []
    for p, il in enumerate(ILLER, 1):
        n = yt[il] + tt[il] + ig[il] + fb[il]
        iller.append({'plaka': p, 'il': il, 'oy': n, 'youtube': yt[il], 'tiktok': tt[il], 'instagram': ig[il], 'facebook': fb[il],
                      '_u': sorted(zaman[il])[n - 1] if n else ''})
    # eşitlikte: (günlük hesapta) TOPLAM oyu fazla olan il (sahibin kuralı, 12 Ara), o da eşitse o sayıya önce ulaşan
    t = toplam or {}
    sirali = sorted([x for x in iller if x['oy']], key=lambda x: (-x['oy'], -t.get(x['il'], 0), x['_u'], x['plaka']))
    for i, x in enumerate(sirali, 1):
        x['sira'] = i
    for x in iller:
        x.pop('_u')
    return {'toplam_oy': sum(x['oy'] for x in iller), 'youtube_oy': sum(x['youtube'] for x in iller),
            'tiktok_oy': sum(x['tiktok'] for x in iller), 'instagram_oy': sum(x['instagram'] for x in iller),
            'facebook_oy': sum(x['facebook'] for x in iller), 'oy_alan_il': len(sirali),
            'lider': sirali[0]['il'] if sirali else None,
            'ilk5': [{'sira': x['sira'], 'plaka': x['plaka'], 'il': x['il'], 'oy': x['oy']} for x in sirali[:5]],
            'iller': iller}


def gizli():
    """oylar/gizli-ad.txt: listelenmeyecek adların sha256 özetleri (kaba/siyasi yazanlar, listeden çıkmak isteyenler).
    Adların kendisi herkese açık depoya yazılmaz. Oyları sayılır, adları gösterilmez."""
    f = O / 'gizli-ad.txt'
    return {x.strip() for x in f.read_text(encoding='utf-8').splitlines() if x.strip()} if f.exists() else set()


def ozet(ad):
    return hashlib.sha256(ad.strip().lstrip('@').lower().encode()).hexdigest()


def ad_ekle(yeni):
    """oylar/adlar.json'a herkese açık adları ekler (il başına, platform başına tekil). Gizlenecekler eklenmez."""
    f = O / 'adlar.json'
    d = json.loads(f.read_text(encoding='utf-8')) if f.exists() else {}
    g = gizli()
    for x in yeni:
        if ozet(x['ad']) in g or (x.get('k') and x['k'] in g):
            continue
        lst = d.setdefault(x['il'], [])
        ayni = [y for y in lst if y['p'] == x['p'] and ((y.get('k') or ozet(y['ad'])) == (x.get('k') or ozet(x['ad'])))]
        if not ayni:
            lst.append({'ad': x['ad'], 'p': x['p'], **({'k': x['k']} if x.get('k') else {}), **({'link': x['link']} if x.get('link') else {})})
        elif x.get('link'):
            ayni[0]['link'], ayni[0]['ad'] = x['link'], x['ad']
    f.write_text(json.dumps(d, ensure_ascii=False, indent=0), encoding='utf-8')


def isteyenler(rows, hepsi=True):
    """İl -> adlar; her ad bir kez, 'oy' = o ile verdiği oy (1'den fazlaysa yazılır, site '(2 oy)' gösterir; cihan, 13 Ara).
    hepsi=False: yalnızca rows içinde oyu olanlar (Bugün sekmesi: sadece bugün yazanlar)."""
    g = gizli()
    say = Counter((pk(r['platform']), r['il'].strip(), r['kisi'].strip()) for r in rows)
    d = json.loads((O / 'adlar.json').read_text(encoding='utf-8')) if (O / 'adlar.json').exists() else {}
    out = {}
    for il, lst in d.items():
        v = [{'ad': gorunen(x), 'p': x['p'], 'link': profil(x),
              **({'oy': n} if (n := say[(x['p'], il, x.get('k') or ozet(x['ad']))]) > 1 else {})}
             for x in lst if ozet(x['ad']) not in g and (x.get('k') or '') not in g
             and (hepsi or (x['p'], il, x.get('k') or ozet(x['ad'])) in say)]
        if v:
            out[il] = {'adlar': v, 'fazla': 0}
    return out


def destekciler(rows, n=10):
    """En sadık destekçiler (cihan, 13 Ara). Ölçü: yorum yazılan FARKLI GÜN sayısı (bir günde kaç yorum / kaç il yazılırsa yazılsın
    1 gün). Eşitlikte toplam oyu çok olan, sonra o sayıya önce ulaşan. Gizlenecek adlar listelenmez."""
    g = gizli()
    d = json.loads((O / 'adlar.json').read_text(encoding='utf-8')) if (O / 'adlar.json').exists() else {}
    ad = {(x['p'], x.get('k') or ozet(x['ad'])): x for l in d.values() for x in l}
    K_ = defaultdict(list)
    for r in rows:
        k = (pk(r['platform']), r['kisi'].strip())
        if k in ad and k[1] not in g:
            K_[k].append(r)
    out = []
    for k, rs in K_.items():
        ilk = {}
        for r in rs:
            z = r.get('zaman', ''); ilk[z[:10]] = min(z, ilk.get(z[:10], z))
        il = Counter(r['il'] for r in sorted(rs, key=lambda r: r.get('zaman', '')))
        out.append(((-len(ilk), -len(rs), max(ilk.values())), {
            'ad': gorunen(ad[k]), 'p': k[0], 'gun': len(ilk), 'oy': len(rs), 'il': [x for x, _ in il.most_common(3)],
            'link': profil(ad[k])}))
    return [x for _, x in sorted(out, key=lambda t: t[0])[:n]]


def hafta(gun):
    """Destekçi haftası: pazar 00:00 - cumartesi 23:59. Pazar 13:00 İller Buluşuyor bir önceki haftanın ilk 5'ini açıklar."""
    g = datetime.date.fromisoformat(gun)
    b = g - datetime.timedelta(days=(g.weekday() + 1) % 7)
    return b.isoformat(), (b + datetime.timedelta(days=6)).isoformat()


def gunun_kutusu():
    """Sitedeki düğme (sahibin kuralı 12 Ara): yayına girmiş EN SON kutu açılışı videosu (günün kazananı + rakibi).
    Kaynaklar: oylar/kazanan-video-yayinda.csv (aciklama) ve oylar/kutu-yayinda.csv; ikisi de sadece yayındaki videoları içerir."""
    now = datetime.datetime.now(TZ).strftime('%Y-%m-%dT%H:%M')
    aday = [(r['zaman'], r['url']) for r in oku(O / 'kazanan-video-yayinda.csv') if r.get('tur') == 'aciklama' and r.get('url')]
    aday += [(r['zaman'], r['url']) for r in oku(O / 'kutu-yayinda.csv') if r.get('url')]
    for z, u in sorted(aday, reverse=True):
        if z > now:
            continue
        try:
            q = urllib.parse.quote(u, safe='')
            urllib.request.urlopen(f'https://www.youtube.com/oembed?url={q}&format=json', timeout=15).read()
            return {'url': u, 'tur': 'video', 'zaman': z}
        except Exception:
            continue
    return {'url': ONDE_KIM_LISTE, 'tur': 'liste'}


def lider_videosu(lider):
    """oylar/kutu-yayinda.csv: YALNIZCA yayına girmiş kutu açılışları (zaman,iller,url). Planlı olanlar buraya yazılmaz."""
    now = datetime.datetime.now(TZ).strftime('%Y-%m-%dT%H:%M')
    for r in sorted(oku(O / 'kutu-yayinda.csv'), key=lambda r: r['zaman'], reverse=True):
        if not lider or lider not in [x.strip() for x in r['iller'].split(';')] or r['zaman'] > now:
            continue
        try:
            q = urllib.parse.quote(r['url'], safe='')
            urllib.request.urlopen(f'https://www.youtube.com/oembed?url={q}&format=json', timeout=15).read()
            return {'url': r['url'], 'tur': 'video'}
        except Exception:
            continue
    return {'url': ONDE_KIM_LISTE, 'tur': 'liste'}


def oynatma_listeleri():
    try:
        req = urllib.request.Request('https://www.youtube.com/@illeryarisiyor/playlists',
                                     headers={'User-Agent': 'Mozilla/5.0', 'Accept-Language': 'tr'})
        h = urllib.request.urlopen(req, timeout=20).read().decode('utf-8', 'replace')
    except Exception:
        return None
    out = {}
    for parca in h.split('"lockupViewModel":')[1:]:
        cid = re.search(r'"contentId":"(PL[\w-]+)"', parca)
        t = re.search(r'"lockupMetadataViewModel":\{"title":\{"content":"([^"]+)"', parca)
        if cid and t:
            for ad in SERI_ADLARI:
                if ad.lower() in t.group(1).lower() and ad not in out:
                    out[ad] = f'https://www.youtube.com/playlist?list={cid.group(1)}'
    return out


def yorum(v):
    gl = v.get('gunluk') or {}
    if not v['lider']:
        return "Harita bomboş evladım! İlini yorumlara yaz, ilk renklenen il seninki olsun!" + ABONE
    l = v['ilk5'][0]
    s = f"{l['il']} {l['oy']} oyla zirvede, tacı takmış!"
    if gl.get('sampiyon') and gl['sampiyon'] == v['lider']:
        s += f" Dünün yıldızı da yine {gl['sampiyon']}!"
    elif gl.get('sampiyon'):
        s += f" Dünün yıldızı {gl['sampiyon']}, bir günde {gl['ilk5'][0]['oy']} oy topladı!"
    soluk = 81 - v['oy_alan_il']
    if soluk > 0:
        s += f" Daha {soluk} il soluk duruyor; ilin oradaysa yaz, haritaya çıkar!"
    else:   # cihan 24 Ara: 81 ilin hepsi oy aldı, 'Daha 0 il soluk' yazmasın
        s += " 81 ilin hepsi haritada! Şimdi sıra zirvede; her gün ilini yaz, yukarı taşı!"
    return s + ABONE


def bugun_yorumu(b):
    """'Günün yıldızı' sekmesinde Hamiyet: bugünün canlı durumu. Rakip/eşleşme söylenmez."""
    if not b['sampiyon']:
        return "Bugün henüz kimse yazmadı evladım! İlini yorumlara yaz, bugünün ilk yıldızı sen ol!" + ABONE
    il, oy = b['sampiyon'], b['ilk5'][0]['oy']
    esit = sum(1 for o in b['oylar'].values() if o[0] == oy)
    s = f"Bugün şu ana kadar {il} {oy} oyla önde!"
    if esit > 1:
        s += f" Ama {esit} il başa baş, bir oy her şeyi değiştirir!"
    s += " Gün bitmeden ilini yaz, yıldızı sen kap! Bugünün yıldızı gece 00:00'da belli oluyor."
    return s + ABONE


def gun_yorumu(gl, now):
    """Sitede 'Günün yıldızı' sekmesinde Hamiyet Teyze'nin balonu. Rakip ve düello, ancak o günün açıklama (kutu)
    videosu YAYINA GİRDİKTEN sonra söylenir (eşleşme önceden duyurulmaz)."""
    if not gl.get('sampiyon'):
        return f"{gl['gun_metin']} günü hiç oy gelmedi evladım! Bugün ilini yaz, yarının yıldızı sen ol!" + ABONE
    il, oy = gl['sampiyon'], gl['ilk5'][0]['oy']
    esit = sum(1 for o in gl.get('oylar', {}).values() if o[0] == oy)
    s = f"{gl['gun_metin']} günün yıldızı {il} oldu, {oy} oy aldı!"
    if esit > 1:
        s += f" Ama kıl payı evladım: {esit} il eşit oyla başa baş gitti, yıldızı {il} kaptı!"
    elif len(gl['ilk5']) > 1:
        s += f" En yakın rakibinden {oy - gl['ilk5'][1]['oy']} oy farkla öne geçti."
    v = {r['tur']: r for r in oku(O / 'kazanan-video-yayinda.csv') if r['gun'] == gl['gun']}
    ac = v.get('aciklama')
    rakip = {r['gun']: (r.get('rakip') or '').strip() for r in oku(O / 'sampiyon-elle.csv')}.get(gl['gun'])
    if ac and ac.get('url') and ac['zaman'] <= now.strftime('%Y-%m-%dT%H:%M') and rakip:
        s += f" Ödül düellosunda rakibi {rakip}! Kutuyu açtım, gerisi akşam {v.get('duello', {}).get('zaman', 'T19:00')[11:16]}'da!"
    else:
        s += " Ödülü bir düello! Rakibini kutuyu açınca söyleyeceğim, sabah 08:00'i kaçırma!"
    return s + ABONE


def sampiyon_kaydet(gl):
    f = O / 'sampiyonlar.csv'
    rows = list(csv.reader(open(f, encoding='utf-8-sig'))) if f.exists() else [['gun', 'sampiyon', 'oy', 'gunluk_toplam_oy']]
    rows = [r for r in rows if r and r[0] != gl['gun']]
    if gl['sampiyon']:
        rows.append([gl['gun'], gl['sampiyon'], str(gl['ilk5'][0]['oy']), str(gl['toplam_oy'])])
    rows = [rows[0]] + sorted(rows[1:])
    with open(f, 'w', encoding='utf-8', newline='') as h:
        csv.writer(h).writerows(rows)


def elle_sec(g, gun):
    """oylar/sampiyon-elle.csv (gun,sampiyon): kanal sahibinin eşitlikte seçtiği günün kazananı. Sadece o gün en yüksek oyu
    alanlardan biriyse uygulanır (oy sayısı değiştirilmez, sadece sıra)."""
    satir = {r['gun']: r for r in oku(O / 'sampiyon-elle.csv')}.get(gun) or {}
    sec, rakip = (satir.get('sampiyon') or '').strip(), (satir.get('rakip') or '').strip()
    if not sec:
        return
    tepe = max((x['oy'] for x in g['iller']), default=0)
    hedef = next((x for x in g['iller'] if x['il'] == sec and x['oy'] == tepe and tepe > 0), None)
    if not hedef:
        return
    sirali = sorted([x for x in g['iller'] if x['oy']], key=lambda x: (x['il'] != sec, x['il'] != rakip, -x['oy'], x.get('sira') or 99))  # günün kazananı 1., rakibi 2.
    for i, x in enumerate(sirali, 1):
        x['sira'] = i
    g['lider'] = sec
    g['ilk5'] = [{'sira': x['sira'], 'plaka': x['plaka'], 'il': x['il'], 'oy': x['oy']} for x in sirali[:5]]


def kazananlar_yaz():
    """kazananlar.json: günün kazananları (oylar/sampiyonlar.csv) + o günün İller Buluşuyor videosu
    (oylar/kazanan-video-yayinda.csv; bilgisayar sadece yayın saati geçmiş satırları koyar). En yeni üstte."""
    vid = defaultdict(dict)
    for r in oku(O / 'kazanan-video-yayinda.csv'):
        vid[r['gun']][r['tur']] = {'url': r.get('url') or None, 'zaman': r['zaman'] + ':00+03:00'}
    out = []
    for r in oku(O / 'sampiyonlar.csv'):
        out.append({'gun': r['gun'], 'gun_metin': datetime.date.fromisoformat(r['gun']).strftime('%d.%m.%Y'),
                    'il': r['sampiyon'], 'oy': int(r['oy'] or 0),
                    # o günün oylarını açan İller Buluşuyor bölümü: ertesi gün 13:00 (cihan, 13 Ara: rakip ve düello sütunu yok)
                    'bulusuyor': vid[r['gun']].get('bulusuyor') or {'url': None, 'zaman': (
                        datetime.date.fromisoformat(r['gun']) + datetime.timedelta(days=1)).isoformat() + 'T13:00:00+03:00'}})
    out.sort(key=lambda x: x['gun'], reverse=True)
    (K / 'kazananlar.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')


def guncelle():
    now = datetime.datetime.now(TZ)
    gun = now.strftime('%Y-%m-%d')
    rows = birlestir(oku(O / 'pc.csv') + oku(O / 'yt-api.csv') + oku(O / 'ig-api.csv') + oku(O / 'fb-api.csv'))
    v = hesapla(rows)
    dun = (now.date() - datetime.timedelta(days=1)).isoformat()
    g = hesapla(rows, dun, toplam={x['il']: x['oy'] for x in v['iller']})
    elle_sec(g, dun)
    v['gunluk'] = {'gun': dun, 'gun_metin': datetime.date.fromisoformat(dun).strftime('%d.%m.%Y'),
                   'toplam_oy': g['toplam_oy'], 'oy_alan_il': g['oy_alan_il'], 'sampiyon': g['lider'], 'ilk5': g['ilk5'],
                   'oylar': {x['plaka']: [x['oy'], x['youtube'], x['tiktok'], x.get('sira'), x.get('instagram', 0), x.get('facebook', 0)] for x in g['iller'] if x['oy']}}
    v['gunluk']['yorum'] = gun_yorumu(v['gunluk'], now)
    # BUGÜN (canlı): sahibin isteği 12 Ara - "Günün yıldızı" sekmesi bugünün 00:00'dan beri gelen oylarını gösterir
    b = hesapla(rows, gun, toplam={x['il']: x['oy'] for x in v['iller']})
    v['bugun'] = {'gun': gun, 'gun_metin': now.strftime('%d.%m.%Y'), 'toplam_oy': b['toplam_oy'], 'oy_alan_il': b['oy_alan_il'],
                  'sampiyon': b['lider'], 'ilk5': b['ilk5'],
                  'oylar': {x['plaka']: [x['oy'], x['youtube'], x['tiktok'], x.get('sira'), x.get('instagram', 0), x.get('facebook', 0)] for x in b['iller'] if x['oy']}}
    v['bugun']['yorum'] = bugun_yorumu(v['bugun'])
    v['bugun']['isteyenler'] = isteyenler([r for r in rows if r.get('zaman', '')[:10] == gun], hepsi=False)
    sampiyon_kaydet(v['gunluk'])
    s0 = g['ilk5'][0] if g['ilk5'] else None
    v['yukselen'] = {'plaka': s0['plaka'], 'il': s0['il'], 'artis': s0['oy']} if s0 and s0['il'] != v['lider'] else None
    v['gun'] = gun
    v['guncelleme'] = now.strftime('%Y-%m-%dT%H:%M:%S+03:00')
    v['guncelleme_metin'] = now.strftime('%d.%m.%Y %H:%M')
    v['yorum'] = yorum(v)
    v['isteyenler'] = isteyenler(rows)
    h0, h1 = hafta(gun)
    gg = lambda x: f"{int(x[8:])} {AYLAR[int(x[5:7]) - 1]}"
    v['destekci'] = {'hafta': {'bas': h0, 'son': h1, 'metin': f'{gg(h0)} - {gg(h1)}',
                               'liste': destekciler([r for r in rows if h0 <= r.get('zaman', '')[:10] <= h1])},
                     'tum': destekciler(rows)}
    v['lider_video'] = gunun_kutusu()
    try:
        eski = json.loads((K / 'data.json').read_text(encoding='utf-8'))
    except Exception:
        eski = {}
    bb = eski.get('bugun_bolum')  # bölüm linkini yalnızca bilgisayar yazar (takvim gizli); aynı günse korunur
    v['bugun_bolum'] = bb if bb and bb.get('zaman', '')[:10] == gun else None
    ls = oynatma_listeleri()
    v['listeler'] = ls if ls is not None else eski.get('listeler', {})
    (K / 'data.json').write_text(json.dumps(v, ensure_ascii=False, indent=1), encoding='utf-8')
    kazananlar_yaz()
    try:
        efsane11.hesapla_yaz(now)
    except Exception as e:
        print('efsane11 hesap hatası (harita etkilenmez):', e)
    print(f"data.json: {v['toplam_oy']} oy, lider {v['lider']}, dünün yıldızı {v['gunluk']['sampiyon']}")
    return v


if __name__ == '__main__':
    if '--yt-cek' in sys.argv:
        # 22 Ara: YouTube okunamasa da (kota bitti, 403, ağ) Instagram okunur ve harita yine hesaplanır.
        # Hata günlükte ve Actions özetinde açıkça görünür (::error::); checkpoint ilerlemediği için sonraki tur yeniden dener.
        if os.environ.get('YT_API_KEY'):
            try:
                yt_cek()
            except Exception as e:
                print(f'::error::YOUTUBE OKUNAMADI (bu turda YouTube oyları eklenmedi, sonraki tur yeniden dener): {str(e)[:300]}')
        else:
            print('::warning::YT_API_KEY yok: YouTube API okuması atlandı')
        try:
            ig_cek()
        except Exception as e:
            print(f'::error::INSTAGRAM OKUNAMADI (harita etkilenmez): {str(e)[:300]}')
        # 21 Ara (cihan): Facebook bırakıldı, yorumları artık okunmuyor. Eski fb-api.csv oyları sayılmaya devam eder.
        kota.yaz()
    if '--sadece-kazananlar' in sys.argv:
        kazananlar_yaz()
    else:
        guncelle()
