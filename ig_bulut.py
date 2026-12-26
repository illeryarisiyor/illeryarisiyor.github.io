"""Iller Yarisiyor - Instagram bulut yayincisi (GitHub Actions, site deposunun ig-kuyruk dali).
Bilgisayar kapaliyken de Reels'i saatinde yayinlar. SADECE @illeryarisiyor.ai.

Dalda: plan.enc (sifreli liste), k/<kimlik>.bin (sifreli orijinal video, bayt bayt ayni), durum.json (yayin durumu, kimlikler karma).
Sifre anahtari = sha256('ig-kuyruk|' + IG_TOKEN): yeni gizli anahtar gerekmez, video yayindan once kimse tarafindan izlenemez.
Kuyruga ekleme bilgisayardan: instagram-oauth\\ig_kuyruk.py (yalnizca panelde onayli videolar).

  python ig_bulut.py yayin     saati 75 dk icinde gelen ogeyi yukler, saatini bekler, yayinlar (Harita guncelle bitince calisir)
  python ig_bulut.py temizle   yarida kalmis bulut-gecici- surum/etiketlerini siler (is akisinda her zaman calisir)
  python ig_bulut.py kontrol   her bilgisayar gonderiminde: sifre/sha/hesap kontrolu; deneme.txt varsa YAYINLAMADAN kap dener
"""
import hashlib, json, os, secrets, subprocess, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

D = Path(__file__).resolve().parent
V = 'v22.0'
G = f'https://graph.facebook.com/{V}'
TOK = os.environ['IG_TOKEN']
IGID = os.environ['IG_ID']
SIFRE = hashlib.sha256(('ig-kuyruk|' + TOK).encode()).hexdigest()
ONCE_DK = 75      # yayin saatinden en fazla bu kadar once yuklemeye baslar
GEC_SAAT = 6      # saati bundan fazla gecmisse yayinlamaz, 'kacti' yazar (elle bakilsin)


HAZIR_SAAT = 6    # buyuk video (yol: surum): kap yayina bu kadar kala hazirlanmaya baslar, her saat yeniden denenir
BIRAK_SAAT = 12   # buyuk video: saati bu kadar gecerse birakilir
KAP_SN = 600      # buyuk video: Instagram isleme beklemesi (deneme basina)
REPO = os.environ.get('GITHUB_REPOSITORY', 'illeryarisiyor/illeryarisiyor.github.io')
API = f'https://api.github.com/repos/{REPO}'
ON_EK = 'bulut-gecici-'   # bilgisayardaki 'gecici-' surumlerinden ayri; temizlik yalniz buna dokunur
GIZLI = set()     # gunluk herkese acik: bu metinler yazilmaz


def log(*a):
    s = ' '.join(map(str, a))
    for g in sorted(GIZLI | {TOK, os.environ.get('GH_TOKEN', '')} - {''}, key=len, reverse=True):
        s = s.replace(g, '[gizli]')
    print(time.strftime('%H:%M:%S'), s, flush=True)


def simdi():
    return datetime.now(timezone.utc)


def coz(yol=None, veri=None):
    r = subprocess.run(['openssl', 'enc', '-d', '-aes-256-cbc', '-pbkdf2', '-iter', '200000', '-md', 'sha256', '-pass', 'env:IGK']
                       + (['-in', str(yol)] if yol else []), input=veri, capture_output=True, env=dict(os.environ, IGK=SIFRE))
    if r.returncode:
        raise RuntimeError('sifre cozulemedi (IG_TOKEN degismis olabilir)')
    return r.stdout


def plan_oku():
    f = D / 'plan.enc'
    return json.loads(coz(f).decode('utf-8')) if f.exists() else []


def durum_oku():
    f = D / 'durum.json'
    return json.loads(f.read_text(encoding='utf-8')) if f.exists() else {}


def git(*a, kontrol=True):
    return subprocess.run(['git', *a], check=kontrol, capture_output=True, text=True)


BEKLEYEN, SILINECEK = {}, set()   # buluta henuz gonderilemeyen kayitlar / dosyalar


