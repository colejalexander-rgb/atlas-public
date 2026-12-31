// Back goes to the last place in Atlas and closes what is on top first (ORB-15). The browser keeps section and app names only, never a record, and the address does not change.
const trail={s:0,n:0,y:0,quiet:0,left:new Map(),app:null},hist=globalThis.history
// Atlas stopped answering: a state read before is not shown as now.
function loseDock(why){side.asked++;side.data=null;side.why=why;if(dock.open)drawDock()}
const layers=()=>[...(dock.open?['dock']:[]),...($('#tabs').className==='tabs open'?['more']:[]),...(flap?[flap]:[]),...(find.open?['find']:[])]
const placeNow=()=>({tab,app:tab==='Apps'?trail.app?.name||appOpen:'',layers:layers()}),alike=(a,b)=>!!a&&a.tab===b.tab&&a.app===b.app&&String(a.layers)===String(b.layers)
const spotNow=()=>{const n=document.activeElement;return {y:trail.y,held:n&&n!==document.body&&!n.closest('#tabs,#apps,header,dialog')?n:null}}
function been(){
 const want=trail.app?.name;if(want&&(tab==='Apps'?appOpen===want:hist?.state?.atlas?.app===want))trail.app=null
 if(trail.quiet||!overview||!hist?.pushState)return
 const now=placeNow(),at=hist.state?.atlas,put=(kind,more)=>{try{hist[kind+'State']({atlas:{s:trail.s,n:trail.n,...now,...more}},'')}catch{}}
 if(!trail.s){trail.s=Date.now();trail.n=at?.n??trail.n;hist.scrollRestoration='manual';return put('replace')}
 if(!at||at.s!==trail.s)return put('replace')
 if(alike(at,now))return
 const stays=at.tab===now.tab&&(at.app===now.app||!at.app)
 // Closing something leaves an entry like the one before it. The next place takes it over, and Back passes it.
 if(stays&&now.layers.every(l=>at.layers.includes(l)))return put('replace',{by:at.by,spare:at.spare||!!at.by&&!now.layers.includes(at.by)})
 // The height and the keyboard are kept with the place that is left. A spare entry stands for the one before it.
 trail.left.set(at.spare?at.n-1:at.n,spotNow());if(at.spare)return put('replace',{by:stays?now.layers.at(-1):''})
 trail.n++;put('push',{by:stays?now.layers.at(-1):''})
}
globalThis.addEventListener?.('scroll',()=>{trail.y=scrollY},{passive:true})
globalThis.addEventListener?.('popstate',async e=>{
 const to=e.state?.atlas;if(!to||!overview)return
 const step=to.n<trail.n?-1:1,was=placeNow(),current=session;trail.left.set(trail.n,spotNow());trail.app=null;going++;trail.n=to.n
 if(to.s!==trail.s||!tabs.includes(to.tab))return hist.go(step)
 // Back closes one thing, whatever the place before was. It never opens again what was closed here.
 const less=was.layers.slice(0,-1),here=to.tab===was.tab&&to.app===was.app,one=step<0&&was.layers.length&&!(here&&String(to.layers)===String(less)),want=one?less:step<0&&here?to.layers.filter(l=>was.layers.includes(l)):to.layers
 trail.quiet++
 try{
  if(find.open&&!want.includes('find'))shut()
  if(!want.includes('more'))openMore(false)
  if(!want.includes(flap))showFlap('')
  if(dock.open&&!want.includes('dock'))shutDock()
  if(one){trail.n++;hist.pushState({atlas:{s:trail.s,n:trail.n,...placeNow()}},'');return}
  if(to.tab!==tab){going++;const ready=showTab(to.tab);if(to.tab==='Apps'&&!appsLoaded)await ready}
  if(current!==session)return
  if(to.app&&to.app!==appOpen)[...document.querySelectorAll('#apps button')].find(b=>b.textContent===to.app)?.click()
  if(want.includes('dock')&&!dock.open)openDock()
 }finally{trail.quiet--}
 const now=placeNow()
 if(one)return
 if(alike(was,now))return hist.go(step)
 been()
 if(was.tab===now.tab&&was.app===now.app)return
 const left=trail.left.get(to.n),held=left?.held,y=left?.y||0;if(!now.layers.length){if(held?.isConnected&&held.getClientRects().length)held.focus({preventScroll:true});else focusTab()}
 // A list can still be on its way. Until it is there, or the owner moves, the place is looked for again.
 let still=true;const stop=()=>still=false,moves=['wheel','touchstart','keydown','pointerdown'];for(const m of moves)addEventListener(m,stop,{once:true,passive:true})
 for(let i=0;i<30&&still&&current===session&&alike(now,placeNow());i++){scrollTo(0,y);if(Math.abs(scrollY-y)<2&&i>2)break;await new Promise(r=>setTimeout(r,100))}
 for(const m of moves)removeEventListener(m,stop)
})
function forgetBack(){trail.left.clear();trail.app=null;trail.s=0;try{hist?.replaceState?.({atlas:{s:0,n:trail.n}},'')}catch{}}
