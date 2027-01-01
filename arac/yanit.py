"""Hamiyet Teyze otomatik yorum cevabı (GitHub Actions, saatte bir). cihan, 15 Ara.

Sadece EMİN olunan yorumlara cevap verir, gerisini atlar (elle cevaplanır):
  - İl yorumu: kısa (<= 90 harf), soru değil, 1-2 il adı geçiyor  -> "<il> için oyun sayıldı" tarzı
  - Efsane 11 videosu: geçerli numara/aday adı ve sandık açık      -> "<aday> için oyun sandığa girdi" tarzı
Atlananlar: kanalın kendi yorumu, kanalın zaten cevap verdiği yorum, 48 saatten eski yorum, küfür/argo/siyaset geçen yorum,
uzun ya da soru içeren yorum. Cevaplar sabit, önceden denetlenmiş cümlelerden seçilir; yazanın adı ve sözü cevaba yazılmaz.
Kota: comments.insert 50 birim; saatlik sınır yok (cihan 21 Ara); günlük tahmini kota KOTA_ESIK'e ulaşınca durur.

Kullanım: python arac/yanit.py [--deneme]   (--deneme: göndermez, ne yazacağını gösterir)
Kimlik: YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN ortam değişkenleri ya da YT_TOKEN_DOSYA (token.json yolu).
"""
import csv, datetime, hashlib, json, os, re, sys, urllib.parse, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import guncelle as G  # noqa: E402
import kota as K  # noqa: E402
import efsane11 as E  # noqa: E402
import ek_oyun as X  # noqa: E402  gizli depodaki ek oyun (yoksa etkisiz)

KANAL = G.KANAL
TZ = G.TZ
AZAMI = 10000   # cihan 21 Ara: saatlik sinir kaldirildi; emniyet KOTA_ESIK
YT_SAATLIK = 10   # cihan 27 Ara: API ile YouTube'a saat basina toplam en cok 10 cevap (TKM dahil); Instagram ve elle Studio cevaplari sinirsiz
KOTA_ESIK = 7000   # 27 Ara: gunluk toplam bu degere ulasinca YouTube cevabi durur; 7.000-8.000 arasi kapak, etiket ve listeye kalir (kota.LIMIT_YAZMA)
SURE_SAAT = 48
PAYLASIM_SAAT = 24   # cihan 18 Ara 21:48: yalnız son 24 saatte yayınlanan paylaşımların yorumlarına cevap (sayım etkilenmez)
# cihan 21 Ara: bu videolar 24 saat sinirindan muaf, EVET 100/100 olana kadar (tkm/EVET-100.txt yazilinca) otomatik cevap alir
UZUN_TAKIP = {'-Y5wL4he1yE'}   # TKM kisa tanitim
from veri import V   # gizli depo (cihan 21 Ara)
EVET_BAYRAK = V / 'tkm' / 'EVET-100.txt'
LOG = G.O / 'yanit-log.csv'

# Bunlar yorumda geçerse cevap verilmez (elle bakılır). KOK: kelime başı eşleşir; TAM: yalnız tam kelime.
KOK = ['siktir', 'orospu', 'yavsak', 'gerizekal', 'salak', 'aptal', 'serefsiz', 'kasar', 'ibne', 'pezevenk', 'kahpe',
       'dangalak', 'hayvan', 'kopek', 'kufur', 'erdogan', 'kilicdaroglu', 'imamoglu', 'bahceli', 'teror', 'secim',
       'hukumet', 'muhalefet', 'ermeni', 'suriyeli', 'deprem', 'sehit', 'cenaze', 'irkci', 'nefret', 'para kazan',
       'http', 'www', 'telegram', 'whatsapp', 'dem parti', 'iyi parti']
TAM = ['amk', 'aq', 'amq', 'mk', 'sik', 'sikim', 'pic', 'got', 'oc', 'lan', 'ulan', 'mal', 'bok', 'akp', 'chp', 'mhp', 'hdp',
       'pkk', 'kurt', 'olum', 'kaza', 'spam']
YASAK_RE = re.compile(r'(?<![a-z])(?:' + '|'.join(map(re.escape, KOK)) + r')|(?<![a-z])(?:' + '|'.join(map(re.escape, TAM)) + r')(?![a-z])')

import hamiyet_dil as H  # noqa: E402  (kanalın 261 gerçek cevabından çıkarılan üslup)


import kalip as KS  # noqa: E402

SEC = None   # KS.Secici: tur başında kurulur; yokken (ya da kayıt okunamazsa) seçim yorum kimliğine göre sabittir


def kalip_doldur(kalip, **v):
    """Yer tutucuları doldurur. Cümle başındaki değer büyük harfle başlar: "{mevki} için" -> "Sol bek için"."""
    def bas(m):
        d = str(v[m[2]]); return m[1] + (('İ' if d[0] == 'i' else d[0].upper()) + d[1:] if d else '')
    # başı: metnin başı ya da harf, rakam, virgül, tırnak, kesme, parantez, üç nokta dışında bir işaretin (. ! ? emoji) ardı
    return re.sub(r'(^\s*|(?<!\.)[^\w\s,;:"\'’“”({}…/–-]\s+)\{(\w+)\}', bas, kalip).format(**v)


def sec(liste, cid, tuz=''):
    """liste: hamiyet_dil'deki listenin adı ('EFSANE') ya da cümle listesi."""
    ad = liste if isinstance(liste, str) else None
    if SEC and SEC.acik and SEC.oyun:
        return SEC.sec(SEC.liste(ad) if ad else list(liste), cid + tuz)
    if ad:
        liste = [H.KAPANIS] if ad == 'KAPANIS' else getattr(H, ad)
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
    K.ekle(50 if govde else 1)   # cevap yazmak 50, okumak 1 birim
    url = f'https://www.googleapis.com/youtube/v3/{yol}?' + urllib.parse.urlencode(p)
    req = urllib.request.Request(url, data=json.dumps(govde).encode() if govde else None,
                                 headers={'Authorization': 'Bearer ' + tok, 'Content-Type': 'application/json'})
    return json.loads(urllib.request.urlopen(req, timeout=30).read())


def zaman(s):
    return datetime.datetime.fromisoformat(s.replace('Z', '+00:00')).astimezone(TZ)


# ---------------- karar ----------------
def temiz_mi(metin):
    return not YASAK_RE.search(' ' + G.kat(metin) + ' ')


def _da(kelime):
    return 'da' if H._son_unlu(kelime) in 'aıou' else 'de'


# İl cevap havuzu (cihan 20 Ara, Claude Duet önerisi, süzülmüş): il başına ~18 özel cümle + 22 ortak kalıp.
# Düz il yorumlarının ~2/3'ü bu havuzdan (bunun 3/4'ü ile özel), kalanı eski BASLANGIC kalıbı. Seçim yorum kimliğine bağlı (sabit).
try:
    _HAVUZ = json.loads((Path(__file__).with_name('il_cevaplari.json')).read_text(encoding='utf-8'))
except Exception:
    _HAVUZ = {'iller': {}, 'ortak_kaliplar': []}


def _il_havuz_cevabi(il, cid):
    v = _HAVUZ['iller'].get(il)
    if not v or int(hashlib.sha256((cid + 'h').encode()).hexdigest(), 16) % 3 == 0:
        return None
    ek = dict(v['ekler'], ad=il)
    doldur = lambda k: re.sub(r'\{(ad|den|e|de|in|li)\}', lambda m: ek[m.group(1)], k)
    ortak = [doldur(k) for k in _HAVUZ['ortak_kaliplar']]
    liste = v['cevaplar'] if (int(hashlib.sha256((cid + 'o').encode()).hexdigest(), 16) % 4 and v['cevaplar']) else ortak
    if SEC and SEC.acik and SEC.oyun:
        # kalıbın kendisi seçilir, il adı sonra yazılır: aynı kalıp başka ille de tekrar sayılsın
        liste = [c for c in (_HAVUZ['ortak_kaliplar'] if liste is ortak else liste) if H.cevap_temiz_mi(doldur(c)) and temiz_mi(doldur(c))]
        return doldur(sec(liste, cid, 'c')) if liste else None
    for i in range(len(liste)):
        c = sec(liste, cid, 'c%d' % i)
        if H.cevap_temiz_mi(c) and temiz_mi(c):
            return c
    return None


