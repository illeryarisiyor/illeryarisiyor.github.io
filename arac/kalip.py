"""Cevap kalıbı seçici: her oyunun kendi cümleleri, benzerlik az olsun.
Oyunun kendi cümleleri oyun_kaliplari.json'da: {oyun: {LİSTE: [cümle, ...]}}; LİSTE hamiyet_dil'deki ya da LISTE'deki addır.
Bir listede oyunun kendi YETER kadar cümlesi varsa yalnız onlar, daha azsa ortak liste ile birlikte kullanılır.
Seçim sırası: aynı videonun son cevaplarındakiler elenir -> son 24 saatte kullanılan elenir -> en az kullanılan öne gelir.
Hepsi elenirse en uzun süredir kullanılmayan seçilir; cevap hiçbir zaman bu yüzden boş kalmaz.
Kayıt: gizli depo oylar/kalip-log.csv (zaman, platform, video, cümlenin özeti). Kişi, yorum ya da ad YAZILMAZ; GUN günden eskisi düşer.
Kayıt okunamazsa eski davranış: yorum kimliğine göre sabit seçim."""
import csv, datetime, hashlib, json, os, re
from collections import Counter
from pathlib import Path
import guncelle as G
import hamiyet_dil as H

DOSYA = G.O / 'kalip-log.csv'
OYUN_DOSYA = Path(__file__).with_name('oyun_kaliplari.json')
YETER = 4      # oyunun kendi listesi en az bu kadarsa ortak listeye bakılmaz
VIDEO_SON = 10  # aynı videodaki son kaç cevabın cümleleri yeniden seçilmesin
SAAT = 24
GUN = 14
OYUNLAR = ('bulusuyor', 'efsane11', 'tkm', 'canavar', 'yilbasi', 'rutbe')
# oyun: listenin adı -> cümlede geçebilecek {alanlar}
ALAN = {n: set(re.findall(r'\{(\w+)\}', ' '.join(v))) for n, v in vars(H).items() if n.isupper() and isinstance(v, list) and v and isinstance(v[0], str)}
# yanit.py'nin o listeye gerçekten doldurduğu alanlar (eski cümlelerde geçmeyenler de kullanılabilsin)
_IL = {'il', 'IL', 'den', 'il_in', 'lezzet'}
ALAN.update({n: _IL for n in ('BASLANGIC', 'TEKRAR', 'UZATMA', 'BAGIRMA')}, KAPANIS={'il_in', 'yine'}, TAHMIN_SORU={'il', 'il_bel'}, IKI_IL={'a', 'b', 'a_da', 'b_da'},
            EFSANE={'no', 'ad', 'mevki', 'kapanis'}, EFSANE_TEKRAR={'ad'}, RUTBE_YARIN={'r'},
            TKM_IL_EL={'il', 'il_in', 'den', 'el', 'el_i'}, TKM_BIRLESTI={'il', 'il_in', 'den', 'el', 'el_i'}, TKM_TEKRAR={'il', 'il_in', 'den', 'el', 'el_i'},
            TKM_IL_ELSIZ={'il', 'il_in', 'den'}, TKM_EL_ILSIZ={'el', 'el_i'},
            **{n: {'NIN', 'YE'} for n in ('DEV_DESTEK', 'DEV_EV', 'DEV_YEMEK', 'DEV_HERKES')})


def ozet(c):
    return hashlib.sha256(c.encode('utf-8')).hexdigest()[:12]


def _oyun_oku():
    """Dosyadaki her cümle süzülür: bilinmeyen liste/alan, yasak kelime ya da aynı cümle alınmaz (sayısı yazılır)."""
    d, atilan = {}, 0
    try:
        ham = json.loads(OYUN_DOSYA.read_text(encoding='utf-8')) if OYUN_DOSYA.exists() else {}
        for o, listeler in ham.items():
            if o not in OYUNLAR:
                continue
            for ad, L in listeler.items():
                iyi = []
                for c in L:
                    if ad in ALAN and set(re.findall(r'\{(\w*)\}', c)) <= ALAN[ad] and c.count('{') == c.count('}') and H.cevap_temiz_mi(c) and c not in iyi:
                        iyi.append(c)
                    else:
                        atilan += 1
                d[o, ad] = iyi
    except Exception as e:
        print('oyun kalıpları okunamadı, ortak kalıplarla sürüyor:', type(e).__name__); return {}
    if atilan:
        print(f'::warning::oyun kalıpları: {atilan} cümle süzgece takıldı, kullanılmadı')
    return d


