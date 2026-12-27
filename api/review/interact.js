const jump=document.querySelector('select');
const anchors=[...document.querySelectorAll('aside a')];
const sections=anchors.map(x=>document.querySelector(x.hash)).sort((a,b)=>a.offsetTop-b.offsetTop);
const nav=document.querySelector('aside');
function go(hash){
 const target=document.getElementById(hash.slice(1));
 if(!target)return;
 for(let p=target;p;p=p.parentElement)if(p.tagName==='DETAILS')p.open=true;
 requestAnimationFrame(()=>{target.scrollIntoView({block:'start'});sync()});
}
jump.onchange=()=>{location.hash=jump.value;go(location.hash)};
document.addEventListener('click',e=>{
 const a=e.target.closest('a[href^="#"]');
 if(a&&a.hash===location.hash)go(a.hash)
});
window.onhashchange=()=>go(location.hash);
let mostRecent='';
function sync(){
 let id=sections[0].id;
 for(let s of sections){if(s.getBoundingClientRect().top<103)id=s.id;else break}
 if(window.innerHeight+window.scrollY>=document.documentElement.scrollHeight-3)id=sections.at(-1).id;
 if(mostRecent===id)return;
 mostRecent=id;
 jump.value=id;
 for(let a of anchors){
 const active=a.hash==='#'+id;
 a.classList.toggle('active',active);
 if(active){
 a.setAttribute('aria-current','location');
 if(nav.clientHeight&&((a.offsetTop<nav.scrollTop+10)||(a.offsetTop+50>nav.scrollTop+nav.clientHeight)))nav.scrollTop=a.offsetTop-nav.clientHeight*0.38;
 }else a.removeAttribute('aria-current');
 }
}
let running=false;
window.addEventListener('scroll',()=>{if(!running){running=true;requestAnimationFrame(()=>{sync();running=false})}},{passive:true});
function sizes(){
 document.querySelectorAll('.pair>.block:first-child').forEach(el=>el.classList.toggle('tall',el.offsetHeight>window.innerHeight-100));
}
document.addEventListener('toggle',sizes,true);
window.onresize=sizes;
document.querySelectorAll('.copy').forEach(b=>b.onclick=async()=>{
 const pre=b.closest('.block').querySelector('pre');
 try{await navigator.clipboard.writeText(pre.textContent);b.textContent='Copied'}
 catch{
 const r=document.createRange();r.selectNodeContents(pre);const s=window.getSelection();s.removeAllRanges();s.addRange(r);
 if(document.execCommand('copy')){b.textContent='Copied';s.removeAllRanges()}else b.textContent='Selected';
 }
 setTimeout(()=>b.textContent='Copy',1700);
});
sizes();sync();if(location.hash)go(location.hash);