def cek():
    """Calisma dizinini kuyrugun GUNCEL haline getirir (is saatlerce bekleyebilir, bu arada bilgisayardan kayit eklenmis olabilir)."""
    return git('fetch', '-q', '--depth', '1', 'origin', 'ig-kuyruk', kontrol=False).returncode == 0 and \
        git('reset', '-q', '--hard', 'FETCH_HEAD', kontrol=False).returncode == 0


def tazele(plan, durum):
    """plan ve durum'u yerinde guncel hale getirir. Ag hatasinda eldekiyle surer."""
    if not cek():
        log('UYARI: kuyruk tazelenemedi, eldeki haliyle suruyor'); return
    plan[:] = plan_oku()
    d = durum_oku(); d.update(BEKLEYEN); durum.clear(); durum.update(d)


def kaydet(durum, mesaj, sil=(), kd=None, dosyalar=None):
    """Kuyrugun guncel halini alir, YALNIZ bu isin kaydini (kd) degistirir. Baskasinin arada ekledigi kayit ezilmez."""
    if kd:
        BEKLEYEN[kd] = durum[kd]
    SILINECEK.update(sil)
    git('config', 'user.name', 'ig-bot'); git('config', 'user.email', 'ig-bot@users.noreply.github.com')
    for i in range(8):
        if i:
            time.sleep(5 * i)
        if not cek():
            continue
        if BEKLEYEN:
            d = durum_oku(); d.update(BEKLEYEN)
            (D / 'durum.json').write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding='utf-8')
        for ad, metin in (dosyalar or {}).items():
            (D / ad).write_text(metin, encoding='utf-8')
        for s in SILINECEK:
            (D / s).unlink(missing_ok=True)
        git('add', '-A')
        if git('diff', '--cached', '--quiet', kontrol=False).returncode:
            git('commit', '-q', '-m', mesaj)
            if git('push', '-q', 'origin', 'HEAD:ig-kuyruk', kontrol=False).returncode:
                continue
        BEKLEYEN.clear(); SILINECEK.clear()
        d = durum_oku(); durum.clear(); durum.update(d)
        return
    log('UYARI: durum gonderilemedi')


def _istek(url, veri=None, govde=None, basliklar=None, yontem=None):
    if govde is None and veri is not None:
        govde = urllib.parse.urlencode(veri).encode()
    req = urllib.request.Request(url, data=govde, headers=basliklar or {}, method=yontem or ('POST' if govde is not None else 'GET'))
    try:
        return json.loads(urllib.request.urlopen(req, timeout=600).read())
    except urllib.error.HTTPError as e:
        raise RuntimeError(f'Meta hata {e.code}: {e.read().decode(errors="replace")[:300]}')


def al(yol, **p):
    p['access_token'] = TOK
    return _istek(f'{G}/{yol}?' + urllib.parse.urlencode(p))


def hesap_kontrol():
    u = al(IGID, fields='username').get('username', '')
    if not u.lower().startswith('illeryarisiyor'):
        sys.exit(f'YANLIS HESAP ({u!r}) - hicbir sey yapilmadi')
    return u


def kap_durum(kap):
    try:
        return al(kap, fields='status_code,status')
    except RuntimeError as e:
        return {'status_code': 'YOK', 'status': str(e)[:120]}


def kapak_acik(url):
    """Kapak adresi oturumsuz 200 + gercek JPEG donuyor mu (planli YouTube videosunun kapagi yayina kadar 404)."""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=30) as r:
            return r.status == 200 and r.read(2) == b'\xff\xd8'
    except OSError:
        return False


