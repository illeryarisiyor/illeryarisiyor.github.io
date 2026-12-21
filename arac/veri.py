"""Ham kişi kayıtlarının yeri (cihan 21 Ara: "güvenlik katmanımız olsun").

Kişi bazlı ham kayıtlar (oylar/, izleme/, tkm/, efsane11 ham dosyaları) herkese açık site deposunda DEĞİL,
gizli illeryarisiyor/oy-kayitlari deposunda durur. Site deposunda sadece sitenin gösterdiği hesaplanmış
sonuçlar kalır (data.json, kazananlar.json, efsane11/sonuc.json, hikaye/).

Yer: VERI_DIR ortam değişkeni, yoksa site kökündeki veri/ klasörü (gizli deponun klonu; site deposunda .gitignore'da).
GitHub Actions'ta gizli depo VERI_TOKEN ile veri/ klasörüne çekilir. Bilgisayarda: harita\\site\\veri.
Gizli depo yoksa iş DURUR: boş kayıtla hesaplanıp haritanın sıfırlanması engellenir."""
import os
from pathlib import Path

K = Path(__file__).resolve().parent.parent          # site kökü (herkese açık)
V = Path(os.environ.get('VERI_DIR') or (K / 'veri')).resolve()   # gizli ham kayıtlar

if not (V / 'oylar' / 'yt-api.csv').exists():
    raise SystemExit(f'HATA: gizli veri deposu bulunamadı ({V}). Harita sıfırlanmasın diye durduruldu. '
                     'Actions: VERI_TOKEN gizli anahtarı / oy-kayitlari deposu; bilgisayar: harita\\site\\veri klonu.')
