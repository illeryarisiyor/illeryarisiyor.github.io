"""LİSTELERDEKİ YORUM METNİ VE ADLAR EN GEÇ 21 GÜNDE SİLİNSİN (cihan 27 Ara). Yedekler 7 gün durur: 21 + 7 = 28, kuralın 30 gününden kısa.
Oy kayıtları burada değil, silinen.py'de: onlar her gün yeniden okunarak tazelenir. Burası yeniden okunmayan inceleme listeleri, cevap kayıtları ve çalışma dosyaları.

  python arac/liste_sure.py rapor|sil  [--pc YOUTUBE-KANAL] [--calisma KLASÖR ...] [--onay] [--bugun YYYY-AA-GG]
     (seçeneksiz)   gizli depodaki listeler
     --pc           bilgisayardaki elle cevap kayıtları ve listeler
     --calisma      video çalışma dosyaları: 21 günden eski dosyanın içindeki izleyici adı 'izleyici' olur, yorum metni boşalır; dosya kalır
  sil, --onay yazılmadıkça yalnız rapor verir. Çıktı yalnız sayı ve dosya yoludur, ad ya da metin asla."""
import csv, datetime, io, json, os, re, secrets, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
SURE = 21
# (yol, tarih sütunu): tarihi eski satır gider. Tarihi okunamayan satır dosyanın yaşına bakılarak gider.
DEPO = [('dev/emin-degil.csv', 2), ('yilbasi/adini-goremeyenler.csv', 5), ('yilbasi/geri-gelen-oylar.csv', 3), ('yilbasi/kayda-girmeyenler.csv', 4), ('oylar/yanit-log.csv', 0)]
PC = [('iller-kapisiyor/yorumlar/yanitlananlar.csv', 5), ('iller-kapisiyor/yorumlar/kontrol-gunlugu.csv', 0), ('iller-kapisiyor/yorumlar/aboneler.csv', 2),
      ('iller-kapisiyor/yorumlar/il-sayimi.csv', 3), ('illeryarisiyor/ortak/youtube-oauth/elle-cevaplanan.csv', 0),
      ('iller-kapisiyor/harita/site/veri/yilbasi/geri-gelen-oylar.csv', 3), ('iller-kapisiyor/harita/site/veri/yilbasi/kayda-girmeyenler.csv', 4)]
PC_DOSYA = ['illeryarisiyor/ortak/youtube-oauth/kanal-cevaplari.txt']      # tarihsiz döküm: dosyanın kendisi gider
UZANTI = {'.json', '.csv', '.tsv', '.txt', '.md', '.srt', '.log', '.py', '.js', '.html'}
ATLA = {'.git', 'node_modules', 'veri', 'veri-yedegi', 'sohbet-yedegi', 'youtube-oauth', '__pycache__'}


def yaz(f, metin):
    g = f.with_name(f.name + '.yeni'); g.write_bytes(metin.encode('utf-8')); os.replace(g, f)


def oku(f):
    return f.read_bytes().decode('utf-8-sig', 'replace')


def dosya_gunu(f):
    return datetime.date.fromtimestamp(f.stat().st_mtime).isoformat()


def satirlar(kok, liste, esik):
    """(dosya, silinecek, toplam, yeni metin)"""
    for yol, sutun in liste:
        f = kok / yol
        if not f.exists():
            continue
        ham = oku(f); L = list(csv.reader(io.StringIO(ham))); kal = []; say = 0; yas = dosya_gunu(f)
        for i, r in enumerate(L):
            t = r[sutun][:10] if len(r) > sutun else ''; tarih = re.fullmatch(r'\d{4}-\d\d-\d\d', t)
            if not r or (i == 0 and not tarih):          # başlık
                kal.append(r); continue
            if (t if tarih else yas) < esik:
                say += 1
            else:
                kal.append(r)
        s = io.StringIO(); csv.writer(s, lineterminator='\r\n' if '\r\n' in ham else '\n').writerows(kal)
        yield f, say, sum(map(bool, L)) - (len(L) > 0 and L[0] in kal and not re.match(r'\d{4}-', (L[0] or [''])[min(sutun, len(L[0]) - 1)])), s.getvalue()


def depo_json(V, esik):
    """Gizli depodaki JSON kayıtları: (dosya, silinecek, toplam, yeni içerik)"""
    def al(yol):
        f = V / yol
        return f, json.loads(oku(f)) if f.exists() else None
    f, d = al('denetim/son.json')
    if d:
        n = sum(len(d.get(a, [])) for a in ('kayitsiz', 'oyun', 'elle_bak')); eski = d.get('basla', '')[:10] < esik
        yield f, n if eski else 0, n, dict(d, kayitsiz=[], oyun=[], elle_bak=[]) if eski else d
    f, d = al('izleme/aboneler.json')
    if d:
        eski = d.get('gun', '') < esik
        yield f, len(d['ozet']) if eski else 0, len(d['ozet']), dict(d, ozet=[]) if eski else d
    f, d = al('tkm/evet.json')
    if d:
        # Instagram özetleri: sayaç değişmez, 21 gündür yorumlarda görülmeyenin özeti rastgele işarete döner
        K = d['kisiler']; sil = {k for k, x in K.items() if x['p'] != 'youtube' and ':silindi-' not in k and x.get('g', x['z'])[:10] < esik}
        ig = [k for k, x in K.items() if x['p'] != 'youtube']
        d['kisiler'] = {(f"{k.split(':')[0]}:silindi-{secrets.token_hex(6)}:{k.rsplit(':', 1)[1]}" if k in sil else k): x for k, x in K.items()}
        c = d.get('cevaplanan', []); c_eski = bool(c) and max((x.get('g', x['z'])[:10] for x in K.values()), default='') < esik
        d['cevaplanan'] = [] if c_eski else c
        yield f, len(sil) + len(c) * c_eski, len(ig) + len(c), d
    for f in sorted((V / 'tkm').glob('tur-*.json')):     # ilk turda kişi listesi dosyanın içindeydi
        d = json.loads(oku(f)); n = sum(len(d.get(a) or []) for a in ('oylar', 'gecersiz', 'mukerrer_cikan'))
        if n or d.get('duzeltme'):
            eski = d.get('alindi', '')[:10] < esik
            yield f, n if eski else 0, n, {k: x for k, x in d.items() if k not in ('oylar', 'gecersiz', 'mukerrer_cikan', 'duzeltme')} if eski else d