def kap_olustur(veri, aciklama, kapak=None):
    for deneme in range(6):
        try:
            k = _istek(f'{G}/{IGID}/media', {'media_type': 'REELS', 'upload_type': 'resumable', 'caption': aciklama,
                                             'share_to_feed': 'true', 'access_token': TOK, **({'cover_url': kapak} if kapak else {})})
            time.sleep(3)
            _istek(f'https://rupload.facebook.com/ig-api-upload/{V}/{k["id"]}', govde=veri,
                   basliklar={'Authorization': 'OAuth ' + TOK, 'offset': '0', 'file_size': str(len(veri)),
                              'Content-Type': 'application/octet-stream'})
        except RuntimeError as e:
            log(f'yukleme denemesi {deneme + 1} basarisiz: {e}'); time.sleep(20 + 20 * deneme); continue
        st = {}
        for _ in range(72):
            st = kap_durum(k['id'])
            if st.get('status_code') in ('FINISHED', 'ERROR', 'EXPIRED'):
                break
            time.sleep(5)
        log(f'kap {k["id"]}: {st.get("status_code")} {st.get("status", "")}')
        if st.get('status_code') == 'FINISHED':
            return k['id']
        time.sleep(20 + 20 * deneme)
    return None


def gh(yontem, url, veri=None, tur='application/json', kabul='application/vnd.github+json'):
    """(kod, govde). Anahtar yonlendirmede (dosya deposuna) gonderilmez."""
    q = urllib.request.Request(url, data=json.dumps(veri).encode() if isinstance(veri, dict) else veri, method=yontem,
                               headers={'Accept': kabul, 'User-Agent': 'ig-bot', 'Content-Type': tur})
    q.add_unredirected_header('Authorization', 'Bearer ' + os.environ['GH_TOKEN'])
    try:
        with urllib.request.urlopen(q, timeout=900) as r:
            b = r.read()
            return r.status, b if kabul == 'application/octet-stream' else (json.loads(b) if b else {})
    except urllib.error.HTTPError as e:
        return e.code, {}


def adres_boyu(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=60) as r:
            return r.status, len(r.read())
    except urllib.error.HTTPError as e:
        return e.code, 0
    except OSError:
        return 0, 0


def taslak_dosya(no, sha):
    k, b = gh('GET', f'{API}/releases/assets/{int(no)}', kabul='application/octet-stream')
    if k != 200:
        raise RuntimeError(f'taslaktaki dosya alinamadi ({k})')
    b = coz(veri=b)
    if hashlib.sha256(b).hexdigest() != sha:
        raise RuntimeError('taslaktaki dosyanin sha256 degeri tutmuyor')
    return b


def taslak_sil(p):
    """Yayindan sonra. Yalniz bu kaydin TASLAK surumu; baska surume dokunmaz."""
    try:
        u = f"{API}/releases/{int(p['surum']['id'])}"; k, j = gh('GET', u)
        if k == 200 and j.get('draft') and j.get('tag_name') == 'kuyruk-' + p['kimlik']:
            k = gh('DELETE', u)[0]
        log(p['kimlik'], 'taslak silme', k)
    except Exception as e:
        log(p['kimlik'], 'UYARI: taslak silinemedi', e)


def temizle():
    """Butun bulut-gecici- surum ve etiketlerini siler. ig-yayin sirasi tek is calistirdigi icin suren isi bozmaz."""
    for _ in range(4):
        k1, s = gh('GET', f'{API}/releases?per_page=100'); k2, e = gh('GET', f'{API}/git/matching-refs/tags/{ON_EK}')
        if k1 == k2 == 200:
            s = [x['id'] for x in s if x.get('tag_name', '').startswith(ON_EK)]; e = [x['ref'] for x in e if x['ref'].startswith('refs/tags/' + ON_EK)]
            if not s and not e:
                return True
            for i in s:
                gh('DELETE', f'{API}/releases/{i}')
            for r in e:
                gh('DELETE', f'{API}/git/{r}')
        time.sleep(5)
    log('UYARI: GECICI SURUM SILINEMEDI'); return False