def il_cevabi(metin, cid, kisi='', onceki_iller=frozenset()):
    if len(metin) > 90 or '?' in metin:
        return None
    iller, tahmin = G.iller_bul_esnek(metin)
    if tahmin:
        il = iller[0]
        return kalip_doldur(sec('TAHMIN_SORU', cid), il=il, il_bel=H.belirtme(il)) + sec('ABONE', cid, 'a')
    if len(iller) == 2:
        a, b = iller
        ta, tb = H.tamlayan(a), H.tamlayan(b)
        c = kalip_doldur(sec('IKI_IL', cid), a=a, b=b, a_da=f'{ta} {_da(ta)}', b_da=f'{tb} {_da(tb)}')
        return c + sec('ABONE', cid, 'a')
    if not iller:
        ad = G.il_adaylar(metin)   # cihan 21 Ara: iki ile eşit yakınsa sayma, sor
        if ad:
            return kalip_doldur(sec('IKI_ADAY', cid), a_bel=H.belirtme(ad[0]), b_bel=H.belirtme(ad[1]))
    if len(iller) != 1:
        return None
    il = iller[0]
    v = dict(il=il, IL=il.replace('i', 'İ').upper(), den=H.cikma(il), il_in=H.tamlayan(il),
             lezzet=H.ILLER_LEZZET.get(il, 'gönlü gibi geniş'))
    harfler = [ch for ch in metin if ch.isalpha()]
    yine = il in onceki_iller
    if yine:
        bas = sec('TEKRAR', cid)
    elif re.search(r'([^\W\d_])\1\1', metin):
        bas = sec('UZATMA', cid)
    elif len(harfler) >= 4 and all(ch.isupper() for ch in harfler):
        bas = sec('BAGIRMA', cid)
    else:
        ozel = _il_havuz_cevabi(il, cid)
        if ozel:
            # Hazır cümle oyu zaten anıyorsa "Kaydettim..." kapanışı eklenmez (tekrar olmasın).
            kap = '' if re.search(r'\boy|defter|yazdım|sayıldı|emanet', ozel, re.I) else ' ' + kalip_doldur(sec('KAPANIS', cid, 'k'), il_in=H.tamlayan(il), yine='')
            return ozel + kap + sec('ABONE', cid, 'a')
        bas = sec('BASLANGIC', cid)
    return (kalip_doldur(bas, **v) + ' ' + kalip_doldur(sec('KAPANIS', cid, 'k'), il_in=H.tamlayan(il), yine=' yine' if yine else '')
            + sec('ABONE', cid, 'a'))


def efsane_cevabi(metin, cid, kisi, t, ham):
    if '?' in metin and len(metin) > 40:
        return None
    a = E.ayar()
    h = E.hafta_bul(a, t.strftime('%Y-%m-%dT%H:%M:%S'))
    if not h:
        return None
    no = E.oy_coz(metin, h.get('adaylar', []))
    if not no:
        # cihan 16 Ara: isim tekse kabul; birden çok adaya uyuyorsa karışıklık olmasın, rakam yazmasını iste
        es = sorted(E.isim_eslesen(metin, h.get('adaylar', [])))
        if len(es) > 1:
            secenek = ' mi, '.join(f"{h['adaylar'][i - 1]} ({i})" for i in es[:3]) + ' mi'
            return kalip_doldur(sec('EFSANE_BELIRSIZ', cid), secenek=secenek)
        return None
    gun_ = t.strftime('%Y-%m-%d')   # günde 1 oy (16 Ara): aynı gün önceki oyu varsa tekrar
    onceki = sorted((r for r in ham if r['kisi'] == kisi and str(r['hafta']) == str(h['hafta']) and r['zaman'][:10] == gun_),
                    key=lambda r: r['zaman'])
    if onceki and onceki[0]['cid'] != cid:
        ilk = int(onceki[0]['no'])
        return kalip_doldur(sec('EFSANE_TEKRAR', cid), ad=h['adaylar'][ilk - 1])
    kp = datetime.datetime.fromisoformat(h['kapanis'])
    gun = ['Pazartesi', 'Salı', 'Çarşamba', 'Perşembe', 'Cuma', 'Cumartesi', 'Pazar'][kp.weekday()]
    return kalip_doldur(sec('EFSANE', cid), no=no, ad=h['adaylar'][no - 1], mevki=h['mevki'].lower(), kapanis=f'{gun} gece 24:00\'e') + sec('ABONE', cid, 'a')


ABONE_DOSYA = V / 'izleme' / 'aboneler.json'
ABONE_TESEKKUR = True   # cihan 21 Ara


def aboneler(tok):
    """Aboneliği herkese açık abonelerin özet kimlikleri (gün başına 1 kez API'den, yoksa önbellekten). Hata olursa boş küme."""
    bugun = datetime.datetime.now(TZ).strftime('%Y-%m-%d')
    try:
        d = json.loads(ABONE_DOSYA.read_text(encoding='utf-8'))
        if d.get('gun') == bugun:
            return set(d.get('ozet', []))
    except Exception:
        d = {}
    try:
        ozet, pt = set(), None
        for _ in range(40):
            r = yt(tok, 'subscriptions', part='subscriberSnippet', mySubscribers='true', maxResults=50,
                   **({'pageToken': pt} if pt else {}))
            for it in r.get('items', []):
                cid = (it.get('subscriberSnippet') or {}).get('channelId')
                if cid:
                    ozet.add(hashlib.sha256(cid.encode()).hexdigest()[:16])
            pt = r.get('nextPageToken')
            if not pt:
                break
        ABONE_DOSYA.parent.mkdir(exist_ok=True)
        ABONE_DOSYA.write_text(json.dumps({'gun': bugun, 'sayi': len(ozet), 'ozet': sorted(ozet)}, indent=0), encoding='utf-8')
        print('aboneler (herkese açık):', len(ozet))
        return ozet
    except Exception as e:
        print('abone listesi alınamadı:', str(e)[:150])
        return set(d.get('ozet', []))


ABONE_DEDI_RE = re.compile(r'(?<![a-z])abone(y[iı]m|y[iı]z|n[iı]z[iı]m|\s*oldu[mk]|\s*olmustum|\s*oldum)')


def _abone_sonlari():
    return H.ABONE + (SEC.liste('ABONE') if SEC and SEC.oyun else [])


def abone_uyarla(cevap, cid, tur, gizli=False):
    """Abone olan kişinin cevabındaki 'abone ol' kancasını teşekkür + arkadaş çağrısıyla değiştirir.
    gizli: listede görünmeyen ama 'aboneyim' diyen kişi (gizli aboneleri göremediği için özür)."""
    son = 'ABONE_GIZLI' if gizli else 'ABONE_TESEKKUR'
    if tur == 'tkm':
        return ('Evetini saydım evladım!' + sec(son, cid, 't')) if gizli else sec('TKM_ABONE', cid, 't')
    for a in _abone_sonlari():
        if cevap.endswith(a):
            return cevap[:-len(a)] + sec(son, cid, 't')
    return cevap + sec(son, cid, 't') if gizli else cevap


RUTBE_ORAN = 4      # düz tek-il cevaplarının 4'te 1'i
RUTBE_AZAMI = 240   # harf; cevap uzun duvara dönmesin
_rutbe_tur = set()  # bu turda giden rütbe cümleleri (YouTube + Instagram birlikte): aynı cümle iki kez gitmez


_rutbe_gun = None   # rutbe_site.gunler(); okunamazsa {} (kişiye özel cümle yazılmaz)


