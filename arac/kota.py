"""YouTube API kota sayacı (tahmini). Gün (Pasifik saati: YouTube kotası o saatte sıfırlanır) -> birim. izleme/kota.json"""
import datetime, json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from veri import V   # gizli depo (cihan 21 Ara)
F = V / 'izleme' / 'kota.json'
PC = V / 'izleme' / 'kota-pc.json'   # bilgisayarın harcaması: {"gun": Pasifik günü, "birim": ayrılan}; bilgisayar harcamadan ÖNCE yazar
GERCEK = V / 'izleme' / 'kota-gercek.json'   # Google sayfasında okunan gerçek sayı (bilgisayar yazar: kota_oku_yaz.py)
LIMIT_YAZMA = 8000   # cihan: YouTube yazma işleri (cevap, etiket, kapak) günde toplam 8.000 birimde durur; kalan 2.000 oy sayımı ve denetimin


def pasifik_gun(u=None):
    """YouTube kota günü: Pasifik gece yarısı değişir (kışın 11:00, yaz saatinde 10:00 TSİ)."""
    u = u or datetime.datetime.now(datetime.timezone.utc)

    def pazar(ay, n):
        d = datetime.datetime(u.year, ay, 1, tzinfo=datetime.timezone.utc)
        return d + datetime.timedelta(days=(6 - d.weekday()) % 7 + 7 * (n - 1))
    yaz_ = pazar(3, 2) + datetime.timedelta(hours=10) <= u < pazar(11, 1) + datetime.timedelta(hours=9)
    return (u - datetime.timedelta(hours=7 if yaz_ else 8)).strftime('%Y-%m-%d')
_bekleyen = 0


def gercekle(gh, pc, g, u=None):
    """Google'da okunan gerçek sayıya göre toplam (cihan 27 Ara: "taramadan önce kotayı canlı kontrol etsin").
    g: izleme/kota-gercek.json {zaman, birim, gh, pc}; gh/pc = okuma anındaki sayaçlar. Gerçek + o andan sonraki harcama ile sayacın BÜYÜĞÜ.
    Kayıt yoksa, bozuksa, ileri tarihliyse ya da başka kota gününe aitse yok sayılır: sayaç geçerli kalır."""
    u = u or datetime.datetime.now(datetime.timezone.utc)
    try:
        z = datetime.datetime.fromisoformat(g['zaman'].replace('Z', '+00:00'))
        n = [g['birim'], g['gh'], g['pc']]
        if any(type(x) is not int or not 0 <= x <= 50000 for x in n) or z > u + datetime.timedelta(minutes=5) or pasifik_gun(z) != pasifik_gun(u):
            return gh + pc
        return max(gh + pc, n[0] + max(0, gh - n[1]) + max(0, pc - n[2]))
    except Exception:
        return gh + pc


def ekle(birim):
    global _bekleyen
    _bekleyen += birim


def bugun():
    """Bugunun (Pasifik gunu) tahmini kullanimi: kaydedilen + bu calistirmada bekleyen."""
    gun = pasifik_gun()
    try:
        d = json.loads(F.read_text(encoding='utf-8')) if F.exists() else {}
    except Exception:
        d = {}
    return d.get(gun, 0) + _bekleyen


def toplam():
    """GitHub + bilgisayar, bugünkü toplam; Google'da okunan sayı daha yüksekse o (gercekle). Kayıtlardan biri okunamazsa None: yazma işleri durur (güvenli taraf)."""
    try:
        d = json.loads(F.read_text(encoding='utf-8'))
        p = json.loads(PC.read_text(encoding='utf-8'))
        gun = pasifik_gun()
        if p['gun'] > gun:
            return None
        gh, pc = int(d.get(gun, 0)) + _bekleyen, int(p['birim']) if p['gun'] == gun else 0
    except Exception:
        return None
    try:
        g = json.loads(GERCEK.read_text(encoding='utf-8'))
    except Exception:
        g = None
    return gercekle(gh, pc, g)


def yazabilir(birim=50, esik=LIMIT_YAZMA):
    t = toplam()
    return t is not None and t + birim <= esik


def yaz():
    global _bekleyen
    if not _bekleyen:
        return
    gun = pasifik_gun()
    F.parent.mkdir(exist_ok=True)
    try:
        d = json.loads(F.read_text(encoding='utf-8')) if F.exists() else {}
        d[gun] = int(d.get(gun, 0))
    except Exception:   # bozuk kaydın üstüne yazma: toplam() None kalsın, cevaplar dursun; sayım sürer
        print('::error::KOTA KAYDI BOZUK (izleme/kota.json): YouTube cevapları durdu, oy sayımı sürüyor')
        return
    d[gun] = d.get(gun, 0) + _bekleyen
    d = dict(sorted(d.items())[-30:])
    F.write_text(json.dumps(d, indent=0), encoding='utf-8')
    _bekleyen = 0
