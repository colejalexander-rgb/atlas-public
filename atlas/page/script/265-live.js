// LIVE-01. One stream from Atlas while this page is seen: what the computer does now, four times a second, and word of which
// records changed, so that they are read again at once and not at the next check half a minute on.
const liveBox=el('div',''),liveHead=el('div',''),liveState=el('small',''),liveTiles=el('div',''),LIVE_SPAN=240
liveBox.id='live';liveBox.hidden=true;liveHead.className='row';liveTiles.className='tiles';liveHead.append(el('h2','This computer, now'),liveState);liveBox.append(liveHead,liveTiles)
const liveParts=[['cpu','CPU','%'],['memory','Memory','%'],['temp','Temperature',' °C']].map(([key,name,unit])=>{
 const box=el('div',''),big=el('strong','unknown'),line=drawing('polyline',{class:'plot-line'}),svg=drawing('svg',{viewBox:'0 0 200 64',preserveAspectRatio:'none','aria-hidden':'true'}),plot=el('div','')
 box.className='tile';plot.className='plot';svg.append(drawing('line',{x1:0,x2:200,y1:62,y2:62,class:'plot-base'}),line);plot.append(svg);box.append(el('small',name),big,plot);liveTiles.append(box)
 return {key,unit,box,big,line,seen:[]}
})
const live={stream:null,session:0,heard:0,read:0,again:false,busy:false,wait:0,tried:0,changed:new Set(),missed:false}
function drawLive(r){
 for(const p of liveParts){
  const v=r[p.key]
  p.seen.push(v);if(p.seen.length>LIVE_SPAN)p.seen.shift()
  const words=v==null?'unknown':Math.round(v)+p.unit
  if(p.big.textContent!==words)p.big.textContent=words
  p.line.setAttribute('points',p.seen.map((v,i)=>v==null?null:((LIVE_SPAN-p.seen.length+i)/(LIVE_SPAN-1)*200).toFixed(1)+','+(62-Math.min(v,100)/100*58).toFixed(1)).filter(Boolean).join(' '))
 }
 liveParts[2].box.hidden=liveParts[2].seen.every(v=>v==null)
}
// With the section, so that its place is never held on another one.
function liveNow(name){liveBox.hidden=name!=='Status'||!credential}
// A figure that is no longer coming is not shown as the one of now, and no line is drawn across the time without it.
function clearLive(){for(const p of liveParts){p.seen=[];p.line.setAttribute('points','');p.big.textContent='unknown'}}
function forgetLive(){live.stream?.abort();live.stream=null;live.heard=live.tried=live.wait=live.read=usedAt=0;live.again=live.missed=false;live.changed.clear();clearLive();liveState.textContent=''}
// Each app's own tables, and how it is read again (LIVE-01 step 2). Only the app on the screen is read: another is read when opened.
const liveApps=[
 [()=>tab==='Apps'&&hunt.shown,/^(job_|draft_|owner|tickets$)/,()=>Promise.all([loadHunt(),loadJobs(),loadOwner(),loadFetch()])],
 [()=>tab==='Apps'&&fin.shown,/^ledger_/,()=>againFin()],
 [()=>tab==='Apps'&&bur.shown,/^burble_/,()=>loadBur(true)],
 [()=>tab==='Apps'&&eat.shown,/^food_/,()=>loadFood()],
 [()=>tab==='Apps'&&income.shown,/^(income_|resale_)/,()=>loadIncome()],
 [()=>tab==='Apps'&&gig.shown,/^gig_/,()=>loadGig()],
 [()=>tab==='Chat',/^chat/,()=>loadChat()]
]
// missed: what was written is not known, so the app on the screen is read whatever it holds.
async function readApp(tables,missed){
 for(const [open,own,read] of liveApps)if(open()&&(missed||tables.some(t=>own.test(t))))await read()
}
// One read at a time, at most one a second, and one more for what was written meanwhile. live.read is when the next may start.
async function readChanged(){
 live.again=true
 if(live.busy)return
 live.busy=true
 while(live.again&&credential&&!document.hidden){
  await new Promise(r=>setTimeout(r,Math.max(0,live.read-Date.now())))
  // Not under somebody's finger or selected words, which a redraw would take away.
  while(Date.now()-usedAt<1500||globalThis.getSelection?.()?.toString())await new Promise(r=>setTimeout(r,500))
  if(!live.again)break      // forgotten meanwhile
  live.again=false;const began=Date.now(),tables=[...live.changed],missed=live.missed;live.changed.clear();live.missed=false
  await checkStatus()
  // A loader says its own failure on its own page.
  if(credential&&!document.hidden)try{await readApp(tables,missed)}catch{}
  // A large database takes longer to read. Reading then takes a quarter of the time at most.
  live.read=began+Math.max(1000,4*(Date.now()-began))
 }
 live.busy=false
}
// Written with every press or reading, so they say nothing new about what is shown.
const QUIETLY=/^(request_log|audit|metric_)/
async function openLive(){
 const stop=live.stream=new AbortController(),current=live.session=session
 live.heard=Date.now()
 clearLive()
 try{
  const r=await fetch('/v1/live',{headers:{Authorization:'Bearer '+credential,...watching()},cache:'no-store',signal:stop.signal})
  if(!r.ok)throw Error('refused')
  const from=r.body.pipeThrough(new TextDecoderStream()).getReader()
  let text=''
  // What was written while no stream was open has to be read once.
  if(live.wait){live.missed=true;readChanged()}
  for(;;){
   const {value,done}=await from.read()
   if(done||current!==session||live.stream!==stop)break
   text+=value
   const parts=text.split('\n\n');text=parts.pop()
   for(const part of parts){
    const [kind,data]=part.split('\n'),said=JSON.parse(data.slice(6))
    if(kind==='event: now'){live.heard=Date.now();live.wait=0;drawLive(said);liveState.textContent='Live'}
    else if(kind==='event: changed'){const told=said.filter(t=>!QUIETLY.test(t));if(told.length){for(const t of told)live.changed.add(t);readChanged()}}
   }
  }
 }catch{}
 if(live.stream===stop){live.stream=null;live.wait=Math.min(10000,live.wait*2||1000)}
}
// Opened while the page is seen and signed in, closed when it is not, and opened again after a phone has slept.
function tendLive(){
 liveBox.hidden=tab!=='Status'||!credential||!overview
 // Closed on purpose, there is nothing to catch up on: coming back to the page reads it anyway.
 if(live.stream&&(!credential||document.hidden||live.session!==session)){live.stream.abort();live.stream=null;live.wait=0;clearLive()}
 else if(live.stream&&Date.now()-live.heard>5000){live.stream.abort();live.stream=null;live.wait=live.wait||1000}
 if(live.stream)return
 if(liveState.textContent==='Live'){liveState.textContent='Reconnecting';clearLive()}
 if(credential&&overview&&!document.hidden&&Date.now()-live.tried>=live.wait){live.tried=Date.now();openLive()}
}
if(globalThis.TextDecoderStream&&$('#hosts').before){$('#hosts').before(liveBox);setInterval(tendLive,500);document.addEventListener('visibilitychange',tendLive)}