def yarin_rutbe(p, ad, bugun):
    """Bugünü kayıtta olan kişi yarın bir üst rütbede mi görünecek? Rütbe adı ya da None. Hesap sitedekiyle aynı (dünün sonuna kadar)."""
    global _rutbe_gun
    try:
        import rutbe_site as R
        if _rutbe_gun is None:
            _rutbe_gun = {}
            _rutbe_gun = R.gunler()
        f = V / 'oylar' / 'gizli-ad.txt'
        if f.exists() and R.yalin(ad).lower() in {R.yalin(s.split(':', 1)[-1]).lower() for s in f.read_text(encoding='utf-8-sig').splitlines()}:
            return None
        z = _rutbe_gun.get((p, R.ozet(ad)), ())
        n = sum(x < bugun for x in z)
        return R.AD[R.sira(n + 1)] if n and bugun in z and R.sira(n + 1) > R.sira(n) else None
    except (Exception, SystemExit) as e:
        print('rütbe hesabı yok, genel cümlede kalındı:', type(e).__name__)
        return None


RUTBE_ACIK = ('bulusuyor', 'rutbe')   # öbür oyunlarda yalnız kendi RUTBE cümleleri yazılmışsa


def _rutbe_L(ad):
    if not (SEC and SEC.acik and SEC.oyun):
        return getattr(H, ad)
    return SEC.liste(ad) if SEC.oyun in RUTBE_ACIK else SEC.liste(ad, [])


def rutbe_hatirlat(cevap, metin, cid, ayni_gun, yarin=None, tek_il=True):
    """Kısa, düz cevabın sonuna arada bir rütbe hatırlatması; abone hatırlatmasının YERİNE geçer, ikisi birden olmaz.
    yarin: kişinin yarın görünecek yeni rütbesi (yarin_rutbe); varsa orana bakılmaz, kişiye özel cümle yazılır.
    tek_il: yorum yalnız bir il adıysa (harita). Göndermeden hemen önce çağrılır; uymayan her durumda cevap olduğu gibi döner."""
    if '?' in metin or len(metin.split()) > 4 or ABONE_DEDI_RE.search(G.kat(metin)):
        return cevap
    if tek_il:
        iller, tahmin = G.iller_bul_esnek(metin)
        if tahmin or len(iller) != 1:
            return cevap
    ozel = list(_rutbe_L('RUTBE_YARIN')) if yarin and ayni_gun else []
    if not ozel and int(hashlib.sha256((cid + 'rk').encode()).hexdigest(), 16) % RUTBE_ORAN:
        return cevap
    son = next((a for a in _abone_sonlari() if cevap.endswith(a)), None)
    if son is None and tek_il:
        return cevap
    govde = cevap[:-len(son)] if son else cevap
    if '?' in govde or re.search(r'abone|rütbe|\bzil', govde, re.I):
        return cevap
    bos = lambda L: [r for r in L if r not in _rutbe_tur]
    liste = bos(ozel) or bos(_rutbe_L('RUTBE') + (_rutbe_L('RUTBE_BUGUN') if ayni_gun else []))
    if not liste:
        return cevap
    r = sec(liste, cid, 'r')
    if govde[-1:].isalpha():   # noktasız biten cümleye yapışmasın
        govde += '.'
    yeni = govde + (kalip_doldur(r, r=yarin) if yarin else r)
    if len(yeni) > RUTBE_AZAMI or not H.cevap_temiz_mi(yeni) or not temiz_mi(yeni):
        return cevap
    _rutbe_tur.add(r)
    if son and SEC:
        SEC.vazgec(son)
    return yeni


KISI_DOSYA = V / 'izleme' / 'cevaplanan-kisiler.json'
PENCERE_SAAT = (16, 17, 18)   # cihan 21 Ara: 16:00-19:00 TSI yogun saatler
PENCERE_AZAMI = 20            # pencerede saatte en fazla cevap
PENCERE_PAY = 2000            # 11:00-16:00 arasi bu kadar birim pencereye ayrilir (gunduz siniri 5.000)
SABAH_SAAT = (8, 9)           # cihan 1 Oca 2027: 08:00-10:00 TSI saatlik 10 ve gunluk 7.000 siniri yok (kota 11:00'de yenilenir)
SABAH_ESIK = 9700             # 10.000'in son 300'u 09:00 ve 10:00 oy sayimina kalir
SADECE_ILK_CEVAP = True   # cihan 21 Ara: daha once cevap almis kisiye yeni otomatik cevap yok


def _ozet_kim(sn):
    k = (sn.get('authorChannelId') or {}).get('value') or ''
    return hashlib.sha256(k.encode()).hexdigest()[:16] if k else ''


def _bizim_cevap_var(th):
    return any((c['snippet'].get('authorChannelId') or {}).get('value') == KANAL
               for c in (th.get('replies') or {}).get('comments', []))


def canli_bizim_mi(tok, tid):
    """Göndermeden hemen önce diziye yeniden bakar: kanal bu arada (ör. Studio'dan) cevap yazmış mı? Okunamazsa True: çift yazma."""
    try:
        pt = None
        for _ in range(5):
            r = yt(tok, 'comments', part='snippet', parentId=tid, maxResults=100, textFormat='plainText', **({'pageToken': pt} if pt else {}))
            if any((c['snippet'].get('authorChannelId') or {}).get('value') == KANAL for c in r.get('items', [])):
                return True
            pt = r.get('nextPageToken')
            if not pt:
                return False
    except Exception as e:
        print('canlı bakış yapılamadı, cevap yazılmadı:', str(e)[:100])
    return True


KISI_OKUNDU = ''


def cevaplanan_kisiler(tok):
    """Kanalin daha once cevap verdigi yorum yazarlari (ozet kimlik). Dosya yoksa tum yorumlardan bir kez kurulur."""
    # cihan 27 Ara (30 gun kurali): liste haftada bir yorumlardan yeniden kurulur; yorumu silinen kisi listeden duser
    global KISI_OKUNDU
    bugun = datetime.datetime.now(TZ).strftime('%Y-%m-%d')
    gun = lambda n: (datetime.datetime.now(TZ) - datetime.timedelta(days=n)).strftime('%Y-%m-%d')
    eski, tamam = None, False
    try:
        d = json.loads(KISI_DOSYA.read_text(encoding='utf-8'))
        eski, KISI_OKUNDU = set(d.get('ozet', [])), d.get('okundu') or '2026-12-26'
        if KISI_OKUNDU > gun(7):
            return eski
    except Exception:
        pass
    ozet, pt = set(), None
    try:
        for _ in range(200):
            r = yt(tok, 'commentThreads', part='snippet,replies', allThreadsRelatedToChannelId=KANAL, maxResults=100,
                   textFormat='plainText', **({'pageToken': pt} if pt else {}))
            for th in r.get('items', []):
                if _bizim_cevap_var(th):
                    o = _ozet_kim(th['snippet']['topLevelComment']['snippet'])
                    if o:
                        ozet.add(o)
            pt = r.get('nextPageToken')
            if not pt:
                tamam = True
                break
        print('daha önce cevaplanan kişi (yeniden okundu):', len(ozet), '| önceki:', len(eski or ()))
    except Exception as e:
        print('cevaplanan kişiler kurulamadı:', str(e)[:150])
    if tamam and eski and len(ozet) < len(eski) * .8 and KISI_OKUNDU > gun(21):
        print('::warning::cevaplanan kişiler: yeniden okumada çok eksik çıktı, eski liste kullanılıyor'); return eski
    if tamam:
        KISI_OKUNDU = bugun
        return ozet
    if eski is not None and KISI_OKUNDU > gun(21):
        return eski          # okunamadı: eldeki liste en çok 21 gün kullanılır
    return None              # kime cevap verildiği bilinmiyor


def kisileri_yaz(ozet):
    KISI_DOSYA.parent.mkdir(exist_ok=True)
    KISI_DOSYA.write_text(json.dumps({'okundu': KISI_OKUNDU, 'sayi': len(ozet), 'ozet': sorted(ozet)}, indent=0), encoding='utf-8')