class Secici:
    def __init__(s, simdi):
        s.simdi, s.oyun_L = simdi, _oyun_oku()
        s.acik, s.yeni, s.bekle = True, [], []
        s.oyun = s.platform = s.video = None
        s.kayit = []
        try:
            esik = (simdi - datetime.timedelta(days=GUN)).strftime('%Y-%m-%dT%H:%M:%S')
            s.kayit = [r for r in G.oku(DOSYA) if r['zaman'] >= esik] if DOSYA.exists() else []
            [r['kalip'] + r['video'] for r in s.kayit]
        except Exception as e:
            print('kalıp kaydı okunamadı, sabit seçim:', type(e).__name__); s.acik = False

    def basla(s, oyun, platform, video):
        """Her yorumdan önce: seçimler bu videoya göre yapılır, gönderilmeyen seçim sayılmaz."""
        s.oyun, s.platform, s.video, s.bekle = oyun, platform, video or '', []

    def liste(s, ad, ortak=None):
        """Bu oyunun `ad` listesi (oyunun kendisi yeterliyse yalnız o)."""
        ortak = getattr(H, ad, []) if ortak is None else ortak
        ortak = [ortak] if isinstance(ortak, str) else list(ortak)
        oz = s.oyun_L.get((s.oyun, ad)) or (s.oyun_L.get(('bulusuyor', ad), []) if s.oyun == 'rutbe' else [])   # rütbe videosu da harita yorumu alır
        return oz if len(oz) >= YETER else oz + [c for c in ortak if c not in oz]

    def sec(s, L, tohum):
        """L içinden seçer. tohum: eşit durumdakiler arasında sabit sıra (yorum kimliği)."""
        if len(L) == 1:
            s.bekle.append(ozet(L[0])); return L[0]
        o = {c: ozet(c) for c in L}
        son, say = {}, Counter()
        for r in s.kayit:
            say[r['kalip']] += 1; son[r['kalip']] = max(son.get(r['kalip'], ''), r['zaman'])
        vz = sorted({(r['zaman'], r['no']) for r in s.kayit if r['video'] == s.video}, reverse=True)[:min(VIDEO_SON, len(L) - 1)]
        video = {r['kalip'] for r in s.kayit if r['video'] == s.video and (r['zaman'], r['no']) in set(vz)}
        esik = (s.simdi - datetime.timedelta(hours=SAAT)).strftime('%Y-%m-%dT%H:%M:%S')
        kar = {c: hashlib.sha256((tohum + o[c]).encode()).hexdigest() for c in L}
        aday = [c for c in L if o[c] not in video and son.get(o[c], '') < esik]
        if aday:
            c = min(aday, key=lambda c: (say[o[c]], kar[c]))
        else:   # hepsi yeni kullanılmış: videoda olmayan, yoksa hepsi; en eski kullanılan
            aday = [c for c in L if o[c] not in video] or L
            c = min(aday, key=lambda c: (son.get(o[c], ''), say[o[c]], kar[c]))
        s.bekle.append(o[c]); return c

    def vazgec(s, c):
        """Seçilmiş ama cevaptan çıkarılmış cümle kullanılmış sayılmasın."""
        s.bekle = [k for k in s.bekle if k != ozet(c)]

    def gitti(s):
        """Cevap gerçekten gönderilince çağrılır."""
        z = s.simdi.strftime('%Y-%m-%dT%H:%M:%S'); no = '%05d' % len(s.yeni)
        for k in dict.fromkeys(s.bekle):
            r = {'zaman': z, 'no': no, 'platform': s.platform, 'video': s.video, 'kalip': k}
            s.kayit.append(r); s.yeni.append(r)
        s.bekle = []

    def yaz(s):
        if not s.yeni or not s.acik:
            return
        g = DOSYA.with_name(DOSYA.name + '.yeni')
        with open(g, 'w', encoding='utf-8', newline='') as f:
            w = csv.DictWriter(f, fieldnames=['zaman', 'no', 'platform', 'video', 'kalip']); w.writeheader(); w.writerows(s.kayit)
        os.replace(g, DOSYA)
