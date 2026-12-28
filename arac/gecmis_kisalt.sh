#!/usr/bin/env bash
# Gizli deponun (oy-kayitlari) eski sürümlerini siler: dosyalar aynı kalır, geçmiş tek commit'e iner.
# cihan 27 Ara 2026 karar kartı "Evet, düzenli silinsin": 20 günde bir, önce yedek. YouTube kuralı: silinen yorumun eski hali 30 günü geçmesin.
#   gecmis_kisalt.sh KLON [--gun 20] [--saat 4] [--simdi]
# Yedek: temizlikten önceki geçmiş aynı gizli depoda "gecmis-yedek" dalında 6 gün durur, sonra o dal da silinir.
#   Geri almak için: git push --force origin gecmis-yedek:main
# DURDURMAK için: gizli depoya izleme/gecmis-dur.txt koy.
# Yalnız saatlik işin en sonunda, her şey gönderildikten sonra çalışır. Arada başkası gönderdiyse (lease tutmaz) bir şey değişmez, sonraki gün yeniden denenir.
set -euo pipefail
cd "$1"; shift
GUN=20; SAAT=4; SIMDI=0
while [ $# -gt 0 ]; do case $1 in --gun) GUN=$2; shift 2;; --saat) SAAT=$2; shift 2;; --simdi) SIMDI=1; shift;; *) echo "bilinmeyen: $1"; exit 2;; esac; done
[ -f izleme/gecmis-dur.txt ] && { echo "geçmiş temizliği durduruldu"; exit 0; }
[ $SIMDI = 1 ] || [ "$((10#$(TZ=Europe/Istanbul date +%H)))" = "$SAAT" ] || exit 0
[ -z "$(git status --porcelain)" ] || { echo "klon temiz değil, atlandı"; exit 1; }
if [ "$(git rev-parse --is-shallow-repository)" = true ]; then git fetch -q --unshallow origin main; else git fetch -q origin main; fi
simdi=$(date +%s); D=refs/heads/gecmis-yedek
# 1) süresi dolan yedek dalı (yaşı, dalı doğuran temizliğin tarihinden: main'in ilk commit'i)
kokler=$(git rev-list --max-parents=0 origin/main)
[ "$(wc -w <<<"$kokler")" = 1 ] || echo "::warning::gizli depoda birden çok başlangıç var: eski geçmiş geri yüklenmiş olabilir"
ilk=$(for k in $kokler; do git log -1 --format=%ct "$k"; done | sort -n | head -1); yas=$(( (simdi - ilk) / 86400 ))
if [ -n "$(git ls-remote origin $D)" ] && [ $yas -ge 6 ]; then git push -q origin --delete gecmis-yedek; echo "yedek dalı silindi ($yas gün)"; fi
# 2) geçmişi kısalt
[ $yas -ge "$GUN" ] || [ "$(wc -w <<<"$kokler")" != 1 ] || { echo "geçmiş $yas günlük, sıra gelmedi"; exit 0; }
eski=$(git rev-parse origin/main); agac=$(git rev-parse 'origin/main^{tree}'); sayi=$(git rev-list --count origin/main)
yeni=$(git commit-tree -m "Gecmis temizlendi" -m "onceki: $eski" "$agac")
[ "$(git rev-parse "$yeni^{tree}")" = "$agac" ] || { echo "HATA: dosyalar farklı"; exit 1; }
git push -q --force origin "$eski:$D"
[ "$(git ls-remote origin $D | cut -f1)" = "$eski" ] || { echo "HATA: yedek dalı yazılamadı, geçmişe dokunulmadı"; exit 1; }
git push -q --force-with-lease=main:"$eski" origin "$yeni:refs/heads/main"
echo "geçmiş temizlendi: $sayi sürüm -> 1, dosyalar aynı"
