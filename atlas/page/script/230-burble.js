// Burble on the owner's own list of drop zones (BURBLE-03). apps/burble/weather.js scores here, on the page, and only what it calls shown becomes a word.
const burBox=el('div',''),bur={shown:false,data:null,weather:null,lost:'',missed:'',asking:false,asked:0,running:null,day:'',order:'first',view:'Drop zones',parts:null,open:new Set(),loads:new Map(),more:new Set(),reading:false}
burBox.id='bur'
const feet=v=>v>=14000?'over 14,000 ft':(Math.round(v/100)*100).toLocaleString('en-US')+' ft',knots=v=>Math.round(v)+' kt',sight=v=>v>=10?'over 10 miles':v.toFixed(1)+' miles'
const WISH={ceiling:['Ceiling',feet,'at least ',' ft'],wind:['Wind, with gusts at 85 percent',knots,'up to ',' kt'],precip:['Rain chance',v=>Math.round(v)+'%','up to ','%'],visibility:['Visibility',sight,'at least ',' miles']}
// A wish as it was typed. Only weather is rounded, or called over the most that counts.
const burWish=(k,v)=>'you like '+WISH[k][2]+v.toLocaleString('en-US')+WISH[k][3]
// Why apps/burble/weather.js doubts a row, in whole sentences.
const DOUBT={'no position':'No position is known for it. Add one in Settings.','day not readable':'The day could not be read.','units not as expected':'The forecast came in other units than asked for.','forecast for another place':'The forecast is for another place.','time zone not as expected':'The forecast is in another time zone than expected.',
 'old forecast':'The forecast is 20 minutes old or more.','day has passed':'This day is over there.','jump hours are over':'The hours that count, 10:00 to 16:00, are over there.','position known to be wrong':'Its position on the list is marked as not trusted. Correct it in Settings.',
 'station reports missing':'The reports of weather stations nearby are missing, so a low cloud could go unseen.','station clouds unclear':'The station nearby does not say clearly what its sky is like.','old ceiling reading':'The station’s cloud height is over two hours old.','old station report':'The station’s report is over two hours old.',
 'ceiling read on another day':'The cloud height was measured on another day than this one.','another station report differs':'Another station report nearby would give another result.','answer not readable':'The answer for this place could not be read.'}
