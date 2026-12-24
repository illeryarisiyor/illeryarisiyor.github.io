"""Gizli depodaki ek oyun (varsa): kodu oyun açıklanana kadar herkese açık depoda durmasın diye veri/dev/dev_oyun.py'dedir.
Yoksa ya da yüklenemezse EK = None olur; harita, cevaplar ve diğer oyunlar etkilenmez.
Kullanım: python arac/ek_oyun.py [--cikti KLASOR]"""
import importlib.util, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from veri import V  # noqa: E402

EK = None


def yukle():
    global EK
    f = V / 'dev' / 'dev_oyun.py'
    if EK is None and f.exists():
        try:
            s = importlib.util.spec_from_file_location('dev_oyun', f); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); EK = m
        except Exception as e:
            print('ek oyun yüklenemedi:', type(e).__name__)
    return EK


def bu_mu(baslik):
    return bool(yukle()) and EK.bu_mu(baslik)


def haritaya(metin):
    """Oyunun yorumunda haritaya sayılacak il metni (yemek adları çıkarılmış)."""
    try:
        return EK.haritaya(metin)
    except Exception:
        return metin


if __name__ == '__main__':
    import kota
    if yukle():
        a = sys.argv[1:]
        EK.calis(a[1] if a[:1] == ['--cikti'] else None)
        if not a:
            kota.yaz()
