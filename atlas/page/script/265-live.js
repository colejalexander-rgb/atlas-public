// LIVE-01. One stream from Atlas while this page is seen: what the computer does now, four times a second, and word of which
// records changed, so that they are read again at once and not at the next check half a minute on.
const liveBox=el('div',''),liveHead=el('div',''),liveState=el('small',''),liveTiles=el('div',''),LIVE_SPAN=240
liveBox.id='live';liveBox.hidden=true;liveHead.className='row';liveTiles.className='tiles';liveHead.append(el('h2','This computer, now'),liveState);liveBox.append(liveHead,liveTiles)
const liveParts=[['cpu','CPU','%'],['memory','Memory','%'],['temp','Temperature',' °C'],['read','Disk reads','B/s'],['write','Disk writes','B/s'],['received','Download','B/s'],['sent','Upload','B/s']].map(([key,name,unit])=>{
 const box=el('div',''),big=el('strong','unknown'),line=drawing('polyline',{class:'plot-line'}),svg=drawing('svg',{viewBox:'0 0 200 64',preserveAspectRatio:'none','aria-hidden':'true'}),plot=el('div','')
 const rule=ruled(svg);rule.times(['1 min ago','now'])
 box.className='tile';plot.className='plot';svg.append(line);plot.append(rule.frame,rule.axis);box.append(el('small',name),big,plot);liveTiles.append(box)
 return {key,unit,box,big,line,rule,seen:[]}
})
// The network is read by a program of its own on the computer, which is installed by hand. Without it this says so.
const NO_NETWORK='The network program on this computer is not installed or not running.',liveNet=el('small','')
liveNet.className='live-net';liveNet.hidden=true;liveBox.append(liveNet)
const live={stream:null,session:0,heard:0,read:0,again:false,busy:false,wait:0,tried:0,changed:new Set(),missed:false}
function drawLive(r){
 for(const p of liveParts){
  const v=r[p.key]
  p.seen.push(v);if(p.seen.length>LIVE_SPAN)p.seen.shift()
  const words=v==null?'unknown':figure(v,p.unit)
  if(p.big.textContent!==words)p.big.textContent=words
  const known=p.seen.filter(v=>v!=null),[from,to]=known.length?plotScale(known,p.unit):[null,null]
  p.rule.figures(from,to,p.unit)
  p.line.setAttribute('points',p.seen.map((v,i)=>v==null?null:((LIVE_SPAN-p.seen.length+i)/(LIVE_SPAN-1)*200).toFixed(1)+','+plotY(v,from,to).toFixed(1)).filter(Boolean).join(' '))
 }
 const quiet=r.received==null&&r.sent==null
 if(liveNet.hidden===quiet){liveNet.textContent=quiet?'Download and upload are unknown. '+NO_NETWORK:'';liveNet.hidden=!quiet}
 // A computer without a sensor or a drive to read has no empty tile for it.
 for(const p of liveParts.slice(2,5))p.box.hidden=p.seen.every(v=>v==null)
}
// With the section, so that its place is never held on another one.
function liveNow(name){liveBox.hidden=name!=='Status'||!credential}
// A figure that is no longer coming is not shown as the one of now, and no line is drawn across the time without it.
function clearLive(){liveNet.hidden=true;liveNet.textContent='';for(const p of liveParts){p.seen=[];p.line.setAttribute('points','');p.rule.figures(null);p.big.textContent='unknown'}}
function forgetLive(){live.stream?.abort();live.stream=null;live.heard=live.tried=live.wait=live.read=usedAt=0;live.again=live.missed=false;live.changed.clear();clearLive();liveState.textContent=''}
// Each app's own tables, and how it is read again (LIVE-01 step 2). Only the app on the screen is read: another is read when opened.
const liveApps=[
 // While a fetch runs, its own look every few seconds reads the list again at the end, and not at each posting that comes in.
 [()=>tab==='Apps'&&hunt.shown,/^(job_|draft_|owner|tickets$|providers$|advisor_questions$|crew$)/,()=>Promise.all([...(seek.data?.running?[]:[loadHunt(false,true),loadJobs()]),loadOwner(),loadFetch()])],
 [()=>tab==='Apps'&&fin.shown,/^ledger_/,()=>{fin.keep=true;return Promise.all([loadBank(),loadFin()])}],
 [()=>tab==='Apps'&&bur.shown,/^burble_/,()=>loadBur(true)],
 [()=>tab==='Apps'&&eat.shown,/^food_/,()=>loadFood()],
 [()=>tab==='Apps'&&buy.shown,/^(shop_|food_|ledger_)/,()=>loadBuy()],
 [()=>tab==='Apps'&&income.shown,/^(income_|resale_)/,()=>loadIncome()],
 [()=>tab==='Apps'&&gig.shown,/^gig_/,()=>loadGig()],
 [()=>tab==='Chat',/^(chat|providers$|controls$)/,()=>loadChat()]
]
// A reading draws parts of the page anew. The keyboard, the caret, what was folded open and the line being read stay where they
// were. A control is found again only where that is certain: by the record it names, by the words of its row, or as the only one
// of its kind before and after. Else it is not guessed, since the next press would act on another record.
const liveMark=n=>[n.tagName,n.ariaLabel||n.name||n.labels?.[0]?.textContent||String(n.textContent).replace(/\d+/g,'')].join('|')
async function keepView(read){
 const all=(which='button,a,summary,input,select,textarea,[tabindex]')=>[...appsBox.querySelectorAll(which)]
 const alike=key=>all().filter(n=>liveMark(n)===key&&(n.checkVisibility()||n.closest('details')))
 // Its row: the row or card it is in, else the largest part around it that holds no other control of its kind and words.
 const row=(n,list)=>{const own=n.closest('li,article,tr,.item,.card,.plan,.job-row');if(own&&appsBox.contains(own))return own.textContent;while(n.parentElement&&n.parentElement!==appsBox&&list.filter(m=>n.parentElement.contains(m)).length===1)n=n.parentElement;return n.textContent}
 const spot=n=>{const key=liveMark(n),list=alike(key);return {n,key,id:n.key||n.posting,row:row(n,list),nth:list.indexOf(n),alone:list.length===1,top:n.getBoundingClientRect().top}}
 // nth: by its place, for a fold only. Opening the wrong one changes nothing.
 const found=(s,nth)=>{
  if(s.n.isConnected)return s.n
  const list=alike(s.key),one=l=>l.length===1?l[0]:undefined
  return (s.id&&one(list.filter(n=>(n.key||n.posting)===s.id)))||one(list.filter(n=>row(n,list)===s.row))||(s.alone?one(list):undefined)||(nth?list[s.nth]:undefined)
 }
 const was=document.activeElement,held=appsBox.contains(was)?spot(was):null
 const seen=n=>{const r=n.getBoundingClientRect();return r.height>0&&r.top>=0&&r.top<innerHeight}
 // What stays at the top as the page scrolls says nothing about the line being read.
 const stuck=n=>{for(;n&&n!==appsBox;n=n.parentElement)if(/sticky|fixed/.test(getComputedStyle(n).position))return true;return false}
 const first=held&&seen(was)&&!stuck(was)?was:all().find(n=>seen(n)&&!stuck(n)),line=scrollY>0&&first?spot(first):null
 const open=all('details[open]>summary').map(spot),shut=new Set(),began=Date.now()
 let last=held,caret=null,drawn=false,moved=false
 const mark=()=>{const n=document.activeElement;caret=n===last?.n&&n.selectionStart!=null?[n.selectionStart,n.selectionEnd]:null}
 // Folds first: what has the keyboard may be inside one.
 const unfold=()=>{for(const f of open){if(f.n.isConnected||shut.has(f.n.parentElement))continue;const n=found(f,true);if(n&&!n.parentElement.open)n.parentElement.open=true}}
 // At once when the keyboard's place is drawn anew, before the next key: a digit with no field to go to opens another page.
 const back=()=>{
  unfold()
  if(!last||document.activeElement!==document.body)return
  const to=found(last);if(!to?.checkVisibility())return
  to.focus({preventScroll:true});if(caret)try{to.setSelectionRange(...caret)}catch{}
 }
 // What the person does meanwhile stands.
 const here={focusin:e=>{const same=last&&liveMark(e.target)===last.key;last=spot(e.target);if(!same)mark()},input:mark,keyup:mark,pointerup:mark,toggle:e=>{if(!e.target.open)shut.add(e.target)},
  pointerdown:e=>{if(!e.target.closest('button,a,summary,input,select,textarea,label,[tabindex]'))last=null}}
 const scrolled=()=>{if(!drawn)moved=true},watch=new MutationObserver(()=>{drawn=true;back()})
 mark()
 for(const [kind,on] of Object.entries(here))appsBox.addEventListener(kind,on,true)
 addEventListener('scroll',scrolled);watch.observe(appsBox,{childList:true,subtree:true})
 try{await read()}
 finally{watch.disconnect();removeEventListener('scroll',scrolled);for(const [kind,on] of Object.entries(here))appsBox.removeEventListener(kind,on,true)}
 back()
 if(caret&&document.activeElement===last?.n)try{last.n.setSelectionRange(...caret)}catch{}
 const now=line&&!moved&&usedAt<=began&&found(line)
 if(now)scrollBy(0,now.getBoundingClientRect().top-line.top)
}
// Not under somebody's finger or selected words, which a redraw would take away.
async function unused(){while(Date.now()-usedAt<1500||globalThis.getSelection?.()?.toString())await new Promise(r=>setTimeout(r,500))}
// missed: what was written is not known, so the app on the screen is read whatever it holds.
async function readApp(tables,missed){
 for(const [open,own,read] of liveApps)if(open()&&(missed||tables.some(t=>own.test(t)))){
  await unused()
  if(open()&&credential&&!document.hidden)await (tab==='Apps'?keepView(read):read())
 }
}
// One read at a time, at most one a second, and one more for what was written meanwhile. live.read is when the next may start.
async function readChanged(){
 live.again=true
 if(live.busy)return
 live.busy=true
 while(live.again&&credential&&!document.hidden){
  await new Promise(r=>setTimeout(r,Math.max(0,live.read-Date.now())))
  await unused()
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
  if(live.wait||live.missed){live.missed=true;readChanged()}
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
 // Closed while the page was not seen: what changed meanwhile is read once when it is back.
 if(live.stream&&(!credential||document.hidden||live.session!==session)){live.missed=!!credential&&live.session===session;live.stream.abort();live.stream=null;live.wait=0;clearLive()}
 else if(live.stream&&Date.now()-live.heard>5000){live.stream.abort();live.stream=null;live.wait=live.wait||1000}
 if(live.stream)return
 if(liveState.textContent==='Live'){liveState.textContent='Reconnecting';clearLive()}
 if(credential&&overview&&!document.hidden&&Date.now()-live.tried>=live.wait){live.tried=Date.now();openLive()}
}
if(globalThis.TextDecoderStream&&$('#hosts').before){$('#hosts').before(liveBox);setInterval(tendLive,500);document.addEventListener('visibilitychange',tendLive)}
