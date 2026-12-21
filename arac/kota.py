"""YouTube API kota sayacı (tahmini). Gün (Pasifik saati: YouTube kotası o saatte sıfırlanır) -> birim. izleme/kota.json"""
import datetime, json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from veri import V   # gizli depo (cihan 21 Ara)
F = V / 'izleme' / 'kota.json'
_bekleyen = 0


def ekle(birim):
    global _bekleyen
    _bekleyen += birim


def bugun():
    """Bugunun (Pasifik gunu) tahmini kullanimi: kaydedilen + bu calistirmada bekleyen."""
    gun = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=8)).strftime('%Y-%m-%d')
    try:
        d = json.loads(F.read_text(encoding='utf-8')) if F.exists() else {}
    except Exception:
        d = {}
    return d.get(gun, 0) + _bekleyen


def yaz():
    global _bekleyen
    if not _bekleyen:
        return
    gun = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=8)).strftime('%Y-%m-%d')
    F.parent.mkdir(exist_ok=True)
    d = json.loads(F.read_text(encoding='utf-8')) if F.exists() else {}
    d[gun] = d.get(gun, 0) + _bekleyen
    d = dict(sorted(d.items())[-30:])
    F.write_text(json.dumps(d, indent=0), encoding='utf-8')
    _bekleyen = 0