TKM_OYUN = {'IgEgyJfMHNs'}   # cihan 22 Ara: TKM oyun videoları (başlıkta 'taş kağıt makas' geçenler de)
TKM_GUN = 7                  # TKM oyun paylaşımları 7 gün takip edilir
TKM_EL_AD = {'tas': 'Taş', 'kagit': 'Kağıt', 'makas': 'Makas'}


def tkm_mu(baslik, vid=''):
    b = G.kat(baslik or '')
    return vid in TKM_OYUN or ('tas' in b and 'kagit' in b and 'makas' in b) or 'taskagitmakas' in b.replace(' ', '').replace('-', '')


YILBASI_VIDEO = {'MRianTcqc_I', 'l9urg-KXY_4', 'WZdCfL8ikiY', 'iVqaXWIU7Sc', 'GGETlHst33c'}   # cihan 23 Ara: yılbaşı duyurusu + 4 kısa


def yilbasi_mu(baslik, vid=''):
    return vid in YILBASI_VIDEO or 'yilbasi' in G.kat(baslik or '')


def oyun_adi(baslik, vid=''):
    """Videonun kalıp havuzu (kalip.OYUNLAR)."""
    if E.efsane_mi(baslik):
        return 'efsane11'
    if tkm_mu(baslik, vid):
        return 'tkm'
    if X.bu_mu(baslik):
        return 'canavar'
    if yilbasi_mu(baslik, vid):
        return 'yilbasi'
    return 'rutbe' if 'rutbe' in G.kat(baslik or '') else 'bulusuyor'


def yilbasi_cevabi(metin, cid, abone=False):
    """Tek il yazan yoruma yılbaşına özel cevap; diğerleri (soru, iki il, tahmin) normal yoldan gider."""
    if len(metin) > 90 or '?' in metin:
        return None
    iller, tahmin = G.iller_bul_esnek(metin)
    if tahmin or len(iller) != 1:
        return None
    il = iller[0]
    return kalip_doldur(sec('YILBASI_ABONE' if abone else 'YILBASI', cid, 'yb'), il=il, den=H.cikma(il), il_in=H.tamlayan(il), da=_da(il))


DEV_SON = 8   # aynı videoda son kaç cevabın cümlesi yeniden seçilmesin


def dev_bolge():
    """Devin oturduğu bölge: ((-nin, -ye) ya da None, illeri). Oyunun kendi verisinden; okunamazsa (None, ())."""
    try:
        b = json.loads((X.EK.D / 'ayar.json').read_text(encoding='utf-8'))['bolgeler'][-1]
        return H.BOLGE_EK.get(re.sub(r'[^a-z]', '', G.kat(b['ad']))), tuple(X.EK.ILLER.get(b['id'], ()))
    except Exception:
        return None, ()


def _dl(ad):
    return SEC.liste(ad) if SEC and SEC.acik and SEC.oyun else getattr(H, ad)


def dev_cevabi(metin, cid, son, abone=False, hatirlat=True, bolge=None):
    """Oyun videosu cevabının metni. Yemek yazdıysa YEMEK, devin bölgesindense EV, başka bölgedense DESTEK; hepsine HERKES eklenir.
    son: bu videodaki cevaplarımız (eskiden yeniye); seçilen cümle sonuna eklenir. abone: 'abone ol' geçen cümle seçilmez.
    hatirlat: yemek yazmayana sonunda yemek hatırlatılır (bugün başka yorumda yazdıysa False)."""
    ek, ev = bolge or dev_bolge()
    iller = G.iller_bul_esnek(X.haritaya(metin))[0]
    yemek = X.EK.coz(metin)
    if yemek:
        ozel = _dl('DEV_YEMEK')
    elif iller and ev:
        ozel = _dl('DEV_EV') if any(i in ev for i in iller) else _dl('DEV_DESTEK')
    else:
        ozel = []
    L = [c for c in ozel + _dl('DEV_HERKES') if (ek or '{' not in c) and not (abone and 'abone ol' in c.lower())
         and (yemek or not re.search('abone ol|çağır,', c.lower()))]
    L = [kalip_doldur(c, NIN=ek[0], YE=ek[1]) if ek else c for c in L]
    sira = {c: max((i for i, s in enumerate(son) if s.startswith(c)), default=-1) for c in L}   # en son ne zaman kullanıldı
    yeni = [c for c in L if sira[c] < max(0, len(son) - DEV_SON)]   # hiç kullanılmamış (-1) her zaman aday
    c = sec(yeni, cid, 'dv') if yeni else min(L, key=sira.get)
    if hatirlat and not yemek:   # en uzun süredir kullanılmayan hatırlatma
        en = {x: max((i for i, s in enumerate(son) if x in s), default=-1) for x in _dl('DEV_HATIRLAT')}
        c += ' ' + sec([x for x in en if en[x] == min(en.values())], cid, 'dh')
    son.append(c)
    return c


from collections import defaultdict
_TKM_TURLAR = None


def tkm_tur_no(z):
    """Yorum zamanının (ISO) TKM turu: sayımla aynı ölçü (tkm_tur.turlar). Ayar okunamazsa TSİ günü."""
    global _TKM_TURLAR
    zz = zaman(z).isoformat(timespec='seconds')
    try:
        if _TKM_TURLAR is None:
            import tkm_tur as TT
            ayar = json.loads((TT.D / 'ayar.json').read_text(encoding='utf-8'))
            _TKM_TURLAR = TT.turlar(ayar, datetime.datetime.now(TZ).isoformat(timespec='seconds'))
        t = next((t['tur'] for t in _TKM_TURLAR if (not t['bas'] or t['bas'] < zz) and zz <= t['bit']), None)
        if t is not None:
            return t
    except Exception:
        _TKM_TURLAR = []
    return 999   # tur bilinmiyor: birleştirme serbest


def tkm_kararlar(L):
    """Bir kişinin bir platformda bir TURDAKİ yorumları [(cid, zaman, metin)] -> {cid: (tip, il, el) ya da None}.
    Sayımın kendisi kullanılır (tkm_tur.coz + oylari_cikar, cihan 22 Ara): tek yorumda il+el = oy; ayrı yazılan tek il ve
    tek el birleşir; birden çok il yazan belirsizdir (cevap yok, elle)."""
    import tkm_tur as TT
    L = sorted(L, key=lambda x: x[1])
    tur = tkm_tur_no(L[0][1]) if L else 0
    yy, par = [], {}
    for cid, z, m in L:
        i, e = TT.coz(m); par[cid] = (i, e)
        yy.append(dict(iller=i, eller=e, platform='p', kisi_ozet='k', ad='', zaman=z, video=cid, tur=tur))
    oylar, belirsiz = TT.oylari_cikar(yy)
    oy = oylar[0] if oylar else None   # sayılan: ilk oy
    out = {}
    for cid, z, m in L:
        i, e = par[cid]
        if len(i) > 1 or len(e) > 1 or belirsiz:
            out[cid] = None   # elle
        elif oy and cid == oy['video']:
            out[cid] = ('birlesti' if oy['birlesik'] else 'tam', oy['il'], oy['el'])
        elif oy and oy['birlesik'] and z <= oy['zaman'] and (i or e):
            out[cid] = ('birlesti', oy['il'], oy['el'])
        elif oy:
            out[cid] = ('tekrar', oy['il'], oy['el'])
        elif i and e:
            out[cid] = None
        elif i:
            out[cid] = ('il', i[0], None)
        elif e:
            out[cid] = ('el', None, e[0])
        else:
            out[cid] = ('genel', None, None)
    return out


def tkm_cevabi(metin, cid, karar):
    """TKM oyun yorumu cevabı. Hamiyet'in eli ve sonuç ASLA söylenmez. Soru, uzun yorum, belirsiz: None (elle)."""
    if not karar or '?' in metin or len(metin) > 120:
        return None
    if karar[0] == 'genel' and re.search(r'(?<![a-z])eve+t+(?![a-z])', G.kat(metin)):
        return None   # EVET yorumu: tkm_evet.py'nin EVET cevabı kalsın
    tip, il, el = karar
    el = TKM_EL_AD.get(el, el)
    v = dict(il=il or '', il_in=H.tamlayan(il) if il else '', den=H.cikma(il) if il else '', el=el or '', el_i=(el or '') + "'ı")
    L = {'tam': 'TKM_IL_EL', 'birlesti': 'TKM_BIRLESTI', 'tekrar': 'TKM_TEKRAR', 'il': 'TKM_IL_ELSIZ',
         'el': 'TKM_EL_ILSIZ', 'genel': 'TKM_GENEL'}[tip]
    return kalip_doldur(sec(L, cid), **v)