const burDay=n=>{const d=new Date();return localDay(new Date(d.getFullYear(),d.getMonth(),d.getDate()+n,12))}
// The time at Atlas, which stamped the weather. This device's clock only says how long ago the answer came.
const burNow=w=>w?w.now+Math.max(0,Date.now()-w.at,(globalThis.performance?.now()??0)-w.tick):Date.now()
const burName=(d,id)=>flat(d.places.find(p=>p.dzId===id)?.name||d.settings.boards.find(b=>b.dzId===id)?.name||'Drop zone '+id)
// The rows of the list and the drop zones left out of it. Pure, so that a test can hand it any weather and any time.
function burList(d,w,day,now,waiting=''){
 const s=d.settings,hidden=new Set(s.hiddenDzIds),boards=s.boards.map(b=>b.dzId),meteo=w?.services.find(x=>x.name==='Open-Meteo'),none=s.homeLat===null
 const why=r=>r.doubts.map(t=>DOUBT[t]||(t==='no forecast'?(none?'No home position is set, so nothing is asked.':!w?waiting||'The weather has not come yet.':!w.fetching?'Weather fetching is switched off.':r.shown==='Out of range'?(w.got.forecasts[r.dzId]?.hourly.time[0]>day+'T24'?DOUBT['day has passed']:'The forecast does not reach this day.'):meteo?.failed?'Open-Meteo gave no forecast: '+meteo.why+'.':'No forecast came for this place.'):/ missing$/.test(t)?'The forecast lacks the '+t.replace(' missing','')+' for some of the hours that count.':t+'.'))
 let raw
 if(none)raw=[...d.places,...s.boards.filter(b=>!d.places.some(p=>p.dzId===b.dzId))].map(p=>({...p,distanceMi:null,score:null,shown:'No data',doubts:['no forecast']}))
 else raw=Burble.board({day,catalog:d.places,boardDzIds:boards,homeLat:s.homeLat,homeLon:s.homeLon,maxDistanceMi:s.maxDistanceMi,preferences:s.preferences,dzOverrides:s.dzOverrides},w?.got||{},now).rows
 const rows=raw.filter(r=>!hidden.has(r.dzId)).map(r=>{
  const word=['No-Go','Poor','Marginal','Good','Excellent'].includes(r.shown)?r.shown:'Not known',scored=word!=='No-Go'&&word!=='Not known',worst=r.scoreBreakdown?.[r.limitingFactor],[name,write]=WISH[r.limitingFactor]||[]
  return {...r,name:burName(d,r.dzId),reported:w?.got.metars.find(m=>m.icaoId===r.metarStation)?.obsTime,board:boards.includes(r.dzId),gaps:burGaps(r,w,day),word,score:scored?r.score:null,
   why:[...(word==='No-Go'?[r.gateHits.map(Burble.gateExplanation).join(', ').replace(/^./,c=>c.toUpperCase())+'.']:[]),...(scored?[r.subScores[r.limitingFactor]<1?name+' takes off the most: '+write(worst.actual)+', and '+burWish(r.limitingFactor,worst.target)+'.':'Meets all four of your wishes.']:why(r).map(t=>word==='No-Go'?'Also uncertain: '+t:t))]}
 })
 const listed=new Set(rows.map(r=>r.dzId)),rest=d.places.filter(p=>!listed.has(p.dzId)&&!hidden.has(p.dzId)),own=p=>s.dzOverrides[p.dzId],placed=p=>(own(p)||p).lat!=null
 const names=list=>list.map(p=>burName(d,p.dzId)).sort((a,b)=>a.localeCompare(b)),lost=rest.filter(p=>!placed(p)),wrong=rest.filter(p=>placed(p)&&!own(p)&&p.geoConfidence==='low'),far=rest.filter(p=>!lost.includes(p)&&!wrong.includes(p))
 return {rows,aside:[['Farther than '+s.maxDistanceMi.toLocaleString('en-US')+' miles',names(far)],['Hidden by you',names(s.hiddenDzIds.map(dzId=>({dzId})))],['Position not trusted',names(wrong)],['Position not known',names(lost)]].filter(x=>x[1].length)}
}
// What the forecast never gave for the hours that count. weather.js puts a calm value there, as the older app did.
function burGaps(r,w,day){
 const f=r.forecastSource==='open-meteo'&&w?.got.forecasts[r.dzId],s=f&&Burble.extractDaySlice(f,day);if(!s)return []
 const cloud=s.cloudCoverLow==null||s.cloudCoverLow<25&&s.cloudCoverMid==null      // from 25 percent on the low cloud alone decides
 return [r.ceilSource!=='metar'&&cloud&&'ceiling',s.windKt==null&&'wind',s.gustKt==null&&'gust',s.precipProb==null&&'precip',s.visM==null&&'visibility'].filter(Boolean)
}
function burSort(rows,order){
 const near=(a,b)=>(a.distanceMi??1e9)-(b.distanceMi??1e9)||a.name.localeCompare(b.name),group=r=>r.word==='No-Go'?0:r.word==='Not known'?1:2
 return [...rows].sort(order==='near'?near:order==='best'?(a,b)=>group(b)-group(a)||(b.score??0)-(a.score??0)||near(a,b):(a,b)=>group(a)-group(b)||(a.score??0)-(b.score??0)||near(a,b))
}
const burAge=ms=>{const m=Math.max(0,Math.floor(ms/60000));return m<1?'less than a minute old':m<120?many(m,'minute')+' old':many(Math.floor(m/60),'hour')+' old'}
// What stands above the list: a headline, sentences and figures.
function burState(d,w,now,{asking=false,missed='',lost=''}={}){
 const clock=t=>new Date(t).toLocaleTimeString([],{hour:'numeric',minute:'2-digit'}),not=[...(lost?['The settings could not be read again. '+lost]:[]),...(missed&&w?['Atlas could not be asked again. '+missed]:[])]
 if(d.settings.homeLat===null)return {title:'No home position is set',lines:['Without it Atlas cannot say which drop zones are in reach, so it asks for no weather. Enter it in Settings.',...not],figures:[]}
 if(!w)return missed?{title:'Atlas did not give the weather',lines:[missed,...not],figures:[]}:{title:asking?'Asking for the weather':'No weather yet',lines:[asking?'This can take up to a minute.':'',...not].filter(Boolean),figures:[]}
 if(!w.fetching)return {title:'Weather fetching is switched off',lines:['This is a choice and not a fault. Atlas asks no weather service, so every drop zone reads Not known. It is switched on where Atlas is installed, not on this page.',...not],figures:[]}
 const hidden=new Set(d.settings.hiddenDzIds.map(String)),times=Object.entries(w.got.fetchedAt).filter(([id])=>!hidden.has(id)).map(x=>x[1]),at=times.length?Math.min(...times):null,last=Math.max(...times),old=times.filter(t=>!Burble.fresh(t,now)).length,span=clock(at)+(clock(at)===clock(last)?'':' to '+clock(last)),[meteo,stations]=['Open-Meteo','Aviation Weather Center'].map(n=>w.services.find(s=>s.name===n)||{state:'not known'})
 const how=s=>s.state==='ok'?'answered':s.state==='failed'?'failed: '+s.why:s.state==='partly'?s.failed+' of '+s.asked+' requests failed: '+s.why:s.state,out=w.stations_left_out,bad=[meteo,stations].filter(s=>s.state!=='ok'&&s.state!=='not asked')
 const title=meteo.state==='failed'&&stations.state==='failed'?'Neither weather service answered':meteo.state==='failed'?'No forecast came':old?old===times.length?'This weather is old':'Part of this weather is old':bad.length?'Part of the weather is missing':at===null?'No forecast for these drop zones':'Weather from '+span
 return {title,lines:[...(old?['A drop zone gets no score when its forecast is 20 minutes old or more. Ask again.']:[]),...(out?[many(out,'station')+' gave no position and '+(out===1?'is':'are')+' left out. A low cloud over one of them goes unseen here.']:[]),...not],
  figures:[['Fetched',at===null?'nothing':span+', '+(clock(at)===clock(last)?'':'the oldest ')+burAge(now-at)],['Forecast, Open-Meteo',how(meteo)],['Stations, Aviation Weather Center',how(stations)],['Stations left out',out==null?'not known':String(out)]]}
}
// again: the page was open already, so weather it has stays, unless the settings changed.
async function loadBur(again){
 const current=session,mine=++bur.asked,old=()=>current!==session||mine!==bur.asked
 if(!bur.data)drawBur()
 let d
 try{d=await api('burble',undefined,false,10)}catch(e){if(old())return;bur.lost=e.message;drawBur();return}
 if(old())return
 if(bur.data&&['revision','places_revision','fetching'].some(k=>bur.data[k]!==d[k]))bur.weather=null
 bur.data=d;bur.lost='';drawBur();showTag()
 if(d.places.length&&d.settings.homeLat!==null&&!(again&&bur.weather))burAsk()
}
// Only opening the page, a saved change and the button ask. Atlas keeps an answer for 20 minutes, so asking often costs nothing.
// Atlas lets one request fetch and one wait, and refuses a third, so the page has only one under way.
function burAsk(){
 const current=session,state=()=>bur.data&&bur.data.revision+' '+bur.data.places_revision,of=state(),before=bur.running
 if(before?.of===of&&before.current===current)return before.done
 // An answer for settings that have changed since is not used, and the next request waits for it.
 const run=bur.running={of,current},mine=()=>current===session&&bur.running===run
 // Whatever becomes of the answer, the button comes back.
 const end=()=>{if(bur.running===run){bur.running=null;bur.asking=false;if(bur.data)drawBur()}}
 bur.asking=true;drawBur()
 return run.done=(async()=>{
  await before?.done;if(!mine())return end()
  let w,missed=''
  try{w=await api('burble/weather?day='+today(),undefined,false,75)}catch(e){missed=e.message}
  if(!mine())return end()
  if(of===state()){if(w)bur.weather={...w,at:Date.now(),tick:globalThis.performance?.now()??0};bur.missed=missed}
  end()
 })()
}
const burClass={'No-Go':'stopped','Not known':'unknown',Poor:'unhealthy',Marginal:'unhealthy'}
function burRow(r,told){
 const box=el('details',''),sum=el('summary',''),name=el('span',r.name),word=el('b',r.word+(r.score===null?'':' · '+r.score)),far=r.distanceMi===null?'distance not known':many(r.distanceMi,'mile'),why=r.why.filter(t=>t!==told)
 box.className='host dz';box.dz=r.dzId;word.className='state '+(burClass[r.word]||'');box.open=bur.open.has(r.dzId);box.ontoggle=()=>box.open?bur.open.add(r.dzId):bur.open.delete(r.dzId)
 const small=el('small',far+(r.board?' · always listed':'')+(r.state?' · '+flat(r.state):''));sum.append(name,word,small,...why.map(t=>{const p=el('span',t);p.className='why';return p}));box.append(sum)
 // A kept drop zone also says its next load, while boards show inside Atlas.
 const next=r.board&&bur.data?.load_boards&&bur.loads.get(r.dzId)
 if(next){const s=burShown(next),l=burNext(s.loads),p=el('span',[l?'Next load: '+l.name+' · '+burWhen(l):s.empty?'No loads on the board.':s.loads.length?'All loads have left.':'',s.note].filter(Boolean).join(' · '));p.className='why';sum.append(p)}
 if(told)box.append(el('p',told))
 if(r.ceilFt!=null){
  const close=r.metarStationDistMi!=null&&r.metarStationDistMi<=40
  if(r.word==='Not known')box.append(el('p','What did come is below. It is not enough to rely on, so it gets no score.'))
  if(r.score!==null){box.append(el('h4',r.score+' of 100 points'));for(const [k,b] of Object.entries(r.scoreBreakdown)){const [title,write]=WISH[k];box.append(item(title,b.points+' of '+b.maxPoints,write(b.actual)+', and '+burWish(k,b.target)))}}
  const figure=(k,text)=>r.gaps.includes(k)?'not known':text
  box.append(facts([['Ceiling',figure('ceiling',feet(r.ceilFt)+(r.ceilSource==='metar'?', measured':', guessed from the forecast'))],['Wind',figure('wind',knots(r.windKt))],['Strongest gust',figure('gust',knots(r.gustKt))],['Rain chance',figure('precip',Math.round(r.precipProb)+'%')],['Visibility',figure('visibility',sight(r.visSm))],
   ['Nearest station',!close?'none within 40 miles':r.metarStation+', '+many(r.metarStationDistMi,'mile')+' away'+(Number.isFinite(r.reported)?', reported '+new Date(r.reported*1000).toLocaleString([],{month:'short',day:'numeric',hour:'numeric',minute:'2-digit'}):'')+(close&&r.later?'. Not used for this day.':'')]]))
 }
 const b=el('button','Change this drop zone');b.type='button';b.ariaLabel='Change '+r.name;b.onclick=()=>burPick(r.dzId);const acts=el('div','');acts.className='row';acts.append(b,burBoard(r.dzId,r.name));box.append(acts)
 return box
}
// The board is the provider's own page (BURBLE-04). Only the drop zone's number goes into the address, and nothing is asked before the owner presses.
function burBoard(id,name){
 const a=el('a','Open load board');a.href='https://dzm.burblesoft.com/jmp?dz_id='+Number(id);a.target='_blank';a.rel='noopener noreferrer';a.referrerPolicy='no-referrer';a.ariaLabel='Open load board of '+name;a.className='away';return a
}
function burBoards(){
 const box=el('div',''),list=el('div',''),top=el('div',''),about=el('p',''),more=el('p',''),lost=el('p','');top.className='host';lost.role='status';let was
 const flip=action('',async()=>{const on=!bur.data.load_boards;await api('burble/loads/switch',{on});bur.data={...bur.data,load_boards:on};if(!on)bur.loads.clear();drawBur();burReadBoards()});flip.className=''
 const again=action('Try again',async()=>{await api('burble/loads/again',{},true);for(const c of bur.loads.values())c.next=0;burReadBoards()});again.className=''
 top.append(el('strong','Live load boards'),about,more,flip,again);box.append(top,lost,list)
 const find=burFind();box.append(find.box)
 return {box,draw(d){
  find.draw(d)
  const on=!!d.load_boards,word=on?'Stop showing boards inside Atlas':'Show boards inside Atlas';if(flip.textContent!==word)flip.textContent=word
  const say=on?'Atlas reads each board from Burble while it is on your screen, at most once a minute, and draws it here. Burble sees your internet address and which boards. Names show in an opened load and are not kept.':'Each one is Burble’s own page and opens in a new tab, outside Atlas. Atlas doesn’t read or check it. Not every drop zone shows its board to the public.'
  if(about.textContent!==say)about.textContent=say
  more.hidden=on;more.textContent='Switched on, Atlas reads the boards from Burble itself and shows them here.'
  const refused=on&&[...bur.loads.values()].some(c=>c.state==='refused');again.hidden=!refused
  const missed=bur.lost&&'The settings could not be read again. '+bur.lost;lost.hidden=!missed;if(lost.textContent!==missed)lost.textContent=missed
  const boards=d.settings.boards.map(b=>[b.dzId,burName(d,b.dzId)]),key=JSON.stringify([boards,d.settings.columns,on,on&&boards.map(([id])=>burShown(bur.loads.get(id)))]);if(key===was)return
  was=key;list.className='zones '+(on?'loads ':'')+'cols'+(d.settings.columns||'')
  const at=document.activeElement,held=list.contains?.(at)&&[at.closest('.board')?.dz,at.dataset?.spot]
  list.replaceChildren(...(boards.length?boards.map(([id,name])=>burCard(id,name,on)):[el('p','No boards yet. Find one below and add it. Or pick a drop zone in Settings and tick Always list it.')]))
  if(held)[...list.children].find(c=>c.dz===held[0])?.querySelector('[data-spot="'+held[1]+'"]')?.focus({preventScroll:true})
 }}
}
// A board as Atlas read it (BURBLE-06). Everything from Burble is only text.
const LOADS_OLD=300,LOADS_GONE=1800,LOADS_NAMES=90
// The clock of the day, because the other one stands still while a phone sleeps.
const burSeconds=c=>c.age==null?null:c.age+Math.max(0,(Date.now()-c.got)/1000)
// What one card says now: a sentence when something is wrong, the age of the reading and the loads with their minutes counted down.
function burShown(c){
 if(!c||c.state==='waiting'&&!c.loads)return {note:c?.missed||'Reading the board…',loads:[]}
 const age=burSeconds(c),clock=()=>new Date(Date.now()-age*1000).toLocaleTimeString([],{hour:'numeric',minute:'2-digit'})
 if(c.state==='none')return {note:'Burble shows no public board for it.',loads:[]}
 if(c.state==='unreadable')return {note:'Atlas can’t read this board.',loads:[]}
 if(c.state==='refused'&&(age==null||age>=LOADS_GONE))return {note:'Burble refused Atlas, so Atlas has stopped asking.',loads:[]}
 if(age==null||age>=LOADS_GONE||!c.loads)return {note:'Burble is not answering.',loads:[]}
 const old=age>=LOADS_OLD,failed=c.state!=='ok'||!!c.missed,m=Math.floor(age/60)
 if(age>=LOADS_NAMES)for(const l of c.loads)l.people=[]
 const note=[c.state==='refused'?'Burble refused Atlas, so Atlas has stopped asking.':'',c.missed?'Atlas could not be asked. '+c.missed:'',old?'Old: read '+many(m,'minute')+' ago, as of '+clock()+'.':failed?'The last reading, as of '+clock()+'.':''].filter(Boolean).join(' ')
 const loads=c.loads.map(l=>({...l,minutes:old||l.minutes==null?null:l.minutes-m}))
 return {note,age:old||failed?'':m?many(m,'minute')+' old':'Just read',empty:!loads.length,loads}
}
const burWhen=l=>[l.status,l.minutes==null?'':l.minutes>0?l.minutes+' min':'now'].filter(Boolean).join(' · ')
const burNext=loads=>loads.find(l=>l.status!=='Departed'&&l.status!=='Back at Gate')
function burCard(id,name,on){
 const row=el('div','');row.className='host board';row.dz=id
 const away=burBoard(id,name);away.dataset.spot='away'
 if(!on){row.append(el('strong',name),away);return row}
 away.textContent='Open on Burble'
 const s=burShown(bur.loads.get(id)),first=burNext(s.loads),list=el('div',''),loads=first?[first,...s.loads.slice(s.loads.indexOf(first)+1)]:s.loads
 row.append(el('strong',name),away)
 if(s.note){const p=el('p',s.note);p.className='note';row.append(p)}
 if(s.empty)row.append(el('p','No loads on the board.'))
 else if(s.loads.length&&!first)row.append(el('p','All loads have left.'))
 list.className='lb'+(bur.more.has(id)?' open':'')
 for(const l of loads){
  const box=el('details',''),sum=el('summary',''),key=id+' '+l.name,who=el('ul','')
  box.className='load';box.open=bur.open.has(key);box.ontoggle=()=>box.open?bur.open.add(key):bur.open.delete(key)
  sum.dataset.spot='load '+l.name;sum.append(el('strong',l.name),el('span',burWhen(l)),el('small',l.open==null?'':many(l.open,'place')+' open'))
  who.append(...l.people.map(([n,j])=>el('li',n+(j?' · '+j:''))))
  box.append(sum,l.people.length?who:el('p','No names to show.'));list.append(box)
 }
 row.append(list)
 if(loads.length>1){
  const later=el('button','Later loads ('+(loads.length-1)+')');later.type='button';later.className='later'+(loads.length>3?'':' few');later.dataset.spot='later';later.ariaLabel=later.textContent+' of '+name;later.ariaExpanded=String(bur.more.has(id))
  later.onclick=()=>{const open=!bur.more.has(id);open?bur.more.add(id):bur.more.delete(id);list.classList.toggle('open',open);later.ariaExpanded=String(open)}
  row.append(later)
 }
 if(s.age){const small=el('small',s.age);small.className='age';row.append(small)}
 return row
}
// Only boards on a visible screen are asked for, one after the other. Atlas itself keeps to once a minute for all pages.
const burSeen=()=>!document.hidden&&tab==='Apps'&&bur.shown&&!!bur.data?.load_boards&&bur.view!=='Settings'&&!!credential
async function burReadBoards(){
 if(bur.reading||!burSeen())return
 const current=session;bur.reading=true
 try{
  for(const {dzId} of bur.data.settings.boards){
   if(current!==session||!burSeen())return
   const c=bur.loads.get(dzId)
   if(c&&Date.now()<c.next)continue
   let got
   try{const r=await api('burble/loads',{dz:dzId},true,60);got={...r,got:Date.now(),next:Date.now()+Math.max(5,r.wait)*1000,missed:''}}
   catch(e){if(current!==session)return;if(e.status===409){await loadBur(true);return}got={...(c||{state:'waiting',age:null,loads:null}),next:Date.now()+60000,missed:e.message}}
   if(current!==session||!bur.data.load_boards)return
   bur.loads.set(dzId,got);if(!burSeen())burUnname(got);drawBur()
  }
 }finally{if(current===session)bur.reading=false}
}
// The public directory of boards (BURBLE-05). Atlas reads it when the owner presses, and its names are only text.
const burPlain=t=>t.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase()
function burMatches(rows,words){
 const all=burPlain(words).split(/\s+/).filter(Boolean)
 return rows.filter(([id,name])=>{const t=burPlain(name);return all.every(w=>t.includes(w)||w===String(id))})
}
// One board is added or taken off in whatever the settings are by now, so a change made elsewhere stays.
// Several presses go one after the other.
let burTurn=Promise.resolve()
function burKeep(id,name,on){const mine=burTurn.then(()=>burPut(id,name,on));burTurn=mine.catch(()=>{});return mine}
async function burPut(id,name,on){
 for(let again=false;;again=true){
  const {revision,settings:s}=bur.data,has=s.boards.some(b=>b.dzId===id);if(has===on)return
  const settings={...s,boards:on?[...s.boards,{dzId:id,name}]:s.boards.filter(b=>b.dzId!==id)}
  try{const r=await api('burble/settings',{revision,settings:JSON.stringify(settings)})
   // What is typed in Settings and not saved yet stays savable.
   for(const f of [bur.parts?.home,bur.parts?.one])if(f?.edited&&f.known===revision){f.rebase(settings);f.known=r.revision;f.redraw?.()}
   bur.data={...bur.data,revision:r.revision,settings};bur.weather=null;drawBur();return}
  catch(e){if(e.status!==409||again)throw e;await loadBur();if(bur.lost)throw Error('The settings changed and could not be read again. '+bur.lost)}
 }
}
function burFind(){
 const MOST=20,box=el('div',''),about=el('p',''),from=el('p','The list is kept by '),source=el('a','Fourway Solutions'),label=el('label','Name of a drop zone'),words=el('input',''),told=el('p',''),list=el('div','')
 let have=null,wrong='',was='',asked=false
 box.className='host find';source.href='https://www.fourway.org/dzlist.html';source.target='_blank';source.rel='noopener noreferrer';source.referrerPolicy='no-referrer';source.className='away'
 from.append(source,'. Atlas has not checked it. A board you add is also always listed under Drop zones, however far it is, unless you hid it.')
 words.type='search';words.className='field';words.autocomplete='off';words.spellcheck=false;words.maxLength=150;label.append(words);told.role='status';list.className='found'
 const take=d=>{have=d;wrong='';show()},get=action('Get the directory',async()=>{take(await api('burble/directory',{},true))})
 const read=async()=>{const current=session;asked=true;try{const d=await api('burble/directory',undefined,false,10);if(current===session)take(d)}catch(e){if(current===session){asked=false;wrong=e.message;show()}}}
 box.append(el('h3','Find a load board'),about,from,get,label,told,list);words.oninput=()=>show()
 // The button stays the same one when its word changes, so the keyboard keeps its place.
 const mine=id=>bur.data.settings.boards.some(b=>b.dzId===id)
 function row(id,name){
  const line=el('div',''),called=el('strong',flat(name)),acts=el('div',''),open=burBoard(id,name),keep=action('',()=>burKeep(id,name,!mine(id)))
  called.append(' ',el('small','Number '+id));open.ariaLabel+=', number '+id;keep.className='';keep.key=id;acts.className='row';acts.append(open,keep);line.className='board';line.append(called,acts)
  line.mark=()=>{const on=mine(id),text=on?'Remove':'Add';if(keep.textContent===text)return;keep.textContent=text;keep.ariaLabel=text+' '+name+(on?' from':' to')+' your boards, number '+id}
  return line
 }
 function show(){
  const rows=have?.rows||[],full=rows.length>0;from.hidden=!have;label.hidden=!full
  get.textContent=full?'Get it again':'Get the directory'
  const text=!have?(wrong?'The directory in Atlas could not be read. '+wrong:'Looking for the directory…'):full?'Atlas read '+many(rows.length,'board')+' on '+new Date(have.at*1000).toLocaleDateString('en-US',{month:'short',day:'numeric',year:'numeric'})+'.'+(have.day?' The list itself is from '+new Date(have.day+'T12:00').toLocaleDateString('en-US',{month:'short',day:'numeric',year:'numeric'})+'.':''):'A public directory lists the load boards of many drop zones. Press the button and Atlas reads that one page. That site sees your internet address, as any site does, and nothing else about you.'
  if(about.textContent!==text)about.textContent=text
  const typed=words.value.trim(),hits=full&&typed?burMatches(rows,typed):[],some=hits.slice(0,MOST)
  const said=!full?'':!typed?'Type part of a name to find its board.':!hits.length?'No drop zone in the directory has that in its name.':hits.length>MOST?'The first '+MOST+' of '+hits.length+'. Type more of the name.':many(hits.length,'drop zone')+' found.'
  if(told.textContent!==said)told.textContent=said
  const key=JSON.stringify(some);if(key!==was){was=key;list.replaceChildren(...some.map(([id,name])=>row(id,name)))}
  for(const line of list.children)line.mark()
 }
 return {box,draw(){if(!have&&!asked)read();show()}}
}
function burPick(id){bur.view='Settings';drawBur();bur.parts.one.pick(id)}
function burParts(){
 const q={tabs:el('div',''),zones:el('div',''),title:el('strong',''),told:el('div',''),top:el('div',''),bar:el('div',''),shared:el('p',''),list:el('div',''),aside:el('div',''),ask:el('button','Ask again')}
 q.tabs.className='tabs apptabs';q.tabs.role='group';q.tabs.ariaLabel='Burble'
 q.tabs.append(...['Drop zones','Load boards','Settings'].map(name=>{const b=el('button',name);b.type='button';b.onclick=()=>{bur.view=name;drawBur()};return b}))
 q.title.className='big';q.title.role='status';q.top.className='host';q.top.append(q.title,q.told,el('p',Burble.NOTICE));q.bar.className='fields picks';q.ask.type='button';q.ask.className='primary';q.ask.onclick=()=>{if(q.ask.ariaDisabled!=='true')bur.data.settings.homeLat===null||bur.lost?loadBur():burAsk()}
 const put=(label,...options)=>{const l=el('label',label),n=el('select','');n.className='field';l.append(n);q.bar.append(l);n.fill=list=>n.replaceChildren(...list.map(([v,t])=>option(v,t)));n.fill(options);return n}
 q.day=put('Day');q.order=put('Start with',['first','Exceptions'],['near','The nearest'],['best','The best score']);q.order.value=bur.order
 q.day.onchange=()=>{bur.day=q.day.value;drawBur()};q.order.onchange=()=>{bur.order=q.order.value;drawBur()}
 const limits=el('details',''),rules=el('ul','');limits.className='host'
 rules.append(...['ceiling','wind','precip','visibility'].map(k=>el('li',Burble.gateExplanation(k).replace(/^./,c=>c.toUpperCase()))))
 limits.append(el('summary','No-Go limits'),el('p','Any one of these makes a drop zone No-Go. They are the older app’s rules, and your wishes do not move them.'),rules,el('p','Gusts count at 85 percent, so gusts below about 33 kt alone are not No-Go. Wind, visibility and cloud are averages of 10:00 to 16:00, so one bad hour can hide in them. Rain and gusts count at their worst hour.'))
 q.zones.append(q.top,q.ask,q.bar,q.shared,q.list,q.aside,limits);return q
}
function drawBur(){
 const d=bur.data
 if(!d){burBox.replaceChildren(el('p',bur.lost?'Your Burble settings could not be read. '+bur.lost:'Loading your drop zones…'),...(bur.lost?[action('Try again',loadBur)]:[]));return}
 if(!d.places.length){bur.parts=null;burBox.replaceChildren(el('p','No drop zones are in Atlas yet. They come from your older Burble app, with or without your settings.'),el('p','To type the settings in here yourself, run atlas/burble_import.py on the desktop with only a copy of the older app’s dropzones.json.'),el('p','To bring the settings too: in that app choose Manage dropzones, then Export settings. Then run it with that file as well. docs/ai/specs/BURBLE-02.md has the steps.'),atlasSettingsLink('Burble','Burble has no settings until its drop zones are here.'),...(bur.lost?[el('p','Not updated. '+bur.lost),action('Try again',loadBur)]:[]));return}
 const first=!bur.parts,q=bur.parts||=burParts()
 if(first){q.body=el('div','');burBox.replaceChildren(q.tabs,q.body)}
 for(const b of q.tabs.children)b.ariaCurrent=String(b.textContent===bur.view)
 if(bur.view==='Settings'&&!q.settings){q.settings=el('div','');q.home=burHome();q.one=burOne();q.settings.append(atlasSettingsLink('Burble'),q.home.box,q.one.box)}
 if(bur.view==='Load boards')q.boards||=burBoards()
 q.home?.draw(d);q.one?.draw(d);q.boards?.draw(d)
 setTimeout(burReadBoards)
 const view=bur.view==='Settings'?q.settings:bur.view==='Load boards'?q.boards.box:q.zones;if(q.body.children[0]!==view)q.body.replaceChildren(view)
 if(!bur.day||bur.day<today())bur.day=burDay(new Date().getHours()<16?0:1)
 const days=today();if(q.days!==days){q.days=days;q.day.fill(Array.from({length:10},(_,n)=>[burDay(n),(n?'':'Today, ')+new Date(burDay(n)+'T12:00').toLocaleDateString('en-US',{...(n?{weekday:'short'}:{}),month:'short',day:'numeric'})]))}
 q.day.value=bur.day
 const w=bur.weather,now=burNow(w),s=burState(d,w,now,bur),{rows,aside}=burList(d,w,bur.day,now,bur.missed&&'Atlas did not give the weather.'),sorted=burSort(rows,bur.order),count=x=>rows.filter(r=>r.word===x).length
 if(q.title.textContent!==s.title)q.title.textContent=s.title
 const scored=rows.length-count('No-Go')-count('Not known')
 const told=JSON.stringify([s,rows.length,scored,count('No-Go')])
 if(q.was!==told){q.was=told;q.told.replaceChildren(...s.lines.map(t=>el('p',t)),facts([['Drop zones listed',String(rows.length)],['No-Go',String(count('No-Go'))],['Not known',String(count('Not known'))],['With a score',String(scored)],...s.figures]))}
 q.ask.hidden=!!w&&!w.fetching&&!bur.lost&&!bur.missed;q.ask.ariaDisabled=String(bur.asking);q.ask.textContent=bur.asking?'Asking…':w?'Ask again':'Try again'
 // One reason that holds for every row is said above the list and inside each row, not on every line.
 const common=rows.length>1&&rows.every(r=>r.why.length===1&&r.why[0]===rows[0].why[0])&&rows[0].word==='Not known'?rows[0].why[0]:'',key=JSON.stringify([sorted,common,aside,d.settings.columns,d.load_boards&&d.settings.boards.map(b=>burShown(bur.loads.get(b.dzId)))])
 if(q.key===key)return
 q.key=key;q.shared.hidden=!common;q.shared.textContent=common&&'Not known for every drop zone listed. '+common;q.list.className='zones cols'+(d.settings.columns||'')
 const at=document.activeElement,held=q.list.contains?.(at)&&[at.closest('.dz')?.dz,at.tagName]
 q.list.replaceChildren(...(sorted.length?sorted.map(r=>burRow(r,common)):[el('p','No drop zone is in reach. Raise the distance in Settings, or list one always.')]))
 if(held)[...q.list.children].find(b=>b.dz===held[0])?.querySelector(held[1])?.focus({preventScroll:true})
 const open=new Set([...q.aside.children].filter(b=>b.open).map(b=>b.of))
 q.aside.replaceChildren(...aside.map(([title,names])=>{const b=finList('Not listed: '+title.replace(/^./,c=>c.toLowerCase())+' ('+names.length+')',names);b.className='host';b.of=title;b.open=open.has(title);return b}))
}
// Text and not a number field, because the number keys of an iPhone have no minus.
function burNumber(n,low,high){
 const t=String(n.value??'').trim().replace('−','-'),v=/^-?(\d+\.?\d*|\.\d+)$/.test(t)?Number(t):NaN
 if(!(v>=low&&v<=high)){n.focus();throw Error(n.said+': enter a number from '+low.toLocaleString('en-US')+' to '+high.toLocaleString('en-US')+'.')}
 return v
}
const burPosition=(lat,lon)=>[burNumber(lat,-90,90),burNumber(lon,-180,180)]
// A form is a list of parts that are saved, or not, on their own. Each has its fields, show, which fills them from the settings,
// and put, which checks them and gives what they change in the settings. Only the parts the owner changed are put in.
// unused says that nothing in the fields counts, whatever was typed there.
function burUnits(f,units){
 const read=n=>n.type==='checkbox'?n.checked:String(n.value??''),now=u=>JSON.stringify(u.unused?.()?null:u.inputs.map(read)),fresh=(u,s)=>{u.show(s);u.was=now(u)}
 f.fill=s=>{for(const u of units)fresh(u,s)}
 f.mine=()=>units.filter(u=>now(u)!==u.was)
 // The parts not touched show the newer settings. What was typed stays.
 f.rebase=s=>{for(const u of units){const typed=u.inputs.map(read),mine=now(u)!==u.was;fresh(u,s);if(mine)u.inputs.forEach((n,i)=>{if(n.type==='checkbox')n.checked=typed[i];else n.value=typed[i]})}}
}
function burText(f,label,most=500){const n=gigField(f.fields,label,'text');n.autocomplete='off';n.spellcheck=false;n.maxLength=most;return n}
function burTick(label){const l=el('label',''),n=el('input','');n.type='checkbox';l.className='tick';l.append(n,label);n.row=l;return n}
// The route takes the whole of the settings. They go back as Atlas gave them, with only the owner's own changes put in.
// known is the state the form was filled from.
async function burSave(f,chosen){
 // Without a change there is nothing to save, so a newer state in Atlas is shown and not mistaken for a save.
 if(!f.mine().length){
  f.edited=false;f.known=f.key=null;await loadBur();if(bur.lost)throw Error('Nothing was changed, and the settings could not be read again. '+bur.lost)
  drawBur();return 'Nothing was changed. This shows what Atlas holds now.'
 }
 const before=bur.data,puts=f.mine().map(u=>u.put()),change=s=>puts.reduce((s,put)=>put(s),s)
 const clash=async()=>{
  f.edited=true;await loadBur();if(bur.lost)throw Error('The settings changed and could not be read again. '+bur.lost)
  const s=bur.data.settings
  // The other change can be this very one, saved although its answer was lost.
  if(JSON.stringify(change(s))===JSON.stringify(s)){f.next=chosen;f.edited=false;f.known=f.key=null;drawBur();return 'Saved. Atlas already holds this.'}
  f.rebase(s);f.known=bur.data.revision;f.redraw?.()
  throw Error('The settings in Atlas have changed since you opened them, so this was not saved: '+f.mine().map(u=>u.label).join(', ')+'. It is still here as you typed it, and the rest shows what Atlas holds now. Save again to put yours in.')
 }
 if(f.known!==before.revision)return clash()
 const settings=change(before.settings);let r
 try{r=await api('burble/settings',{revision:f.known,settings:JSON.stringify(settings)})}catch(e){if(e.status!==409)throw e;return clash()}
 f.next=chosen
 for(const x of [bur.parts?.home,bur.parts?.one])if(x&&x!==f&&x.known===f.known)x.known=r.revision
 // The page holds the saved state at once, so that what is typed next starts from it.
 f.edited=false;f.known=null;bur.data={...bur.data,revision:r.revision,settings};bur.weather=null;drawBur();loadBur();return 'Saved.'
}
function burHome(){
 const f=gigForm('Home and wishes','Save',()=>send());f.known=null
 const lat=burText(f,'Home latitude',20),lon=burText(f,'Home longitude',20),keys={maxDistanceMi:['Farthest distance, miles',25,1000],minimumCeilingFt:['Ceiling at least, ft',3000,14000],maximumWindKt:['Wind up to, kt',8,27],maximumPrecipChance:['Rain chance up to, %',5,95],minimumVisibilitySm:['Visibility at least, miles',4,10]},boxes={}
 for(const k in keys){boxes[k]=burText(f,keys[k][0],20);boxes[k].inputMode='decimal'}
 const l=el('label','Columns on a wide screen'),columns=el('select','');columns.className='field';for(const [v,t] of [['','As many as fit'],['1','1'],['2','2'],['3','3']])columns.append(option(v,t));l.append(columns);f.fields.append(l)
 f.box.append(el('p','Your home position stays in Atlas. It is never sent to a weather service. Empty both boxes to take it out.'));f.end()
 burUnits(f,[
  {label:'Home position',inputs:[lat,lon],show:s=>{lat.value=s.homeLat??'';lon.value=s.homeLon??''},put:()=>{
   const empty=[lat,lon].filter(n=>!n.value.trim());if(empty.length===1){empty[0].focus();throw Error(empty[0].said+' is empty. Enter it too, or empty both to have no home position.')}
   const [homeLat,homeLon]=empty.length?[null,null]:burPosition(lat,lon);return s=>({...s,homeLat,homeLon})}},
  ...Object.entries(keys).map(([k,[label,low,high]])=>({label,inputs:[boxes[k]],show:s=>{boxes[k].value=k==='maxDistanceMi'?s[k]:s.preferences[k]},put:()=>{const v=burNumber(boxes[k],low,high);return s=>k==='maxDistanceMi'?{...s,[k]:v}:{...s,preferences:{...s.preferences,[k]:v}}}})),
  {label:'Columns on a wide screen',inputs:[columns],show:s=>{columns.value=String(s.columns??'')},put:()=>{const v=columns.value?Number(columns.value):null;return s=>({...s,columns:v})}}])
 const send=async()=>burSave(f)
 f.box.oninput=()=>{f.edited=true;f.said.textContent=''}
 f.draw=d=>{if(f.edited||f.known===d.revision)return;f.known=d.revision;f.fill(d.settings)}
 return f
}
function burOne(){
 const f=gigForm('One drop zone','Save',()=>send()),box=el('div',''),mine=el('div',''),l=el('label','Drop zone'),pick=el('select',''),extra=el('div',''),place=el('div',''),always=burTick('Always list it, however far it is'),hide=burTick('Hide it'),fix=burTick('Use another position than the one on the list')
 f.known=null;f.form=f.box;pick.className='field';extra.className=place.className='fields';l.append(pick);f.fields.append(l);l.style.gridColumn='1/-1';mine.className='host'
 const into=n=>({fields:n}),number=burText(into(extra),'Its number at Burble',16),name=burText(into(extra),'Its name',150),lat=burText(into(place),'Latitude',20),lon=burText(into(place),'Longitude',20),label=burText(into(place),'Name of the place (optional)',500),code=burText(into(place),'Airport code (optional)',100)
 number.inputMode='numeric';f.box.append(extra,always.row,hide.row,fix.row,place);f.end();box.append(f.box,mine)
 const id=()=>pick.value==='new'?null:Number(pick.value),show=()=>{extra.hidden=pick.value!=='new';place.hidden=!fix.checked}
 const fill=()=>{
  f.known=bur.data.revision;f.edited=false;number.value=name.value='';f.fill(bur.data.settings);show()
 }
 // Set by send, which has read the number and the name of a drop zone that is not on the list.
 let chosen,called
 burUnits(f,[
  {label:'Always list it',inputs:[always],show:s=>{always.checked=s.boards.some(b=>b.dzId===id())},put:()=>{const at=chosen,name=called,on=always.checked;return s=>{const has=s.boards.some(b=>b.dzId===at);return {...s,boards:on?has?s.boards:[...s.boards,{dzId:at,name}]:s.boards.filter(b=>b.dzId!==at)}}}},
  {label:'Hide it',inputs:[hide],show:s=>{hide.checked=s.hiddenDzIds.includes(id())},put:()=>{const at=chosen,on=hide.checked;return s=>({...s,hiddenDzIds:on?[...new Set([...s.hiddenDzIds,at])]:s.hiddenDzIds.filter(x=>x!==at)})}},
  {label:'Its position',inputs:[fix,lat,lon,label,code],unused:()=>!fix.checked,show:s=>{const o=s.dzOverrides[id()];fix.checked=!!o;lat.value=o?.lat??'';lon.value=o?.lon??'';label.value=o?.label??'';code.value=o?.icaoId??''},put:()=>{
   const at=chosen;let own=null;if(fix.checked){const [y,x]=burPosition(lat,lon);own={lat:y,lon:x,label:label.value.trim()||null,icaoId:code.value.trim()||null}}
   return s=>{const dzOverrides={...s.dzOverrides};if(own)dzOverrides[at]=own;else delete dzOverrides[at];return {...s,dzOverrides}}}}])
 f.redraw=show
 const send=async()=>{
  let at=id();called=at===null?'':burName(bur.data,at)
  if(at===null){at=burNumber(number,1,Number.MAX_SAFE_INTEGER);called=name.value.trim();if(!Number.isInteger(at)){number.focus();throw Error('Its number at Burble: enter a whole number.')}if(!called){name.focus();throw Error('Its name: enter a name.')}}
  if(pick.value==='new'&&!always.checked){always.focus();throw Error('A drop zone that is not on the list is only shown when it is always listed. Tick that first.')}
  chosen=at;return burSave(f,at)
 }
 f.form.oninput=e=>{if(e?.target===pick)return;f.edited=true;f.said.textContent='';show()}
 pick.onchange=()=>{f.release();fill()}
 const mineList=d=>{
  const s=d.settings,all=new Map(),note=(k,t)=>all.set(k,[...(all.get(k)||[]),t]);s.boards.forEach(b=>note(b.dzId,'always listed'));s.hiddenDzIds.forEach(k=>note(k,'hidden'));Object.keys(s.dzOverrides).forEach(k=>note(Number(k),'position corrected'))
  const held=mine.contains?.(document.activeElement)&&document.activeElement.dz
  mine.replaceChildren(el('h3','What you changed'),...(all.size?[...all].sort((a,b)=>burName(d,a[0]).localeCompare(burName(d,b[0]))).map(([k,t])=>{const row=item(burName(d,k),t.join(', ')),b=el('button','Change');b.type='button';b.dz=k;b.ariaLabel='Change '+burName(d,k);b.onclick=()=>out.pick(k);row.append(b);return row}):[el('p','Every drop zone is as it stands on the list.')]))
  if(held)[...mine.children].map(r=>r.children[r.children.length-1]).find(b=>b?.dz===held)?.focus({preventScroll:true})
 }
 const out=f;f.box=box
 f.draw=d=>{
  const key=d.revision+' '+d.places_revision
  if(f.key!==key){
   f.key=key;const ids=[...new Set([...d.places.map(p=>p.dzId),...d.settings.boards.map(b=>b.dzId),...d.settings.hiddenDzIds,...Object.keys(d.settings.dzOverrides).map(Number),...(f.edited&&id()?[id()]:[])])].map(k=>[String(k),burName(d,k)]).sort((a,b)=>a[1].localeCompare(b[1])),now=f.next!==undefined?String(f.next):pick.value
   f.next=undefined;pick.replaceChildren(...[...ids,['new','One that is not on the list…']].map(([v,t])=>option(v,t)));pick.value=ids.some(x=>x[0]===now)||now==='new'?now:ids[0][0];mineList(d)
  }
  if(!f.edited&&f.known!==d.revision)fill()
 }
 f.pick=k=>{if(f.go.ariaDisabled==='true'){f.said.textContent='Still saving. Wait a moment.';return}f.release();pick.value=String(k);fill();pick.focus({preventScroll:true});f.form.scrollIntoView?.({block:'nearest'})}
 return f
}
function forgetBur(){bur.asked++;burBox.replaceChildren();Object.assign(bur,{shown:false,data:null,weather:null,lost:'',missed:'',asking:false,running:null,day:'',order:'first',view:'Drop zones',parts:null,open:new Set(),loads:new Map(),more:new Set(),reading:false})}
// Weather gets old while the page is open. This only looks at the clock again and asks nobody.
function burLook(){if(!document.hidden&&bur.shown&&bur.data?.places.length&&tab==='Apps')drawBur()}
// Names are dropped when the page is put away or Burble is left, and after 90 seconds wherever the owner is. Looking again asks again.
function burUnname(c){let had=false;for(const l of c.loads||[])if(l.people.length){l.people=[];had=true}if(had)c.next=0;return had}
function burForget(){
 const away=!burSeen();let had=false
 for(const c of bur.loads.values())if(away||burSeconds(c)>=LOADS_NAMES-5)had=burUnname(c)||had
 if(had&&bur.data&&bur.parts)drawBur()
}
function burAway(){burForget();if(!document.hidden)for(const c of bur.loads.values())c.next=0;burLook();burReadBoards()}
setInterval(burLook,15000);setInterval(()=>{burForget();burReadBoards()},5000);document.addEventListener('visibilitychange',burAway)