def kap_surum(p):
    """Buyuk video: sifreli kopya taslak surumden alinir, birkac dakikaligina rastgele adli acik surume konur, kap hazirlanir, surum silinir. YAYINLAMAZ."""
    veri, kapak = taslak_dosya(p['surum']['video'], p['sha256']), taslak_dosya(p['surum']['kapak'], p['kapak_sha256'])
    et = ON_EK + secrets.token_hex(20); GIZLI.add(et); kap, adres = None, []
    try:
        k, r = gh('POST', API + '/releases', {'tag_name': et, 'target_commitish': 'main', 'name': et, 'body': '', 'draft': False, 'prerelease': True, 'make_latest': 'false'})
        if k != 201:
            raise RuntimeError(f'gecici surum acilamadi ({k})')
        for b, son, tur in ((veri, '.mp4', 'video/mp4'), (kapak, '.jpg', 'image/jpeg')):
            ad = secrets.token_hex(20) + son; GIZLI.add(ad)
            k, j = gh('POST', f'https://uploads.github.com/repos/{REPO}/releases/{r["id"]}/assets?name={ad}', b, tur)
            if k != 201:
                raise RuntimeError(f'gecici dosya yuklenemedi ({k})')
            adres.append(j['browser_download_url']); GIZLI.add(adres[-1])
        for _ in range(12):
            if adres_boyu(adres[0]) == (200, len(veri)) and adres_boyu(adres[1]) == (200, len(kapak)):
                break
            time.sleep(5)
        else:
            raise RuntimeError('gecici adres acilmadi')
        for n in range(1, 3):
            try:
                kid = _istek(f'{G}/{IGID}/media', {'media_type': 'REELS', 'video_url': adres[0], 'cover_url': adres[1], 'caption': p['aciklama'],
                                                  'share_to_feed': 'true', 'access_token': TOK})['id']
            except RuntimeError as e:
                log(p['kimlik'], 'kap denemesi', n, e); time.sleep(10); continue
            bas, st = time.time(), {}
            while time.time() - bas < KAP_SN:
                st = kap_durum(kid)
                if st.get('status_code') in ('FINISHED', 'ERROR', 'EXPIRED'):
                    break
                time.sleep(5)
            log(p['kimlik'], 'kap denemesi', n, st.get('status_code'), st.get('status', ''))
            if st.get('status_code') == 'FINISHED':
                kap = kid; break
    finally:
        temizle()
        for a in adres:
            for _ in range(20):
                if adres_boyu(a)[0] == 404:
                    log(p['kimlik'], 'gecici adres kapandi (404)'); break
                time.sleep(6)
            else:
                log(p['kimlik'], 'UYARI: GECICI ADRES HALA ACIK')
    return kap


def hazirlik(plan, durum):
    """Yayina HAZIR_SAAT'ten az kalan buyuk videolarin kabini onceden hazirlar. Yayin dongusunden SONRA calisir."""
    hata = 0
    for p in sorted(list(plan), key=lambda x: x['zaman']):
        kd = p['kimlik']; ds = durum.get(kd, {})
        if p.get('yol') != 'surum' or ds.get('yayin') or ds.get('kacti'):
            continue
        try:
            if not 0 < (datetime.fromisoformat(p['zaman']) - simdi()).total_seconds() <= HAZIR_SAAT * 3600:
                continue
            if ds.get('kap') and kap_durum(ds['kap']).get('status_code') == 'FINISHED':
                continue
            hesap_kontrol(); kap = kap_surum(p)
            if not kap:
                raise RuntimeError('kap hazirlanamadi, saat basi yeniden denenecek')
            tazele(plan, durum); ds = durum.get(kd, {})
            if p not in plan:
                log(kd, 'kayit bu arada degismis, hazirlanan kap kullanilmadi'); continue
            durum[kd] = dict(ds, kap=kap, hazir=simdi().isoformat(timespec='seconds')); kaydet(durum, 'ig: kap hazir', kd=kd); log(kd, 'kap onceden hazir')
        except Exception as e:
            hata += 1; log(kd, 'HATA', e)
    return hata


def video(p):
    veri = coz(D / p['dosya'])
    if hashlib.sha256(veri).hexdigest() != p['sha256']:
        raise RuntimeError('video sha256 tutmuyor')
    return veri


def zaten_yayinda(aciklama):
    """Ayni aciklamayla son 24 saatte paylasim varsa (ornegin onceki tur yayinlayip kaydedemediyse) ikinci kez yayinlama."""
    for m in al(f'{IGID}/media', fields='id,caption,permalink,timestamp', limit=15).get('data', []):
        if (m.get('caption') or '').strip() == aciklama.strip():
            t = datetime.strptime(m['timestamp'], '%Y-%m-%dT%H:%M:%S%z')
            if simdi() - t < timedelta(hours=24):
                return m
    return None


