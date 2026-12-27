// Kısa adresler ve "Paylaş" düğmesi. GitHub Pages /efsane11 adresinde efsane11.html'i açar; burada
//  1) .html'li eski adres açılınca adres çubuğu kısa haline döner,
//  2) başka sayfanın içindeki bölümlerin (Yıldızlar, Seriler, Yayın akışı, Öneri) kendi adresi olur,
//  3) her sayfaya, o anki adresi paylaşan düğme eklenir.
(()=>{
const BOLUM={yildizlar:['index','kazananlar'],seriler:['hakkinda','seriler'],'yayin-akisi':['hakkinda','yayin-akisi'],oneri:['hakkinda','oneri']};
if(!/^https?:$/.test(location.protocol))return;
const ilk=location.pathname.replace(/\.html$/,'').replace(/^\/index$/,'/');
const sayfa=ilk==='/'?'index':ilk.slice(1),taban=sayfa==='index'?'/':'/'+sayfa,baslik=document.title;
const burada=Object.keys(BOLUM).filter(a=>BOLUM[a][0]===sayfa&&document.getElementById(BOLUM[a][1]));
const yer=a=>document.getElementById(BOLUM[a][1]);
const menu=[...document.querySelectorAll('.menu a:not(.abone)')],secili=menu.find(a=>a.hasAttribute('aria-current'));
function isaretle(a){
  menu.forEach(x=>x.removeAttribute('aria-current'));
  const m=a&&menu.find(x=>x.getAttribute('href')===a)||secili;if(m)m.setAttribute('aria-current','page');
  document.title=a&&m&&m!==secili?m.textContent.trim()+' · İller Yarışıyor':baslik;
}
// Üstteki bölümler veri gelince uzuyor: kullanıcı dokunana kadar kısa süre yerinde tut
let birak=()=>{};
function git(a){
  birak();const t=setInterval(()=>yer(a).scrollIntoView(),150),olay=['wheel','touchstart','keydown','pointerdown'];
  const son=setTimeout(()=>birak(),2500);
  birak=()=>{clearInterval(t);clearTimeout(son);olay.forEach(o=>removeEventListener(o,birak));birak=()=>{}};
  yer(a).scrollIntoView();isaretle(a);olay.forEach(o=>addEventListener(o,birak,{passive:true}));
}
const acilan=burada.find(a=>'#'+BOLUM[a][1]===location.hash);
if(acilan){history.replaceState(null,'','/'+acilan+location.search);git(acilan)}
else if(ilk!==location.pathname)history.replaceState(null,'',ilk+location.search+location.hash);
document.addEventListener('click',e=>{
  const l=e.target.closest('a[href]');if(!l||l.target||e.defaultPrevented||e.button||e.ctrlKey||e.metaKey||e.shiftKey||e.altKey)return;
  const a=burada.find(x=>l.pathname==='/'+x&&l.host===location.host);if(!a)return;
  e.preventDefault();if(location.pathname!=='/'+a)history.pushState(null,'','/'+a);git(a);
});
addEventListener('popstate',()=>{
  const a=burada.find(x=>location.pathname==='/'+x);if(a)git(a);
  else{birak();isaretle();if(!location.hash&&location.pathname===taban&&burada.length)scrollTo(0,0)}
});
const kutu=document.querySelector('.ust-ic');if(!kutu)return;
const d=document.createElement('button');d.type='button';d.className='paylas h';d.textContent='📤 Paylaş';d.setAttribute('aria-live','polite');
kutu.insertBefore(d,kutu.querySelector('.menu'));
let geri;const yaz=s=>{d.textContent=s;clearTimeout(geri);geri=setTimeout(()=>{d.textContent='📤 Paylaş'},2200)};
d.addEventListener('click',async()=>{
  const u=location.href;
  if(navigator.share&&matchMedia('(pointer:coarse)').matches){
    try{await navigator.share({title:document.title,url:u});return}catch(e){if(e.name==='AbortError')return}
  }
  try{await navigator.clipboard.writeText(u);yaz('✓ Link kopyalandı')}
  catch(e){prompt('Bu adresi kopyala:',u)}
});
})();
