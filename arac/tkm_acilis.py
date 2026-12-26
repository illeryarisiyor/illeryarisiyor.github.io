"""TAŞ-KAĞIT-MAKAS sonucu video ile aynı anda açılsın (cihan 22 Ara: "haritada videoyla aynı saatte açıklanmalı").
tkm_acilis.yml çalıştırır.
  bekle : oyu kapanmış, videosu yazılmış ama siteye açılmamış en yeni turu bulur; videosu herkese açık olana kadar 30 sn'de bir
          oEmbed'e bakar (kota harcamaz, en çok 90 dk). Açılınca GITHUB_OUTPUT'a acik=1 yazar.
  bul   : yalnız bekleyen tur var mı, onu yazar (deneme).
Eli burası açmaz, tkm_tur.py açar. İş günlüğü herkese açık: el ve yayınlanmamış videonun kimliği yazdırılmaz."""
import datetime, json, os, re, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tkm_tur as T  # noqa: E402


def bekleyen():
    """Açılmayı bekleyen en yeni tur ya da None."""
    simdi = datetime.datetime.now(T.G.TZ).isoformat(timespec='seconds')
    ayar = json.loads((T.D / 'ayar.json').read_text(encoding='utf-8'))
    acik = {t['tur'] for t in json.loads((T.SITE / 'turlar.json').read_text(encoding='utf-8'))['turlar'] if t.get('hamiyet')}
    L = [t for t in ayar['turlar'] if t.get('video') and t['bit'] <= simdi and t['tur'] not in acik]
    return max(L, key=lambda t: t['tur']) if L else None


def acilis_zamani(t):
    """Turun açılış zamanı (TSİ): '26 Aralık 11:00' -> datetime; okunamazsa None. Yıl, turun kapandığı günden çıkar."""
    m = re.fullmatch(r'\s*(\d{1,2})\s+(\S+)\s+(\d{1,2})[:.](\d{2})\s*', t.get('acilis') or '')
    if not m or m[2] not in T.AY:
        return None
    try:
        bit = datetime.datetime.fromisoformat(t['bit']).astimezone(T.G.TZ)
        ay = T.AY.index(m[2]) + 1
        yil = bit.year + ((ay, int(m[1])) < (bit.month, bit.day))   # 31 Aralık'ta kapanan tur Ocak'ta açılabilir
        return datetime.datetime(yil, ay, int(m[1]), int(m[3]), int(m[4]), tzinfo=T.G.TZ)
    except (KeyError, ValueError):
        return None


def vakti_mi(t, simdi):
    """Açılışa 65 dk kaladan 40 dk sonrasına kadar. 65: saatlik güncelleme hangi dakikada olursa olsun mutlaka bu aralığa düşer."""
    a = acilis_zamani(t)
    if a is None:
        return simdi.hour == 7
    return a - datetime.timedelta(minutes=65) <= simdi <= a + datetime.timedelta(minutes=40)


def bekle(dakika=90):
    t = bekleyen()
    if not t:
        print('tkm acilis: açılacak tur yok'); return False
    # kendiliğinden tetiklenince yalnız açılış yakınken bekle (gün boyu boşuna çalışmasın); elle çalıştırma hep bekler
    if os.environ.get('GITHUB_EVENT_NAME') in ('workflow_run', 'schedule') and not vakti_mi(t, datetime.datetime.now(T.G.TZ)):
        print('tkm acilis: açılış saati değil'); return False
    son = time.monotonic() + dakika * 60
    print(f"tkm acilis: {t['tur']}. turun videosu bekleniyor", flush=True)
    while not T.oembed_acik(t['video']):
        if time.monotonic() > son:
            print('tkm acilis: video bu sürede yayınlanmadı, saatlik iş açacak'); return False
        time.sleep(30)
    print(f"tkm acilis: {t['tur']}. turun videosu yayında"); return True


if __name__ == '__main__':
    if sys.argv[1:] == ['bekle']:
        if bekle() and os.environ.get('GITHUB_OUTPUT'):
            with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as h:
                h.write('acik=1\n')
    else:
        t = bekleyen()
        print('bekleyen tur:', t['tur'] if t else 'yok')
