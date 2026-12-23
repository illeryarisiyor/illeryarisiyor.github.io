"""TAŞ-KAĞIT-MAKAS sonucu video ile aynı anda açılsın (cihan 22 Ara: "haritada videoyla aynı saatte açıklanmalı").
tkm_acilis.yml çalıştırır.
  bekle : oyu kapanmış, videosu yazılmış ama siteye açılmamış en yeni turu bulur; videosu herkese açık olana kadar 30 sn'de bir
          oEmbed'e bakar (kota harcamaz, en çok 90 dk). Açılınca GITHUB_OUTPUT'a acik=1 yazar.
  bul   : yalnız bekleyen tur var mı, onu yazar (deneme).
Eli burası açmaz, tkm_tur.py açar. İş günlüğü herkese açık: el ve yayınlanmamış videonun kimliği yazdırılmaz."""
import datetime, json, os, sys, time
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


def bekle(dakika=90):
    # saatlik işten tetiklenince yalnız sabah saatinde bekle (gün boyu boşuna çalışmasın)
    if os.environ.get('GITHUB_EVENT_NAME') == 'workflow_run' and datetime.datetime.now(T.G.TZ).hour != 7:
        print('tkm acilis: sabah saati değil'); return False
    t = bekleyen()
    if not t:
        print('tkm acilis: açılacak tur yok'); return False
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