def guncel_kayit(p, plan, durum):
    """Uzun beklemeden sonra kaydin guncel hali; kuyruktan silindiyse None."""
    tazele(plan, durum)
    return next((x for x in plan if x['kimlik'] == p['kimlik']), None)


def yayin_bir(p, durum, plan):
    kd = p['kimlik']; ds = durum.get(kd, {})
    if ds.get('yayin') or ds.get('kacti'):
        return
    z = datetime.fromisoformat(p['zaman']); fark = (z - simdi()).total_seconds()
    if fark > ONCE_DK * 60:
        return
    buyuk = p.get('yol') == 'surum'
    if buyuk and -fark > BIRAK_SAAT * 3600:
        durum[kd] = dict(ds, kacti=simdi().isoformat(timespec='seconds'), hata=f'{BIRAK_SAAT} saat icinde yayinlanamadi'); kaydet(durum, 'ig: HATA, birakildi', kd=kd)
        raise RuntimeError(f'{BIRAK_SAAT} saat gecti, birakildi (taslak duruyor)')
    if not buyuk and -fark > GEC_SAAT * 3600:
        durum[kd] = dict(ds, kacti=simdi().isoformat(timespec='seconds')); kaydet(durum, 'ig: saati kacti', kd=kd)
        log(kd, 'SAATI KACTI, yayinlanmadi'); return
    hesap = hesap_kontrol()
    m = zaten_yayinda(p['aciklama'])
    if m:
        durum[kd] = dict(ds, yayin=m['timestamp'], media=m['id'], link=m.get('permalink'), not_='onceden yayinlanmis bulundu')
        kaydet(durum, 'ig: yayinda bulundu', sil=[p['dosya']], kd=kd); buyuk and taslak_sil(p); return
    if p.get('kapak_url'):   # kapakli kayit: kap yayin aninda hazirlanir, kapak acilmadan paylasilmaz
        bekle = (z - simdi()).total_seconds()
        if bekle > 0:
            log(kd, f'kapakli kayit, saatine {int(bekle // 60)} dk var, bekleniyor'); time.sleep(bekle)
        for _ in range(10):
            if kapak_acik(p['kapak_url']):
                break
            time.sleep(60)
        else:
            log(kd, 'KAPAK ADRESI ACIK DEGIL, sonraki tur tekrar denenecek'); return
    kap = ds.get('kap')
    if kap and kap_durum(kap).get('status_code') != 'FINISHED':
        kap = None
    if not kap:
        if not buyuk and not (D / p['dosya']).exists():   # kopyasiz kayit (kuyruk_kapli_ekle.py): kap dustuyse yeniden yuklenemez, siradakiler durmasin
            log(kd, 'KAP DUSMUS, KOPYA YOK, atlandi'); return
        log(kd, f'@{hesap} icin kap hazirlaniyor, yayin {p["zaman"]}')
        kap = kap_surum(p) if buyuk else kap_olustur(video(p), p['aciklama'], p.get('kapak_url'))
        if not kap:
            log(kd, 'KAP HAZIRLANAMADI, sonraki tur tekrar denenecek'); return
        y = guncel_kayit(p, plan, durum)
        if y != p:   # hazirlarken silinmis/degismis: eski kap yeni kayda baglanmasin
            log(kd, 'kayit bu arada degismis, guncel haliyle bakiliyor'); return yayin_bir(y, durum, plan) if y else None
        ds = durum.get(kd, {})
        durum[kd] = dict(ds, kap=kap, hazir=simdi().isoformat(timespec='seconds')); kaydet(durum, 'ig: kap hazir', kd=kd)
    bekle = (z - simdi()).total_seconds()
    if bekle > 0:
        log(kd, f'yayin saatine {int(bekle // 60)} dk var, bekleniyor'); time.sleep(bekle)
        y = guncel_kayit(p, plan, durum)
        if y != p or durum.get(kd, {}).get('kap', kap) != kap:   # beklerken silinmis/degismis
            log(kd, 'kayit bu arada degismis, guncel haliyle bakiliyor'); return yayin_bir(y, durum, plan) if y else None
    m = zaten_yayinda(p['aciklama'])   # beklerken baska yoldan (eski Windows gorevi, elle) yayinlandiysa ikinci kez yayinlama
    if m:
        durum[kd] = dict(durum.get(kd, {}), yayin=m['timestamp'], media=m['id'], link=m.get('permalink'), not_='baska yoldan yayinlanmis')
        kaydet(durum, 'ig: yayinda bulundu', sil=[p['dosya']], kd=kd); buyuk and taslak_sil(p); return
    r =_istek(f'{G}/{IGID}/media_publish', {'creation_id': kap, 'access_token': TOK})
    m = al(r['id'], fields='permalink,timestamp')
    durum[kd] = dict(durum.get(kd, {}), yayin=m.get('timestamp'), media=r['id'], link=m.get('permalink'))
    kaydet(durum, 'ig: yayinlandi', sil=[p['dosya']], kd=kd)
    log(kd, 'YAYINLANDI', m.get('permalink'))
    if buyuk:
        taslak_sil(p)


