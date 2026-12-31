// The bar over an open app (FRAME-01). It learns here where the app's own tabs fit, what is real, and what Atlas answered to a press.
if(globalThis.ResizeObserver){
 const fit=()=>{const a=$('#apps-open').getBoundingClientRect(),b=$('#search').getBoundingClientRect(),s=document.body.style;if(!a.width||!b.width)return;s.setProperty('--tabs-from',Math.round(a.right+12)+'px');s.setProperty('--tabs-to',Math.round(document.documentElement.clientWidth-b.left+8)+'px')}
 const watch=new ResizeObserver(fit);for(const n of [$('header'),$('#apps-open'),$('#state-open'),$('#dock-open')])watch.observe(n)
 // How high the line about a stop or a request is, so that what an app keeps at the top stands under it.
 const held=$('#controls');new ResizeObserver(()=>document.body.style.setProperty('--held',(held.querySelector('p')?held.offsetHeight:0)+'px')).observe(held)
}
if(globalThis.MutationObserver){
 let told=0,last=''
 new MutationObserver(()=>{clearTimeout(told);// The check every 30 seconds that finds Atlas away says so once. The line below the app goes on saying it.
  const words=wm.textContent,again=words===last&&words.startsWith('Not updated');if(words)last=words;const said=!!words&&!again&&words!=='Signed in to Atlas';wm.classList.toggle('fresh',said);if(said)told=setTimeout(()=>wm.classList.toggle('fresh',false),8000)}).observe(wm,{childList:true,characterData:true,subtree:true})
 new MutationObserver(()=>{statusBox.dataset.tag=$('.tag').textContent}).observe($('.tag'),{childList:true,characterData:true,subtree:true})
}
