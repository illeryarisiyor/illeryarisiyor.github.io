"""Iller Yarisiyor - Instagram bulut yayincisi (GitHub Actions, site deposunun ig-kuyruk dali).
Bilgisayar kapaliyken de Reels'i saatinde yayinlar. SADECE @illeryarisiyor.ai.

Dalda: plan.enc (sifreli liste), k/<kimlik>.bin (sifreli orijinal video, bayt bayt ayni), durum.json (yayin durumu, kimlikler karma).
Sifre anahtari = sha256('ig-kuyruk|' + IG_TOKEN): yeni gizli anahtar gerekmez, video yayindan once kimse tarafindan izlenemez.
Kuyruga ekleme bilgisayardan: instagram-oauth\\ig_kuyruk.py (yalnizca panelde onayli videolar).

  python ig_bulut.py yayin     saati 75 dk icinde gelen ogeyi yukler, saatini bekler, yayinlar (Harita guncelle bitince calisir)
  python ig_bulut.py kontrol   her bilgisayar gonderiminde: sifre/sha/hesap kontrolu; deneme.txt varsa YAYINLAMADAN kap dener
"""
import hashlib, json, os, subprocess, sys, time, urllib.error, urllib.parse, urllib.request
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


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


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


def kaydet(durum, mesaj, sil=()):
    (D / 'durum.json').write_text(json.dumps(durum, ensure_ascii=False, indent=1), encoding='utf-8')
    git('config', 'user.name', 'ig-bot'); git('config', 'user.email', 'ig-bot@users.noreply.github.com')
    for s in sil:
        if (D / s).exists():
            git('rm', '-q', '--', s)
    git('add', '-A')
    if not git('diff', '--cached', '--quiet', kontrol=False).returncode:
        return
    git('commit', '-q', '-m', mesaj)
    for i in range(5):
        if git('pull', '-q', '--rebase', '-X', 'theirs', 'origin', 'ig-kuyruk', kontrol=False).returncode == 0 and \
                git('push', '-q', 'origin', 'HEAD:ig-kuyruk', kontrol=False).returncode == 0:
            return
        time.sleep(10)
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


def yayin():
    plan, durum = plan_oku(), durum_oku()
    for p in sorted(plan, key=lambda x: x['zaman']):
        kd = p['kimlik']; ds = durum.get(kd, {})
        if ds.get('yayin') or ds.get('kacti'):
            continue
        z = datetime.fromisoformat(p['zaman']); fark = (z - simdi()).total_seconds()
        if fark > ONCE_DK * 60:
            continue
        if -fark > GEC_SAAT * 3600:
            durum[kd] = dict(ds, kacti=simdi().isoformat(timespec='seconds')); kaydet(durum, 'ig: saati kacti')
            log(kd, 'SAATI KACTI, yayinlanmadi'); continue
        hesap = hesap_kontrol()
        m = zaten_yayinda(p['aciklama'])
        if m:
            durum[kd] = dict(ds, yayin=m['timestamp'], media=m['id'], link=m.get('permalink'), not_='onceden yayinlanmis bulundu')
            kaydet(durum, 'ig: yayinda bulundu', sil=[p['dosya']]); continue
        if p.get('kapak_url'):   # kapakli kayit: kap yayin aninda hazirlanir, kapak acilmadan paylasilmaz
            bekle = (z - simdi()).total_seconds()
            if bekle > 0:
                log(kd, f'kapakli kayit, saatine {int(bekle // 60)} dk var, bekleniyor'); time.sleep(bekle)
            for _ in range(10):
                if kapak_acik(p['kapak_url']):
                    break
                time.sleep(60)
            else:
                log(kd, 'KAPAK ADRESI ACIK DEGIL, sonraki tur tekrar denenecek'); continue
        kap = ds.get('kap')
        if kap and kap_durum(kap).get('status_code') != 'FINISHED':
            kap = None
        if not kap:
            if not (D / p['dosya']).exists():   # kopyasiz kayit (kuyruk_kapli_ekle.py): kap dustuyse yeniden yuklenemez, siradakiler durmasin
                log(kd, 'KAP DUSMUS, KOPYA YOK, atlandi'); continue
            log(kd, f'@{hesap} icin kap hazirlaniyor, yayin {p["zaman"]}')
            kap = kap_olustur(video(p), p['aciklama'], p.get('kapak_url'))
            if not kap:
                log(kd, 'KAP HAZIRLANAMADI, sonraki tur tekrar denenecek'); continue
            durum[kd] = dict(ds, kap=kap, hazir=simdi().isoformat(timespec='seconds')); kaydet(durum, 'ig: kap hazir')
        bekle = (z - simdi()).total_seconds()
        if bekle > 0:
            log(kd, f'yayin saatine {int(bekle // 60)} dk var, bekleniyor'); time.sleep(bekle)
        m = zaten_yayinda(p['aciklama'])   # beklerken baska yoldan (eski Windows gorevi, elle) yayinlandiysa ikinci kez yayinlama
        if m:
            durum[kd] = dict(durum.get(kd, {}), yayin=m['timestamp'], media=m['id'], link=m.get('permalink'), not_='baska yoldan yayinlanmis')
            kaydet(durum, 'ig: yayinda bulundu', sil=[p['dosya']]); continue
        r =_istek(f'{G}/{IGID}/media_publish', {'creation_id': kap, 'access_token': TOK})
        m = al(r['id'], fields='permalink,timestamp')
        durum[kd] = dict(durum.get(kd, {}), yayin=m.get('timestamp'), media=r['id'], link=m.get('permalink'))
        kaydet(durum, 'ig: yayinlandi', sil=[p['dosya']])
        log(kd, 'YAYINLANDI', m.get('permalink'))


def kontrol():
    hesap = hesap_kontrol(); plan = plan_oku(); sonuc = {'zaman': simdi().isoformat(timespec='seconds'), 'hesap': hesap, 'ogeler': {}}
    durum = durum_oku()
    for p in plan:
        if durum.get(p['kimlik'], {}).get('yayin'):
            sonuc['ogeler'][p['kimlik']] = 'yayinda'; continue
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
            kap = kap_olustur(video(p), p['aciklama'], p.get('kapak_url'))   # YAYINLANMAZ: kap 24 saatte kendiliginden duser
            sonuc.setdefault('deneme', {})[kd] = f'kap {kap} FINISHED (yayinlanmadi)' if kap else 'kap hazirlanamadi'
    log(json.dumps(sonuc, ensure_ascii=False))
    (D / 'kontrol.json').write_text(json.dumps(sonuc, ensure_ascii=False, indent=1), encoding='utf-8')
    kaydet(durum, 'ig: kontrol', sil=['deneme.txt'])


if __name__ == '__main__':
    {'yayin': yayin, 'kontrol': kontrol}[sys.argv[1]]()