def yayin():
    plan, durum, hata = plan_oku(), durum_oku(), 0
    for kd in [x['kimlik'] for x in sorted(plan, key=lambda x: x['zaman'])]:
        p = next((x for x in plan if x['kimlik'] == kd), None)   # onceki kayit beklerken plan tazelenmis olabilir
        if not p:
            continue
        try:
            yayin_bir(p, durum, plan)
        except Exception as e:   # bir kaydin hatasi siradakileri durdurmasin; is yine kirmizi biter
            hata += 1; log(p['kimlik'], 'HATA', e)
    if hata + hazirlik(plan, durum):
        sys.exit(1)


def kontrol():
    hesap = hesap_kontrol(); plan = plan_oku(); sonuc = {'zaman': simdi().isoformat(timespec='seconds'), 'hesap': hesap, 'ogeler': {}}
    durum = durum_oku()
    for p in plan:
        if durum.get(p['kimlik'], {}).get('yayin'):
            sonuc['ogeler'][p['kimlik']] = 'yayinda'; continue
        if p.get('yol') == 'surum':
            sonuc['ogeler'][p['kimlik']] = 'taslak surumde'; continue
        if not (D / p['dosya']).exists():
            sonuc['ogeler'][p['kimlik']] = f"kopya yok, kap {kap_durum(durum.get(p['kimlik'], {}).get('kap')).get('status_code')}"; continue
        try:
            video(p); sonuc['ogeler'][p['kimlik']] = 'tamam'
        except Exception as e:
            sonuc['ogeler'][p['kimlik']] = f'HATA {e}'
    df = D / 'deneme.txt'
    if df.exists():
        for kd in df.read_text(encoding='utf-8').split():
            p = next((x for x in plan if x['kimlik'] == kd), None)
            if not p:
                sonuc.setdefault('deneme', {})[kd] = 'planda yok'; continue
            try:
                kap = kap_surum(p) if p.get('yol') == 'surum' else kap_olustur(video(p), p['aciklama'], p.get('kapak_url'))   # YAYINLANMAZ: kap 24 saatte kendiliginden duser
                sonuc.setdefault('deneme', {})[kd] = f'kap {kap} FINISHED (yayinlanmadi)' if kap else 'kap hazirlanamadi'
            except Exception as e:
                log(kd, 'deneme HATA', e); sonuc.setdefault('deneme', {})[kd] = 'HATA, ayrinti gunlukte'
    log(json.dumps(sonuc, ensure_ascii=False))
    kaydet(durum, 'ig: kontrol', sil=['deneme.txt'], dosyalar={'kontrol.json': json.dumps(sonuc, ensure_ascii=False, indent=1)})


if __name__ == '__main__':
    {'yayin': yayin, 'kontrol': kontrol, 'temizle': lambda: sys.exit(0 if temizle() else 1)}[sys.argv[1]]()
