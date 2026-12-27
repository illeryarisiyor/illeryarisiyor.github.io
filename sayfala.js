// Ortak sayfalama (cihan 27 Ara: "sitede hiçbir alan böyle uzayıp gitmemeli sayfalama olmalı").
//   sayfala(kap, satirlar, {adet: 10, anahtar: 'ne listelendiği', don: fn})
// kap: satırların konacağı kutu (div, ol, tbody). satirlar: hazır HTML parçaları; sıra numarası satırın içinde olduğu için sayfalar arasında sürer.
// Tek sayfaya sığan listede düğme çıkmaz. Aynı anahtarla yeniden çizilen liste açık sayfasında kalır, anahtar değişince 1. sayfaya döner.
// don: her sayfa çizildikten sonra çağrılır (seçili satırı işaretlemek gibi). Dönen nesnede .goster(i): i. satırın sayfasını açar.
(() => {
  const st = document.createElement('style');
  st.textContent = `
.syf{display:flex;align-items:center;justify-content:center;gap:10px;margin:10px 0 2px;color:var(--mut);font-size:14px;white-space:nowrap}
.syf[hidden]{display:none}
.syf button{min-height:44px;min-width:96px;padding:6px 14px;background:#3C2660;color:var(--txt);border:3px solid var(--ink);border-radius:999px;font-family:Fredoka,system-ui,sans-serif;font-weight:700;font-size:15px;cursor:pointer;touch-action:manipulation}
.syf button:hover:not(:disabled){filter:brightness(1.15)}
.syf button:disabled{opacity:.4;cursor:default}
.syf button:focus-visible{outline:3px solid #fff;outline-offset:2px}
.syf span{min-width:52px;text-align:center}
@media (max-width:360px){.syf{gap:6px}.syf button{min-width:84px;padding:6px 8px}}`;
  document.head.appendChild(st);
  const durum = new Map(), cubuk = new WeakMap();
  window.sayfala = (kap, satirlar, {adet = 10, anahtar = '', don} = {}) => {
    const kim = kap.id || kap, yer = kap.tagName === 'TBODY' ? kap.closest('table') : kap, son = Math.max(1, Math.ceil(satirlar.length / adet));
    const d = durum.get(kim), S = d && d.anahtar === anahtar ? d : {anahtar, n: 0};
    durum.set(kim, S);
    let c = cubuk.get(kap);
    if (!c || !c.isConnected) {
      c = document.createElement('div'); c.className = 'syf'; c.setAttribute('role', 'group'); c.setAttribute('aria-label', 'Sayfalar');
      c.innerHTML = '<button type="button">‹ Önceki</button><span aria-live="polite"></span><button type="button">Sonraki ›</button>';
      cubuk.set(kap, c); yer.after(c);
    }
    const [geri, yazi, ileri] = c.children;
    const ciz = n => {
      S.n = Math.min(Math.max(0, n), son - 1);
      kap.innerHTML = satirlar.slice(S.n * adet, S.n * adet + adet).join('');
      c.hidden = son < 2; geri.disabled = !S.n; ileri.disabled = S.n === son - 1; yazi.textContent = `${S.n + 1} / ${son}`;
      if (don) don();
    };
    const bas = (e, n) => {                                  // kısa son sayfada düğme parmağın altından kaymasın
      e.stopPropagation(); const y = c.getBoundingClientRect().top, tut = () => scrollBy({top: c.getBoundingClientRect().top - y, behavior: 'instant'});
      ciz(n); tut(); requestAnimationFrame(tut);           // ikincisi: rütbe rozetleri satırlara sonradan ekleniyor
    };
    geri.onclick = e => bas(e, S.n - 1); ileri.onclick = e => bas(e, S.n + 1);
    ciz(S.n);
    return {goster: i => { if (i >= 0) ciz(Math.floor(i / adet)); }};
  };
})();
