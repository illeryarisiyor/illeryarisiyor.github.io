// Sekmenin altındaki "Bölümler" kutusu (cihan 27 Ara): serinin videoları tarihe göre, sayfadan çıkmadan izlenir.
// Kullanım: <div class="card" data-bolumler="bulusuyor,destekci"></div> <script src="videolar.js" defer></script>   ("hepsi" = bütün seriler)
// data-sekme="1": bölümlü seri (Karate, cihan 1 Oca 2027): "Tam bölümler" ve "Kısalar" sekmesi, 1. bölümden başlar, biten videodan sonrakine kendiliğinden geçer.
// Veri videolar.json (arac/videolar.py). YouTube oynatıcısı yalnız dokununca yüklenir ve çerezsiz adresten (youtube-nocookie.com) gelir.
(() => {
  const kutu = document.querySelector('[data-bolumler]');
  if (!kutu) return;
  kutu.hidden = true;
  const AY = ['Ocak', 'Şubat', 'Mart', 'Nisan', 'Mayıs', 'Haziran', 'Temmuz', 'Ağustos', 'Eylül', 'Ekim', 'Kasım', 'Aralık'];
  const GUN = ['Pazar', 'Pazartesi', 'Salı', 'Çarşamba', 'Perşembe', 'Cuma', 'Cumartesi'];
  const esc = s => String(s).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const gun = t => t.slice(0, 10);
  const tarih = t => { const [y, a, g] = gun(t).split('-').map(Number); return {g, ay: AY[a - 1], hg: GUN[new Date(y, a - 1, g).getDay()]}; };
  const uzun = t => { const x = tarih(t); return `${x.g} ${x.ay} ${x.hg}`; };
  const adres = v => `https://www.youtube.com/${v.d ? 'shorts/' : 'watch?v='}${v.id}`;
  const st = document.createElement('style');
  st.textContent = `
.blm{margin-top:18px;padding:16px;scroll-margin-top:70px}
.blm h2{margin:0;color:var(--yel);font-size:26px}
.blm .bl-alt{margin:2px 0 12px;color:var(--mut);font-size:14px}
.bl-seri{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:14px}
.bl-seri button{background:#3C2660;color:var(--txt);border:3px solid var(--ink);border-radius:999px;padding:7px 14px;font-size:15px;cursor:pointer}
.bl-seri button[aria-pressed=true]{background:var(--yel);color:var(--ink)}
.bl-ic{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:18px;align-items:start}
.bl-ic.yatay{grid-template-columns:minmax(0,1.5fr) minmax(0,1fr)}
.bl-ek{position:relative;width:100%;aspect-ratio:16/9;margin:0 auto;border:4px solid var(--ink);border-radius:18px;overflow:hidden;background:#140B28}
.bl-ek.dik{aspect-ratio:9/16;max-width:320px}
.bl-ek iframe,.bl-ek .bl-ac,.bl-ek img{position:absolute;inset:0;width:100%;height:100%;border:0}
.bl-ek img{object-fit:cover}
.bl-ac{padding:0;background:none;cursor:pointer}
.bl-ac i{position:absolute;left:50%;top:50%;width:76px;height:76px;margin:-38px 0 0 -38px;border-radius:50%;background:var(--red);border:4px solid #fff;box-shadow:0 5px 0 rgba(0,0,0,.45);transition:transform .12s}
.bl-ac i:after{content:"";position:absolute;left:27px;top:18px;border:16px solid transparent;border-left:25px solid #fff;border-right:0}
.bl-ac:hover i{transform:scale(1.08)}
.bl-bas{margin:10px auto 0;text-align:center;font-size:15px;line-height:1.35;max-width:560px}
.bl-bas b{display:block;color:var(--yel);font-size:18px}
.bl-cta{display:flex;justify-content:center;margin-top:10px}
.bl-cta .btn{font-size:16px;padding:8px 16px}
.bl-tar{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:10px;font-size:15px}
.bl-tar input{background:#fff;color:#2a1640;border:3px solid var(--ink);border-radius:12px;padding:7px 10px;font:inherit;font-size:16px}
.bl-tar span{color:var(--mut);font-size:13px}
.bl-ls{list-style:none;margin:0;padding:3px}
.bl-ls button{width:100%;display:flex;align-items:center;gap:12px;text-align:left;background:#3C2660;color:var(--txt);border:3px solid var(--ink);border-radius:16px;padding:7px 10px;margin-bottom:8px;cursor:pointer;font:inherit}
.bl-ls button:hover{filter:brightness(1.12)}
.bl-ls button[aria-current=true]{background:#7A5408;border-color:var(--gold)}
.bl-ls .t{flex:0 0 64px;text-align:center;line-height:1.1;color:var(--yel);font-size:13px}
.bl-ls .t b{display:block;font-size:24px}
.bl-ls .a{flex:1;min-width:0;font-size:14px;line-height:1.3;display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:2;overflow:hidden}
.bl-ls .y{flex:none;background:var(--red);color:#fff;border:2px solid var(--ink);border-radius:9px;font-size:11px;padding:1px 7px}
.blm button:focus-visible,.blm input:focus-visible{outline:3px solid #fff;outline-offset:2px}
@media (max-width:760px){.bl-seri{flex-wrap:nowrap;overflow-x:auto;margin-right:-16px;padding-bottom:4px}.bl-seri button{flex:none}.bl-ic,.bl-ic.yatay{grid-template-columns:minmax(0,1fr)}.bl-ek.dik{max-width:270px}.blm h2{font-size:22px}}`;
  document.head.appendChild(st);

  fetch('videolar.json?' + Date.now()).then(r => r.json()).then(d => {
    const ist = kutu.dataset.bolumler, S = ist === 'hepsi' ? d.seriler : ist.split(',').map(k => d.seriler.find(s => s.k === k)).filter(Boolean);
    if (!S.length) return;
    const sekme = 'sekme' in kutu.dataset && S.length === 1, ana = S[0];
    if (sekme) S.splice(0, 1, ...[['uzun', '🎬 Tam bölümler', 0], ['kisa', '📱 Kısalar', 1]].map(([k, ad, dik]) => ({k: ana.k + '-' + k, ad, v: ana.v.filter(x => !!x.d === !!dik).sort((a, b) => a.t < b.t ? -1 : 1)})).filter(x => x.v.length));
    let s, v, syf;
    kutu.classList.add('blm');
    kutu.innerHTML = `<h2 class="h"></h2><p class="bl-alt">${sekme ? 'Bir bölüme dokun, burada izle. Bitince sıradaki bölüm kendiliğinden başlar.' : 'Bir tarihe dokun, o gün yayınlanan videoyu burada izle.'}</p>
      <div class="bl-seri" role="group" aria-label="Seri seç"${S.length < 2 ? ' hidden style="display:none"' : ''}>${S.map((x, i) => `<button type="button" class="h" data-i="${i}">${esc(x.ad)}</button>`).join('')}</div>
      <div class="bl-ic"><div><div class="bl-ek"></div><div class="bl-bas" aria-live="polite"></div>
        <div class="bl-cta"><a class="btn yt" target="_blank" rel="noopener">💬 YouTube'da yorum yaz</a></div></div>
        <div><label class="bl-tar"${sekme ? ' hidden style="display:none"' : ''}>📅 Tarih seç <input type="date"><span aria-live="polite"></span></label><ol class="bl-ls"></ol></div></div>`;
    const q = x => kutu.querySelector(x), ek = q('.bl-ek'), ls = q('.bl-ls'), giris = q('input'), not = q('.bl-tar span');

    const isaret = () => ls.querySelectorAll('button').forEach(b => b.setAttribute('aria-current', b.dataset.id === (v && v.id)));
    function goster(yeni, oynat) {
      v = yeni;
      ek.classList.toggle('dik', !!v.d);
      q('.bl-ic').classList.toggle('yatay', !v.d);
      if (oynat) {
        calan = v.id; bitti = '';
        ek.innerHTML = `<iframe src="https://www.youtube-nocookie.com/embed/${v.id}?autoplay=1&playsinline=1&rel=0&hl=tr${sekme ? '&enablejsapi=1&origin=' + encodeURIComponent(location.origin) : ''}" title="${esc(v.ad)}" allow="autoplay; encrypted-media; picture-in-picture; fullscreen" allowfullscreen referrerpolicy="strict-origin-when-cross-origin"></iframe>`;
        if (sekme) dinle(ek.firstChild);
      } else {
        calan = '';
        ek.innerHTML = `<button type="button" class="bl-ac" aria-label="Oynat: ${esc(v.ad)}"><img loading="lazy" alt="" src="https://i.ytimg.com/vi/${v.id}/hqdefault.jpg"><i></i></button>`;
        ek.firstChild.onclick = () => goster(v, true);
      }
      yaz();
    }
    function yaz() {
      q('.bl-bas').innerHTML = `<b class="h">${uzun(v.t)}</b>${esc(v.ad)}`;
      q('.bl-cta a').href = adres(v);
      giris.value = gun(v.t);
      isaret();
    }
    // Kendiliğinden geçiş: oynatıcı "bitti" (0) deyince sıradaki aynı oynatıcıda açılır (yeni çerçeve açılsa telefon kendiliğinden başlatmaz).
    // YouTube'un playlist= parametresi kullanılmaz: 1. bölümü atlayıp 2.'den başlatıyordu (1 Oca denemesi). Tam bölümler bitince kısalar başlar.
    let calan = '', bitti = '';
    const YT = 'https://www.youtube-nocookie.com', yolla = (f, o) => f.contentWindow.postMessage(JSON.stringify({id: 1, channel: 'widget', ...o}), YT);
    const dinle = f => { f.onload = () => { let n = 0; const z = setInterval(() => { if (++n > 20 || !f.isConnected) return clearInterval(z); yolla(f, {event: 'listening'}); }, 500); }; };
    if (sekme) addEventListener('message', e => {
      const f = ek.querySelector('iframe');
      if (!f || e.source !== f.contentWindow || e.origin !== YT) return;
      let b; try { b = JSON.parse(e.data).info; } catch { return; }
      if (!b || b.playerState !== 0 || (b.videoData && b.videoData.video_id !== calan) || bitti === calan) return;
      bitti = calan;
      const y = S.findIndex(x => x.v.some(w => w.id === calan)), l = S.slice(y).flatMap((x, n) => x.v.map(w => [y + n, w])), c = l[l.findIndex(x => x[1].id === calan) + 1];
      if (!c) return;
      if (S[c[0]] !== s) listele(c[0]);
      v = c[1]; calan = v.id; bitti = '';
      yolla(f, {event: 'command', func: 'loadVideoById', args: [v.id]});
      f.title = v.ad;
      ek.classList.toggle('dik', !!v.d); q('.bl-ic').classList.toggle('yatay', !v.d);
      syf.goster(s.v.indexOf(v)); yaz();
    });
    function sec(id) {
      not.textContent = '';
      goster(s.v.find(x => x.id === id), true);
      const m = document.querySelector('nav.ust'), ust = (m && getComputedStyle(m).position === 'sticky' ? m.offsetHeight : 0) + 10, r = ek.getBoundingClientRect();
      if (r.top < ust || r.bottom > innerHeight) scrollBy({top: r.top - ust});       // oynatıcı üst menünün altında kalmasın
    }
    function listele(i) {
      s = S[i];
      q('h2').textContent = `${sekme ? ana.ad : s.ad} bölümleri`;
      kutu.querySelectorAll('.bl-seri button').forEach(b => b.setAttribute('aria-pressed', +b.dataset.i === i));
      const yeni = Date.now() - 864e5;
      syf = sayfala(ls, s.v.map((x, n) => { const t = tarih(x.t), b = sekme && x.ad.match(/(?:(\d+)\. Sezon )?(\d+)\. Bölüm/);
        const et = !sekme ? `<b>${t.g}</b>${t.ay}` : b ? `<b>${b[2]}</b>${b[1] ? b[1] + '. sezon' : 'Bölüm'}` : '<b>🎞️</b>Fragman';
        return `<li><button type="button" data-id="${x.id}"><span class="t h">${et}</span><span class="a">${esc(sekme ? x.ad.replace(/\s*🥋.*$/u, '') : x.ad)}</span>${n === (sekme ? s.v.length - 1 : 0) && new Date(x.t + '+03:00') > yeni ? '<span class="y h">YENİ</span>' : ''}</button></li>`; }), {anahtar: s.k, don: isaret});
      giris.max = gun(s.v[0].t); giris.min = gun(s.v[s.v.length - 1].t);
      not.textContent = '';
    }
    function seri(i) {
      listele(i);
      goster(s.v[0], false);
    }
    q('.bl-seri').onclick = e => { const b = e.target.closest('button'); if (b) seri(+b.dataset.i); };
    ls.onclick = e => { const b = e.target.closest('button'); if (b) sec(b.dataset.id); };
    giris.onchange = () => {
      if (!giris.value) return;
      const g = giris.value, uz = x => Math.abs(new Date(gun(x.t)) - new Date(g)), y = s.v.reduce((a, b) => uz(b) < uz(a) ? b : a);
      goster(y, false);                                    // tarih yazılırken video kendiliğinden başlamasın
      not.textContent = gun(y.t) === g ? '' : `O gün bölüm yok, en yakını: ${uzun(y.t)}`;
      syf.goster(s.v.indexOf(y));
    };
    seri(0);
    kutu.hidden = false;
  }).catch(() => {});
})();