def kendi_mi(sn):
    """Kanalın (Hamiyet'in) kendi yazdığı hiçbir şeye cevap verilmez (cihan 23:52). Kanal kimliği eksik gelse bile
    ad ya da Hamiyet'in imza cümleleri yakalanır."""
    if (sn.get('authorChannelId') or {}).get('value') == KANAL:
        return True
    ad = G.kat((sn.get('authorDisplayName') or '').lstrip('@'))
    if ad.replace(' ', '') in ('illeryarisiyor', 'illeryarisiyor'):
        return True
    m = G.kat(sn.get('textOriginal') or sn.get('textDisplay') or '')
    return any(x in m for x in ('kaydettim, yarinki iller bulusuyor', 'adin olacak', 'evladim', 'hamiyet teyze'))


def calis(deneme=False):
    tok = token()
    if not tok:
        print('YT kimliği yok (YT_REFRESH_TOKEN gizli anahtarı eklenmemiş): cevap verilmedi')
        return
    print('kota kontrolü: kota kaydı okunamadı, YouTube cevabı yazılmaz' if K.toplam() is None else f'kota kontrolü: bugün {K.toplam()}')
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
    baslik, yayin = {}, {}
    for i in range(0, len(vids), 50):
        for v in yt(tok, 'videos', part='snippet', id=','.join(vids[i:i + 50])).get('items', []):
            baslik[v['id']] = v['snippet']['title']
            yayin[v['id']] = zaman(v['snippet']['publishedAt'])
    pay_esik = simdi - datetime.timedelta(hours=PAYLASIM_SAAT)
    ham = E.oku()
    bugun = simdi.strftime('%Y-%m-%d')
    gunler = {}  # (kişi, il) -> oy verdiği günler ("yine geldin": bu yorumun gününden ÖNCE oy vermişse)
    for r in G.oku(G.O / 'pc.csv') + G.oku(G.O / 'yt-api.csv'):
        gunler.setdefault((r['kisi'], r['il']), set()).add(r.get('zaman', '')[:10])
    verilen = set()  # aynı kişiye aynı gün aynı il için tek cevap (daha önceki turlarda cevaplananlar dahil)
    for th in threads:
        sn0 = th['snippet']['topLevelComment']['snippet']
        if any((c['snippet'].get('authorChannelId') or {}).get('value') == KANAL for c in (th.get('replies') or {}).get('comments', [])) \
                or th['snippet'].get('totalReplyCount', 0) > len((th.get('replies') or {}).get('comments', [])):
            verilen.add((G.ozet((sn0.get('authorDisplayName') or '').strip()),
                         ('ek-oyun',) if X.bu_mu(baslik.get(th['snippet'].get('videoId'), '')) else
                         tuple(G.iller_bul_esnek(sn0.get('textOriginal') or '')[0]), zaman(sn0['publishedAt']).strftime('%Y-%m-%d')))
    dev_son = {}   # video -> oyun videosundaki cevaplarımız, eskiden yeniye
    for c in sorted((c for th in threads if X.bu_mu(baslik.get(th['snippet'].get('videoId'), ''))
                     for c in (th.get('replies') or {}).get('comments', [])
                     if (c['snippet'].get('authorChannelId') or {}).get('value') == KANAL), key=lambda c: c['snippet']['publishedAt']):
        dev_son.setdefault(c['snippet'].get('videoId'), []).append(c['snippet'].get('textOriginal') or c['snippet'].get('textDisplay') or '')
    dev_yedi = set()   # (yazar, gün): oyun videolarında o gün yemek yazmış olanlar
    for th in threads:
        s0 = th['snippet']['topLevelComment']['snippet']
        if X.bu_mu(baslik.get(th['snippet'].get('videoId'), '')) and X.EK.coz(s0.get('textOriginal') or ''):
            dev_yedi.add((_ozet_kim(s0), zaman(s0['publishedAt']).date()))
    global SEC
    SEC = KS.Secici(simdi)
    yapilan, atlanan = [], 0
    kisi_set = cevaplanan_kisiler(tok) if SADECE_ILK_CEVAP else set()
    if kisi_set is None:
        if KISI_DOSYA.exists():
            KISI_DOSYA.unlink()
        print('yanıt: kime cevap verildiği okunamadı, bu tur YouTube cevabı yok'); return
    for th in threads:   # bu turda gorulen, kanalin cevap verdigi diziler de kayda girer
        if _bizim_cevap_var(th):
            o = _ozet_kim(th['snippet']['topLevelComment']['snippet'])
            if o:
                kisi_set.add(o)
    ilk_atlanan = canli_atlanan = 0
    pencere = simdi.hour in PENCERE_SAAT
    tavan = PENCERE_AZAMI if pencere else AZAMI
    kota_esik = KOTA_ESIK - PENCERE_PAY if 11 <= simdi.hour < PENCERE_SAAT[0] else KOTA_ESIK
    gece = simdi.hour >= 19 or simdi.hour < 11   # cihan 21 Ara: kota artarsa 19:00 sonrasi eski kisilere de
    kalan_saat = ((11 - simdi.hour) % 24) or 1
    donen_tavan = max(0, int((KOTA_ESIK - (KOTA_ESIK if K.toplam() is None else K.toplam())) / 50 / kalan_saat)) if gece else 0
    sabah = simdi.hour in SABAH_SAAT
    saat_sinir = YT_SAATLIK
    if sabah:   # kalan kota bitene kadar; eski kisiye de cevap, ama turda kisi basina tek
        kota_esik, saat_sinir, donen_tavan = SABAH_ESIK, AZAMI, AZAMI
    sabah_kisi = set()
    donen = 0
    # cihan 21 Ara: daha once cevap yazilan yorum kimlikleri (otomatik + elle push edilenler); YouTube listesi gec gosterebilir
    kayit = G.oku(LOG) if LOG.exists() else []
    log_cid = {r.get('cid') for r in kayit}
    saatte = sum((r.get('zaman') or '').startswith(simdi.strftime('%Y-%m-%dT%H:')) for r in kayit)   # bu saat içinde önceki turda gidenler
    abone_set = aboneler(tok) if ABONE_TESEKKUR else set()
    # cihan 18 ve 27 Ara: EN YENİ yorum önce (TKM dahil); sınıra sığmayanlar sonraki saat (paylaşım 24 saatten yeniyse) cevaplanır
    _tkm = lambda x: tkm_mu(baslik.get(x['snippet'].get('videoId', ''), ''), x['snippet'].get('videoId', ''))
    tkm_sayi = 0
    tkm_grup = defaultdict(list)   # (yazar, tur) -> yorumlar: TÜM TKM videoları birlikte (sayımla aynı ölçü)
    for x in threads:
        if _tkm(x):
            s0 = x['snippet']['topLevelComment']['snippet']
            a0 = (s0.get('authorChannelId') or {}).get('value') or s0.get('authorDisplayName') or ''
            tkm_grup[(a0, tkm_tur_no(s0['publishedAt']))].append((x['snippet']['topLevelComment']['id'], s0['publishedAt'], s0.get('textOriginal') or ''))
    tkm_karar = {}
    for L in tkm_grup.values():
        tkm_karar.update(tkm_kararlar(L))
    for th in sorted(threads, key=lambda x: x['snippet']['topLevelComment']['snippet']['publishedAt'], reverse=True):
        if saatte + len(yapilan) >= saat_sinir:
            print(f'YouTube cevapları durdu: bu saat {saatte + len(yapilan)} / {saat_sinir}'); break
        if not K.yazabilir(50, kota_esik):   # GitHub + bilgisayar toplamı
            print('YouTube cevapları durdu: günlük toplam', K.toplam(), '/', kota_esik); break
        _vid = th['snippet'].get('videoId', '')
        tkm = _tkm(th)   # cihan 22 Ara: TKM oyun videosunda her yoruma cevap
        if not tkm and len(yapilan) - tkm_sayi >= tavan:
            continue
        if tkm and yayin.get(_vid, simdi) >= simdi - datetime.timedelta(days=TKM_GUN):
            pass
        elif yayin.get(_vid, simdi) < pay_esik and not (_vid in UZUN_TAKIP and not EVET_BAYRAK.exists()):
            continue   # 24 saatten eski paylaşım: cevap yok
        ust = th['snippet']['topLevelComment']
        sn = ust['snippet']
        t = zaman(sn['publishedAt'])
        if t < esik or kendi_mi(sn):
            continue
        if ust['id'] in log_cid:
            continue
        cevaplar = (th.get('replies') or {}).get('comments', [])
        if any((c['snippet'].get('authorChannelId') or {}).get('value') == KANAL for c in cevaplar):
            continue
        if sabah and not tkm and _ozet_kim(sn) in sabah_kisi:
            continue
        if SADECE_ILK_CEVAP and not pencere and not tkm and _ozet_kim(sn) in kisi_set:
            if gece and donen < donen_tavan:
                donen += 1   # gece: kalan kota payi icinde eski kisiye de cevap
            else:
                ilk_atlanan += 1
                continue   # cihan 21 Ara: bu kisiye daha once cevap verildi
        metin = sn.get('textOriginal') or sn.get('textDisplay') or ''
        if th['snippet'].get('totalReplyCount', 0) > len(cevaplar):
            if deneme:
                print(f'[ELLE] uzun dizi | {t:%d.%m %H:%M} | {metin[:80]!r}')
            continue  # uzun dizi: elle bakılır
        if not temiz_mi(metin):
            atlanan += 1
            if deneme:
                print(f'[ELLE] hassas kelime | {t:%d.%m %H:%M} | {metin[:80]!r}')
            continue
        vid = th['snippet'].get('videoId', '')
        kisi = G.ozet((sn.get('authorDisplayName') or '').strip())
        SEC.basla(oyun_adi(baslik.get(vid, ''), vid), 'yt', vid)
        if E.efsane_mi(baslik.get(vid, '')):
            cevap, tur = efsane_cevabi(metin, ust['id'], kisi, t, ham), 'efsane11'
        elif tkm:
            cevap, tur = tkm_cevabi(metin, ust['id'], tkm_karar.get(ust['id'])), 'tkm-oyun'
            if not cevap and vid and (tkm_karar.get(ust['id']) or ('',))[0] == 'genel':   # EVET yorumu: eski EVET cevabı
                import tkm_evet as TK
                if vid in TK.YT_VIDEOLAR and TK.evet_mi(metin):
                    cevap, tur = TK.sec(ust['id']), 'tkm'
        elif X.bu_mu(baslik.get(vid, '')):   # ek oyun: aynı kişiye günde tek cevap
            anahtar = (kisi, ('ek-oyun',), t.strftime('%Y-%m-%d'))
            if anahtar in verilen:
                continue
            cevap, tur = X.EK.cevap(metin, ust['id'], sec, H), 'ek-oyun'   # kime cevap verileceğini oyun söyler, metni aşağıda
            if cevap:
                verilen.add(anahtar)
        else:
            g = t.strftime('%Y-%m-%d')
            iller = G.iller_bul_esnek(metin)[0]
            anahtar = (kisi, tuple(iller), g)
            if anahtar in verilen:
                continue  # aynı kişi aynı gün aynı ili tekrar yazmış: bir cevap yeter
            once = {il for il in iller if any(d < g for d in gunler.get((kisi, il), ()))}
            cevap, tur = il_cevabi(metin, ust['id'], kisi, once), 'il'
            if cevap:
                verilen.add(anahtar)
            elif vid:   # 18 Ara TKM: EVET yorumu da aynı en-yeni-önce sırada cevaplanır (sayım tkm_evet.py'de)
                import tkm_evet as TK
                if vid in TK.YT_VIDEOLAR and TK.evet_mi(metin):
                    cevap, tur = TK.sec(ust['id']), 'tkm'
        yazar = (sn.get('authorChannelId') or {}).get('value') or ''
        abone_mi = bool(yazar) and hashlib.sha256(yazar.encode()).hexdigest()[:16] in abone_set
        dedi = bool(ABONE_DEDI_RE.search(G.kat(metin)))
        if cevap and tur == 'il' and yilbasi_mu(baslik.get(vid, ''), vid):
            yb = yilbasi_cevabi(metin, ust['id'], abone_mi or dedi)
            if yb:
                cevap, tur = yb, 'yilbasi'
        if cevap and tur == 'ek-oyun':
            cevap = dev_cevabi(metin, ust['id'], dev_son.setdefault(vid, []), abone_mi or dedi,
                               (_ozet_kim(sn), t.date()) not in dev_yedi and (abone_mi or not dedi))
        if tur == 'yilbasi':
            pass
        elif cevap and abone_mi:
            cevap = abone_uyarla(cevap, ust['id'], tur)
        elif cevap and dedi:
            cevap = abone_uyarla(cevap, ust['id'], tur, gizli=True)
        elif not cevap and dedi and len(metin) <= 120 and '?' not in metin:
            cevap, tur = sec('ABONE_TEK' if abone_mi else 'ABONE_GIZLI_TEK', ust['id'], 't'), 'abone'
        if not cevap or not H.cevap_temiz_mi(cevap):
            atlanan += 1
            if deneme:
                print(f'[ELLE] otomatik cevap yok | {t:%d.%m %H:%M} | {metin[:80]!r}')
            continue
        # cihan 27 Ara: cevaplar önce Studio'dan; listeden sonra yazılmış olabilir, son anda canlı bak (dizi başına 1 birim)
        bak = [th['id']]
        if SADECE_ILK_CEVAP and not pencere and not tkm and _ozet_kim(sn) and _ozet_kim(sn) not in kisi_set:
            bak += [x['id'] for x in threads if x['id'] != th['id'] and _ozet_kim(x['snippet']['topLevelComment']['snippet']) == _ozet_kim(sn)][:5]
        if any(canli_bizim_mi(tok, i) for i in bak):
            canli_atlanan += 1
            continue
        if tur in ('il', 'efsane11', 'tkm-oyun', 'ek-oyun', 'yilbasi') and not abone_mi and not dedi:
            cevap = rutbe_hatirlat(cevap, metin, ust['id'], t.date() == simdi.date(),
                                   yarin_rutbe('yt', sn.get('authorDisplayName') or '', simdi.date().isoformat()), tur == 'il')
        if deneme:
            print(f'[DENEME] {tur} | {vid} | yorum: {metin[:60]!r}\n          -> {cevap}')
        else:
            yt(tok, 'comments', govde={'snippet': {'parentId': th['id'], 'textOriginal': cevap}}, part='snippet')
        SEC.gitti()
        if not deneme:
            SEC.yaz()   # her cevaptan sonra: tur yarıda kesilirse de kayıt durur
        yapilan.append({'zaman': simdi.strftime('%Y-%m-%dT%H:%M:%S'), 'cid': ust['id'], 'video': vid, 'tur': tur})
        if not deneme:   # hemen yazılır: tur yarıda kesilse de saatlik sayım ve 'cevap verildi' kaydı eksik kalmaz
            yeni = not LOG.exists()
            with open(LOG, 'a', encoding='utf-8', newline='') as f:
                w = csv.DictWriter(f, fieldnames=['zaman', 'cid', 'video', 'tur'])
                if yeni:
                    w.writeheader()
                w.writerow(yapilan[-1])
        tkm_sayi += tur == 'tkm-oyun'
        if _ozet_kim(sn):
            kisi_set.add(_ozet_kim(sn)); sabah_kisi.add(_ozet_kim(sn))
    if SADECE_ILK_CEVAP and not deneme:
        kisileri_yaz(kisi_set)
    print(f'yanıt: daha önce cevap almış {ilk_atlanan} kişinin yorumu atlandı (sadece ilk cevap kuralı); son anda kanal cevabı görülen: {canli_atlanan}')
    print(f'yanıt: {len(threads)} yorum dizisi okundu, {len(yapilan)} cevap {"(deneme, gönderilmedi)" if deneme else "gönderildi"}, '
          f'{atlanan} yorum elle bakılmak üzere atlandı')


