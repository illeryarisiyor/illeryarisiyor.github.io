"""karate-katki.json: karate.html'deki "İller Karatesi'ne katkıda bulunanlar" (cihan 1 Oca 2027: "sadece İller Karatesi videosuna yazılan yorumlardaki kişiler listelenmeli").
Kaynak: videolar.json'daki karate bölümlerinin YouTube yorumları + başlığında İller Karatesi geçen Reels yorumları. Kanalın kendi yorumları ve gizlenen adlar çıkmaz.
Ham kayıt gizli depoda (veri/karate/katki.json): {video: {n: yorum sayısı, k: [[platform, ad, yorum]]}}; yorum METNİ tutulmaz. Yorum sayısı değişmeyen video yeniden okunmaz
(saatte 1-3 birim); günde bir kez hepsi okunur, silinen yorumun adı en geç ertesi gün listeden düşer.
Site satırı: [platform, ad, rütbe sırası, kaç bölüme yazdı, yorum sayısı]"""
import json, os, urllib.parse, urllib.request
from collections import defaultdict
from datetime import datetime, timedelta, timezone

import guncelle as G
import rutbe_site as R

D = G.V / 'karate/katki.json'
CIKTI = G.K / 'karate-katki.json'
KARATE = 'i̇ller karatesi'


def yt_oku(v):
    say, tok = defaultdict(int), None

    def ekle(s):
        ad = (s.get('authorDisplayName') or '').strip().lstrip('@')
        if ad and (s.get('authorChannelId') or {}).get('value') != G.KANAL: say[ad] += 1
    while True:
        r = G.api_dene('commentThreads', part='snippet,replies', videoId=v, maxResults=100, textFormat='plainText', **({'pageToken': tok} if tok else {}))
        for th in r.get('items', []):
            ekle(th['snippet']['topLevelComment']['snippet'])
            for c in (th.get('replies') or {}).get('comments', []): ekle(c['snippet'])
        tok = r.get('nextPageToken')
        if not tok: return [['yt', a, n] for a, n in say.items()]


def youtube(eski, hepsi):
    vids = [v['id'] for s in json.loads((G.K / 'videolar.json').read_text(encoding='utf-8'))['seriler'] if s['k'] == 'karate' for v in s['v']]
    out = {v: eski[v] for v in vids if v in eski}
    for i in range(0, len(vids), 50):
        for x in G.api_dene('videos', part='statistics', id=','.join(vids[i:i + 50])).get('items', []):
            v, n = x['id'], int(x['statistics'].get('commentCount', 0))
            if not hepsi and v in eski and eski[v]['n'] == n: continue
            try: out[v] = {'n': n, 'k': yt_oku(v) if n else []}
            except G.YorumKapali: out[v] = {'n': n, 'k': []}
    return out


def ig_g():
    tok = os.environ.get('IG_TOKEN')
    if not tok or not os.environ.get('IG_ID'): return None

    def g(yol, **p):
        return json.loads(urllib.request.urlopen('https://graph.facebook.com/v22.0/' + yol + '?' + urllib.parse.urlencode({**p, 'access_token': tok}), timeout=60).read())
    return g


def instagram(eski, hepsi, g, igid):
    kendi, out = (g(igid, fields='username').get('username') or '').lower(), {}
    for m in G.ig_tumu(g, f'{igid}/media', fields='id,caption,comments_count', limit=50):
        if KARATE not in (m.get('caption') or '').split('\n')[0].lower(): continue
        v, n = 'ig' + m['id'], int(m.get('comments_count') or 0)
        if not hepsi and v in eski and eski[v]['n'] == n: out[v] = eski[v]; continue
        say = defaultdict(int)
        for c in G.ig_tumu(g, f"{m['id']}/comments", fields='id,username,replies{id,username}', limit=100) if n else []:
            for y in (c, *(c.get('replies') or {}).get('data', [])):
                ad = (y.get('username') or '').strip()
                if ad and ad.lower() != kendi: say[ad] += 1
        out[v] = {'n': n, 'k': [['ig', a, x] for a, x in say.items()]}
    return out


def site_yaz(video):
    gizli, gun, bugun = G.gizli(), R.gunler(), datetime.now(timezone(timedelta(hours=3))).date().isoformat()
    kisi = defaultdict(lambda: [0, 0])
    for v in video.values():
        for p, ad, n in v['k']:
            if G.ozet(ad) not in gizli: kisi[p, ad][0] += 1; kisi[p, ad][1] += n
    L = [[p, ad, R.sira(sum(z < bugun for z in gun.get((p, R.ozet(ad)), ()))), b, n] for (p, ad), (b, n) in kisi.items()]
    L.sort(key=lambda x: (-x[3], -x[4], -x[2], x[1].lower()))
    R.yaz(CIKTI.name, {'k': L})
    print(f'karate katkı: {len(video)} video, {len(L)} kişi')


def main(ig=None, igid=None):
    eski = json.loads(D.read_text(encoding='utf-8')) if D.exists() else {}
    bugun = datetime.now(G.TZ).date().isoformat(); hepsi = eski.get('tam') != bugun; video, tamam = {}, True
    ev = eski.get('video', {})
    for ad, is_, sec in (('youtube', lambda e: youtube(e, hepsi), lambda v: not v.startswith('ig')), ('instagram', lambda e: instagram(e, hepsi, ig or ig_g(), igid or os.environ.get('IG_ID')), lambda v: v.startswith('ig'))):
        e = {k: v for k, v in ev.items() if sec(k)}
        try: video.update(is_(e))
        except Exception as h: print(f'karate katkı: {ad} okunamadı, eski liste kalır ({type(h).__name__} {str(h)[:100]})'); video.update(e); tamam = False
    D.parent.mkdir(parents=True, exist_ok=True)
    D.write_text(json.dumps({'tam': bugun if tamam else eski.get('tam'), 'video': video}, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    site_yaz(video)


if __name__ == '__main__': main()