def bilinen_adlar(V):
    A = set()
    if (V / 'oylar/adlar.json').exists():
        d = json.loads(oku(V / 'oylar/adlar.json')); A |= {x['ad'] for L in d.values() for x in L}
        ILLER.update(x.casefold() for x in d)
    for y in ('tkm/oylar.csv', 'dev/oylar.csv', 'oylar/efsane11-yt.csv'):
        if (V / y).exists():
            A |= {r['ad'] for r in csv.DictReader(io.StringIO(oku(V / y)))}
    return {a.lstrip('@').casefold() for a in A if len(a.lstrip('@')) >= 3}


SOZ = re.compile(r'[^\s"\'<>,;:()\[\]{}@|]+')
ALAN = re.compile(r'("(?:ad|kisi|kullanici|yazar|isim)"\s*:\s*")@?([^"\\]+)(")')
TIRNAK = re.compile(r'"@?([^"\\@]+)"(?!\s*:)')
ILLER = {'youtube', 'instagram', 'facebook', 'tiktok'}
YORUM = re.compile(r'("(?:yorum|yorum_metni)"\s*:\s*")(?:[^"\\]|\\.)+(")')


def adsiz(metin, A):
    """Uzun adlar her yerde; il ya da sıradan söz sanılabilecek kısa adlar yalnız ad alanında."""
    n = [0]

    def soz(m):
        if len(m[0]) >= 9 and m[0].casefold() in A:
            n[0] += 1; return 'izleyici'
        return m[0]

    def alan(m):
        if m[2].casefold() in A:
            n[0] += 1; return m[1] + 'izleyici' + m[3]
        return m[0]

    def yorum(m):
        n[0] += 1; return m[1] + m[2]

    def tirnak(m):
        if m[1].casefold() in A and m[1].casefold() not in ILLER:
            n[0] += 1; return m[0].replace(m[1], 'izleyici')
        return m[0]
    y = YORUM.sub(yorum, ALAN.sub(alan, SOZ.sub(soz, metin)))
    if n[0] >= 5:                                        # ad listesi: tırnak içinde tek başına duran kısa adlar da
        y = TIRNAK.sub(tirnak, y)
    return y, n[0]


def calisma(kok, A, esik):
    for r, ds, fs in os.walk(kok):
        ds[:] = [x for x in ds if x not in ATLA]
        for ad in fs:
            f = Path(r) / ad
            try:
                if f.suffix.lower() not in UZANTI or f.is_symlink() or f.stat().st_size > 8e6:
                    continue
                m = f.read_bytes().decode('utf-8')
            except (OSError, UnicodeDecodeError):
                continue
            y, n = adsiz(m, A)
            if n:
                yield f, n if dosya_gunu(f) < esik else 0, n, y


def main(a):
    if a[:1] not in (['rapor'], ['sil']):
        sys.exit(__doc__)
    onay = a[0] == 'sil' and '--onay' in a
    bugun = a[a.index('--bugun') + 1] if '--bugun' in a else datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=3))).strftime('%Y-%m-%d')
    esik = (datetime.date.fromisoformat(bugun) - datetime.timedelta(days=SURE)).isoformat()
    V = Path(os.environ.get('VERI_DIR') or Path(__file__).resolve().parent.parent / 'veri'); toplam = 0

    def isle(it, kok):
        nonlocal toplam
        for f, sil, hepsi, yeni in it:
            print(f"  {f.relative_to(kok).as_posix()}: {hepsi} kayıt, süresi dolan {sil}"); toplam += sil
            if sil and onay:
                yaz(f, yeni if isinstance(yeni, str) else json.dumps(yeni, ensure_ascii=False, indent=1))
    if '--pc' in a:
        K = Path(a[a.index('--pc') + 1]); isle(satirlar(K, PC, esik), K)
        for y in PC_DOSYA:
            if (K / y).exists():
                eski = dosya_gunu(K / y) < esik; toplam += eski
                print(f"  {y}: tarihsiz döküm, {'süresi doldu' if eski else 'bekliyor'}")
                if eski and onay:
                    (K / y).unlink()
    elif '--calisma' in a:
        A = bilinen_adlar(V)
        if not A:
            sys.exit('liste_sure: ad listesi okunamadı (VERI_DIR), çalışma dosyalarına dokunulmadı')
        for k in a[a.index('--calisma') + 1:]:
            if k.startswith('--'):
                break
            isle(calisma(Path(k), A, esik), Path(k))
    else:
        isle(satirlar(V, DEPO, esik), V); isle(depo_json(V, esik), V)
    print(f"liste_sure: {esik} öncesi {toplam} kayıt {'temizlendi' if onay else 'temizlenecek (deneme, dokunulmadı)'}")


if __name__ == '__main__':
    main(sys.argv[1:])