def ig_calis(deneme=False, azami=10000, sure_saat=None):
    """Instagram (@illeryarisiyor.ai) Reels yorumları: YouTube ile AYNI kurallar ve AYNI Hamiyet dili (cihan 16 Ara 06:52).
    Kimlik: IG_TOKEN + IG_ID (GitHub gizli anahtarları) ya da IG_TOKEN_DOSYA (bilgisayardaki token.json)."""
    tok, igid = os.environ.get('IG_TOKEN'), os.environ.get('IG_ID')
    if not tok and os.environ.get('IG_TOKEN_DOSYA'):
        t = json.loads(Path(os.environ['IG_TOKEN_DOSYA']).read_text(encoding='utf-8'))
        if t.get('ig_kullanici', '').startswith('illeryarisiyor'):
            tok, igid = t['access_token'], t['ig_id']
    if not tok or not igid:
        print('IG kimliği yok: Instagram cevabı atlandı'); return
    G_ = 'https://graph.facebook.com/v22.0/'

    def g(yol, veri=None, **p):
        p['access_token'] = tok
        req = urllib.request.Request(G_ + yol + '?' + urllib.parse.urlencode(p),
                                     data=urllib.parse.urlencode(veri).encode() if veri else None)
        return json.loads(urllib.request.urlopen(req, timeout=60).read())
    kendi = (g(igid, fields='username').get('username') or '').lower()
    if not kendi.startswith('illeryarisiyor'):
        print('YANLIŞ HESAP, Instagram cevabı yapılmadı:', kendi); return
    simdi = datetime.datetime.now(TZ)
    esik = simdi - datetime.timedelta(hours=sure_saat or SURE_SAAT)
    ham = E.oku()
    gunler = {}
    for r in G.oku(G.O / 'ig-api.csv'):
        gunler.setdefault((r['kisi'], r['il']), set()).add(r.get('zaman', '')[:10])
    def ig_zaman(c):
        return datetime.datetime.strptime(c['timestamp'][:19], '%Y-%m-%dT%H:%M:%S').replace(tzinfo=datetime.timezone.utc).astimezone(TZ)
    hepsi = []   # (yorum, efsane_mi) — tüm Reels'lerden
    dev_son = {}   # yorum -> gönderisindeki oyun cevaplarımız
    gonderi = {}   # yorum -> gönderi
    rutbe_g = set()   # rütbe tanıtımı gönderileri
    pay_esik = simdi - datetime.timedelta(hours=PAYLASIM_SAAT)
    for m in g(f'{igid}/media', fields='id,caption,timestamp', limit=30).get('data', []):
        tkm_m = tkm_mu(m.get('caption') or '')
        ig_karar = None
        if ig_zaman(m) < (simdi - datetime.timedelta(days=TKM_GUN) if tkm_m else pay_esik):
            continue   # 24 saatten eski paylaşım (TKM oyunu 7 gün): cevap yok
        if 'rutbe' in G.kat((m.get('caption') or '').split('\n')[0]):
            rutbe_g.add(m['id'])
        ef = 'tkm' if tkm_m else E.efsane_mi((m.get('caption') or '').split('\n')[0])
        if not ef and X.bu_mu(m.get('caption')):
            ef = 'ek-oyun'
        if not ef and yilbasi_mu(m.get('caption') or ''):
            ef = 'yilbasi'
        try:
            yorumlar = G.ig_tumu(g, f"{m['id']}/comments", fields='id,text,username,timestamp,replies{id,username%s}' % (',text,timestamp' if ef == 'ek-oyun' else ''), limit=100)
        except Exception as e:
            print('yorumlar okunamadı', m['id'], e); continue
        if ef == 'ek-oyun':
            son = [r.get('text') or '' for r in sorted((r for c in yorumlar for r in (c.get('replies') or {}).get('data', [])
                                                        if (r.get('username') or '').lower() == kendi), key=lambda r: r.get('timestamp') or '')]
            dev_son.update({c['id']: son for c in yorumlar})   # aynı gönderinin yorumları aynı listeyi paylaşır
        hepsi += [(c, ef) for c in yorumlar]
        gonderi.update({c['id']: m['id'] for c in yorumlar})
    dev_yedi = {((c.get('username') or '').lower(), ig_zaman(c).date()) for c, ef in hepsi
                if ef == 'ek-oyun' and X.EK.coz(c.get('text') or '')}   # oyunda o gün yemek yazmış olanlar
    global SEC
    SEC = KS.Secici(simdi)
    adi = {}   # yorum -> oyun adı
    for c, ef in hepsi:
        adi[c['id']] = {'tkm': 'tkm', 'ek-oyun': 'canavar', 'yilbasi': 'yilbasi'}.get(ef) or ('efsane11' if ef else 'rutbe' if gonderi[c['id']] in rutbe_g else 'bulusuyor')
    # Daha önce cevapladıklarımız: aynı kişiye aynı gün aynı il için tekrar cevap verilmez
    verilen, yapilan, atlanan = set(), 0, 0
    cevapli = set()   # (kişi, gönderi): il yorumunda bir gönderide kişiye tek cevap (iki ayrı il yazsa da)
    for c, ef in hepsi:
        if any((r.get('username') or '').lower() == kendi for r in (c.get('replies') or {}).get('data', [])):
            cevapli.add((G.ozet((c.get('username') or '').strip()), gonderi[c['id']]))
            verilen.add((G.ozet((c.get('username') or '').strip()),
                         ('ek-oyun',) if ef == 'ek-oyun' else tuple(G.iller_bul_esnek(c.get('text') or '')[0]),
                         ig_zaman(c).strftime('%Y-%m-%d')))
    for c, ef in sorted(hepsi, key=lambda x: x[0]['timestamp'], reverse=True):
            if yapilan >= azami:
                break
            ad = (c.get('username') or '').strip()
            if not ad or ad.lower() == kendi:
                continue
            if any((r.get('username') or '').lower() == kendi for r in (c.get('replies') or {}).get('data', [])):
                continue   # zaten cevaplanmış
            t = ig_zaman(c)
            metin = c.get('text') or ''
            if t < esik or kendi_mi({'textOriginal': metin, 'authorDisplayName': ad}):
                continue
            if not temiz_mi(metin):
                atlanan += 1; print(f'[ELLE] hassas | {metin[:60]!r}') if deneme else None; continue
            kisi = G.ozet(ad)
            SEC.basla(adi[c['id']], 'ig', gonderi[c['id']])
            if ef == 'tkm':
                if ig_karar is None:
                    grup = defaultdict(list)
                    for c2, ef2 in hepsi:
                        if ef2 == 'tkm':
                            grup[((c2.get('username') or '').lower(), tkm_tur_no(c2['timestamp']))].append((c2['id'], c2['timestamp'], c2.get('text') or ''))
                    ig_karar = {}
                    for L in grup.values():
                        ig_karar.update(tkm_kararlar(L))
                cevap = tkm_cevabi(metin, 'ig' + c['id'], ig_karar.get(c['id']))
            elif ef == 'ek-oyun':
                anahtar = (kisi, ('ek-oyun',), t.strftime('%Y-%m-%d'))
                if anahtar in verilen:
                    continue
                cevap = X.EK.cevap(metin, 'ig' + c['id'], sec, H)
                if cevap:
                    cevap = dev_cevabi(metin, 'ig' + c['id'], dev_son[c['id']], bool(ABONE_DEDI_RE.search(G.kat(metin))),
                                       (ad.lower(), t.date()) not in dev_yedi)
                    verilen.add(anahtar)
            elif ef and ef != 'yilbasi':
                cevap = efsane_cevabi(metin, 'ig' + c['id'], kisi, t, ham)
            else:
                gg = t.strftime('%Y-%m-%d')
                iller = G.iller_bul_esnek(metin)[0]
                if (kisi, tuple(iller), gg) in verilen or (kisi, gonderi[c['id']]) in cevapli:
                    continue
                once = {il for il in iller if any(d < gg for d in gunler.get((kisi, il), ()))}
                cevap = il_cevabi(metin, 'ig' + c['id'], kisi, once)
                if cevap and ef == 'yilbasi':
                    cevap = yilbasi_cevabi(metin, 'ig' + c['id']) or cevap
                if cevap:
                    verilen.add((kisi, tuple(iller), gg)); cevapli.add((kisi, gonderi[c['id']]))
            if not cevap or not H.cevap_temiz_mi(cevap):
                atlanan += 1; print(f'[ELLE] cevap yok | {metin[:60]!r}') if deneme else None; continue
            cevap = rutbe_hatirlat(cevap, metin, 'ig' + c['id'], t.date() == simdi.date(),
                                   yarin_rutbe('ig', ad, simdi.date().isoformat()), not ef)
            if deneme:
                print(f'[DENEME-IG] {metin[:60]!r}\n          -> {cevap}')
            else:
                g(f"{c['id']}/replies", {'message': cevap})
            SEC.gitti()
            if not deneme:
                SEC.yaz()
            yapilan += 1
    print(f'instagram yanıt: {yapilan} cevap {"(deneme)" if deneme else "gönderildi"}, {atlanan} elle bakılacak')


