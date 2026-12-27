// Rütbeler (cihan 27 Ara 2026). Sayfalar adın sağına RT(platform, ad) koyar; rozet ve ad rutbe.json gelince dolar.
// Dosya gelmezse hiçbir şey görünmez. data-rutbeler taşıyan kutuya 12 basamaklı tablo çizilir.
(()=>{
// Tanıtım videosu 27 Ara 10:00'da çıkıyor: ondan önce hiçbir şey görünmez.
if(Date.now()<Date.parse('2026-12-27T10:00:00+03:00')){window.RT=()=>'';addEventListener('DOMContentLoaded',()=>document.querySelectorAll('[data-rutbeler]').forEach(k=>k.hidden=true));return}
const R=[['Konuk',1],['Komşu',2],['Çaydaş',5],['Hemşehri',8],['Gönüldaş',12],['Sırdaş',18],['Yiğit',25],['Usta',40],['Bilge',60],['Kahraman',90],['Çınar',180],['Baş Tacı',365]];
const RENK=i=>i?i<4?'#7FE09A':i<7?'#8EC2FF':i<10?'#D3A6FF':i<11?'#FF9A8F':'#FFD23F':'#BFB2DA';
const im=i=>i?`<img src="rutbe/${i}.png?v=2" alt="" width="18" height="18">`:'';
const kac=s=>s.replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
let V=null;
window.RT=(p,ad)=>`<i class="rt" data-rt="${kac(p+'|'+String(ad).trim().replace(/^@+/,''))}"></i>`;
const doldur=k=>{if(!V)return;k.querySelectorAll('.rt[data-rt]').forEach(e=>{const t=e.dataset.rt,i=(V[t.slice(0,2)]||{})[t.slice(3)]||0;
  e.removeAttribute('data-rt');e.style.color=RENK(i);e.innerHTML=im(i)+R[i][0];e.title='Rütbe: '+R[i][0]+' ('+R[i][1]+'. günden)'})};
const st=document.createElement('style');st.textContent=`
.rt{font-style:normal;font-family:Fredoka,system-ui,sans-serif;font-weight:700;font-size:12px;line-height:1;white-space:nowrap;display:inline-flex;align-items:center;gap:3px;vertical-align:middle;margin-left:6px}
.rt:empty{display:none}.rt img{width:18px;height:18px;display:block;flex:none}
.names .rt{margin-left:4px}
.rts{display:flex;flex-wrap:wrap;align-items:center;min-width:0}.rts a{min-width:0;max-width:100%;margin-right:6px}.rts .rt{flex:none;margin:1px 0}
.row .n{display:flex;align-items:center}.row .n .rta{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.row .n .rt,.row .n .pl{flex:none}
.rtb{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:8px;margin:12px 0}
.rtb div{display:flex;align-items:center;gap:9px;background:#FBF6E6;color:#1E122E;border:3px solid var(--ink);border-radius:14px;padding:7px 10px;min-height:58px}
.rtb img{width:38px;height:38px;flex:none}.rtb .bos{width:38px;flex:none}
.rtb b{font-family:Fredoka,sans-serif;font-size:17px;display:block;line-height:1.15}.rtb small{font-size:13px;color:#5b4d6e}`;
document.head.appendChild(st);
const KOYU=['#5C6846','#146E34','#1654BE','#702AB4','#BE181E','#966000'],kk=i=>KOYU[i?i<4?1:i<7?2:i<10?3:i<11?4:5:0];
addEventListener('DOMContentLoaded',()=>{document.querySelectorAll('[data-rutbeler]').forEach(k=>{k.innerHTML=`<h2 class="h">🏠 Konuk gel, baş tacı ol!</h2>
<p>Hangi oyunumuza yazarsan yaz, o gün sana yazılır (günde en fazla 1 gün). Rütben <b>hiç düşmez</b>, geçmişte yazdığın günler de sayılır. Adının sağında görürsün.</p>
<div class="rtb">${R.map(([a,g],i)=>`<div>${i?`<img src="rutbe/${i}.png?v=2" alt="" loading="lazy">`:'<span class="bos"></span>'}<span><b style="color:${kk(i)}">${a}</b><small>${g}. gün</small></span></div>`).join('')}</div>
<p><a class="btn y" href="rutbeler.html">🔎 Rütbeni bul</a></p>
<p style="font-size:13px;color:var(--mut);margin:0">YouTube ve Instagram hesapların ayrı ayrı sayılır. Rütbeler dün gece yarısına kadarki yorumlarla hesaplanır; bugün yazdığın gün yarın eklenir.</p>`})
  if(/^#rutbeler$/.test(location.hash)){const e=document.getElementById('rutbeler');if(e)e.scrollIntoView()}
  new MutationObserver(L=>{if(V&&L.some(m=>m.addedNodes.length))doldur(document.body)}).observe(document.body,{childList:true,subtree:true});doldur(document.body)});
fetch('rutbe.json?'+Date.now()).then(r=>{if(!r.ok)throw r.status;return r.json()}).then(d=>{V=d;if(document.body)doldur(document.body)}).catch(()=>{});
})();
