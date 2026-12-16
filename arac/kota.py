"""YouTube API kota sayacı (tahmini). Gün (Pasifik saati: YouTube kotası o saatte sıfırlanır) -> birim. izleme/kota.json"""
import datetime, json
from pathlib import Path
F = Path(__file__).resolve().parent.parent / 'izleme' / 'kota.json'
_bekleyen = 0


def ekle(birim):
    global _bekleyen
    _bekleyen += birim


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