def fb_calis(deneme=False, azami=10000, sure_saat=None):
    """Facebook sayfası "İller Yarışıyor" Reels yorumları: YouTube/Instagram ile AYNI kurallar ve AYNI Hamiyet dili (cihan 16 Ara).
    Ada hitap yok, link yok, kişi+gün+il başına tek cevap, sayfanın kendi yorumlarına cevap yok.
    Anahtar: FB_TOKEN ya da IG_TOKEN (aynı sayfa anahtarı). Cevap için pages_manage_engagement izni gerekir."""
    tok, igid = os.environ.get('FB_TOKEN') or os.environ.get('IG_TOKEN'), os.environ.get('IG_ID')
    if not tok and os.environ.get('IG_TOKEN_DOSYA'):
        t = json.loads(Path(os.environ['IG_TOKEN_DOSYA']).read_text(encoding='utf-8'))
        if t.get('ig_kullanici', '').startswith('illeryarisiyor'):
            tok, igid = t['access_token'], t['ig_id']
    if not tok:
        print('FB kimliği yok: Facebook cevabı atlandı'); return
    G_ = 'https://graph.facebook.com/v22.0/'

    def g(yol, veri=None, **p):
        p['access_token'] = tok
        req = urllib.request.Request(G_ + yol + '?' + urllib.parse.urlencode(p),
                                     data=urllib.parse.urlencode(veri).encode() if veri else None)
        return json.loads(urllib.request.urlopen(req, timeout=60).read())
    me = g('me', fields='id,name,instagram_business_account')
    if igid and (me.get('instagram_business_account') or {}).get('id') != igid:
        print('YANLIŞ SAYFA, Facebook cevabı yapılmadı'); return
    sayfa = me['id']
    simdi = datetime.datetime.now(TZ)
    esik = simdi - datetime.timedelta(hours=sure_saat or SURE_SAAT)
    ham = E.oku()
    gunler = {}
    for r in G.oku(G.O / 'fb-api.csv'):
        gunler.setdefault((r['kisi'], r['il']), set()).add(r.get('zaman', '')[:10])

    def fb_zaman(c):
        return datetime.datetime.strptime(c['created_time'][:19], '%Y-%m-%dT%H:%M:%S').replace(tzinfo=datetime.timezone.utc).astimezone(TZ)
    vids, gor = [], set()
    for yol in (f'{sayfa}/video_reels', f'{sayfa}/videos'):
        try:
            for v in g(yol, fields='id,description,created_time,status', limit=30).get('data', []):
                pt = ((v.get('status') or {}).get('publishing_phase') or {}).get('publish_time') or v.get('created_time')
                if not pt or datetime.datetime.strptime(pt[:19], '%Y-%m-%dT%H:%M:%S').replace(tzinfo=datetime.timezone.utc) < simdi - datetime.timedelta(hours=PAYLASIM_SAAT):
                    continue   # 24 saatten eski paylaşım: cevap yok
                if v['id'] not in gor:
                    gor.add(v['id']); vids.append(v)
        except Exception as e:
            print('facebook', yol.split('/')[-1], 'okunamadı:', str(e)[:150])
    hepsi = []
    for v in vids:
        ef = E.efsane_mi((v.get('description') or '').split('\n')[0])
        try:
            r = g(f"{v['id']}/comments", filter='toplevel', limit=100, fields='id,message,created_time,from{id,name},comments{from{id}}')
        except Exception as e:
            print('facebook yorumlar okunamadı:', str(e)[:150]); continue
        hepsi += [(c, ef) for c in r.get('data', [])]

    def cevapli(c):
        return any((x.get('from') or {}).get('id') == sayfa for x in (c.get('comments') or {}).get('data', []))
    verilen, yapilan, atlanan = set(), 0, 0
    for c, ef in hepsi:
        fr = c.get('from') or {}
        if fr.get('id') and cevapli(c):
            verilen.add((G.ozet('fb:' + fr['id']), tuple(G.iller_bul_esnek(c.get('message') or '')[0]), fb_zaman(c).strftime('%Y-%m-%d')))
    for c, ef in sorted(hepsi, key=lambda x: x[0]['created_time'], reverse=True):
        if yapilan >= azami:
            break
        fr = c.get('from') or {}
        if not fr.get('id') or fr['id'] == sayfa or cevapli(c):
            continue
        t, metin = fb_zaman(c), c.get('message') or ''
        if t < esik or kendi_mi({'textOriginal': metin, 'authorDisplayName': fr.get('name') or ''}):
            continue
        if not temiz_mi(metin):
            atlanan += 1; print(f'[ELLE] hassas | {metin[:60]!r}') if deneme else None; continue
        kisi = G.ozet('fb:' + fr['id'])
        if ef:
            cevap = efsane_cevabi(metin, 'fb' + c['id'], kisi, t, ham)
        else:
            gg = t.strftime('%Y-%m-%d')
            iller = G.iller_bul_esnek(metin)[0]
            if (kisi, tuple(iller), gg) in verilen:
                continue
            once = {il for il in iller if any(d < gg for d in gunler.get((kisi, il), ()))}
            cevap = il_cevabi(metin, 'fb' + c['id'], kisi, once)
            if cevap:
                verilen.add((kisi, tuple(iller), gg))
        if not cevap or not H.cevap_temiz_mi(cevap):
            atlanan += 1; print(f'[ELLE] cevap yok | {metin[:60]!r}') if deneme else None; continue
        if deneme:
            print(f'[DENEME-FB] {metin[:60]!r}\n          -> {cevap}')
        else:
            g(f"{c['id']}/comments", {'message': cevap})
        yapilan += 1
    print(f'facebook yanıt: {len(vids)} video, {yapilan} cevap {"(deneme)" if deneme else "gönderildi"}, {atlanan} elle bakılacak')


if __name__ == '__main__':
    try:
        calis('--deneme' in sys.argv)
    except Exception as e:   # YouTube kotası dolsa da Instagram cevapları gider
        print(f'::error::YOUTUBE CEVAPLARI GİTMEDİ (Instagram etkilenmez): {str(e)[:200]}')
    try:
        ig_calis('--deneme' in sys.argv)
    except Exception as e:
        print('instagram cevap hatası (YouTube etkilenmez):', e)
    # 21 Ara (cihan): Facebook bırakıldı, Facebook yorumlarına artık cevap verilmiyor (fb_calis çağrılmaz).
    K.yaz()
