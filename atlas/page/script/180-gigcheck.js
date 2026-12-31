// GigCheck on the owner's own records, kept in Atlas (GIG-03). The forms are made once, so a reload never empties one that is half filled.
const gigBox=el('div',''),gig={data:null,lost:'',view:'Offer',views:{},top:null,asked:0,shift:'',open:new Set()}
gigBox.id='gig'
const today=()=>{const d=new Date();return d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0')}
const perHour=(cents,minutes)=>usd(cents*60/minutes),amount=v=>(v/100).toFixed(2),miles=v=>(v/100).toLocaleString('en-US')
const hoursFor=(cents,rate)=>(Math.ceil(cents/rate*10)/10).toFixed(1)+' h'
function gigField(box,label,type='number',mode='decimal'){
 const l=el('label',label),n=el('input','');n.type=type;n.className='field';n.said=label.replace(/(, [$%]| \(optional\))+$/,'')
 if(type==='number'){n.inputMode=mode;n.step='any'}
 l.append(n);box.append(l);return n
}
// What is typed, in hundredths. An empty optional field gives none.
function typed(n,{positive=false,optional=false,whole=false,quiet=false,least=0,most=Infinity}={}){
 const v=String(n.value??'').trim().replace(/^\./,'0.')
 if(!v&&optional&&!n.validity?.badInput)return null
 try{const h=Number(G.fixed(v,n.said,positive));if(whole&&h%100||h<least*100||h>most*100)throw Error();return whole?h/100:h}
 catch{if(!quiet)n.focus();throw Error(n.said+': enter '+(whole?'a whole number'+(positive?' above zero':''):(positive?'a number above zero':'zero or a higher number')+', with at most two decimals')+(least?', from '+least:'')+(most<Infinity?(least?' to ':', up to ')+most.toLocaleString('en-US'):'')+'.')}
}
// A form that is sent once at a time and says what became of it, in place.
function gigForm(title,button,work,keeps=true){
 const box=el('form',''),fields=el('div',''),go=el('button',button),said=el('p','')
 box.className='host';fields.className='fields';box.noValidate=true;go.className='primary';go.type='submit';said.role='status'
 box.append(el('h3',title),fields)
 // Nothing can be typed while a save is on its way: it would be lost when the answer empties or refills the form.
 // The fields keep the focus. Without it a digit is a shortcut to another section.
 let busy=false
 const still=on=>{busy=on;for(const n of box.querySelectorAll?.('input,select,textarea')||[])if(n.type==='checkbox'||n.tagName==='SELECT')n.ariaDisabled=String(on);else n.readOnly=on}
 for(const kind of ['click','mousedown','keydown'])box.addEventListener?.(kind,e=>{if(!busy||e.key==='Tab')return;if(kind==='keydown')e.stopPropagation();if(e.target.type==='checkbox'||e.target.tagName==='SELECT'||kind==='click')e.preventDefault()},true)
 let turn=0
 box.onsubmit=async e=>{
  e?.preventDefault?.();if(go.ariaDisabled==='true')return
  const mine=++turn,current=session,mineStill=()=>mine===turn&&current===session,doing=work(),held=document.activeElement
  go.ariaDisabled='true';still(keeps);said.textContent='Working…'
  try{const done=await doing;if(mineStill())said.textContent=done||''}
  catch(e){if(mineStill())said.textContent=e.message}
  finally{if(mine===turn){go.ariaDisabled='false';still(false)}if(mineStill()&&held&&box.contains?.(held)&&document.activeElement===document.body)held.focus({preventScroll:true})}
 }
 // Let go of an answer that is no longer wanted.
 const release=()=>{turn++;go.ariaDisabled='false';still(false);said.textContent=''}
 return {box,fields,said,go,release,end:()=>box.append(go,said)}
}
async function loadGig(){
 const current=session,mine=++gig.asked,old=()=>current!==session||mine!==gig.asked
 try{const d=await api('gig?today='+today(),undefined,false,10);if(old())return;gig.data=d;gig.lost='';gig.read=new Date().toLocaleTimeString()}
 catch(e){if(old())return;gig.lost=e.message}
 drawGig()
}
function gigTop(d){
 const s=d.settings,w=d.week,left=Math.max(0,s.goal_cents-w.cents),pace=w.minutes?w.cents*60/w.minutes:null
 const box=el('div',''),bar=el('div',''),fill=el('i',''),big=el('strong',left?usd(left)+' to go this week':'Weekly goal reached')
 box.className='host';big.className='big';bar.className='goal';bar.ariaHidden='true';fill.style.width=Math.max(0,Math.min(100,w.cents/s.goal_cents*100))+'%';bar.append(fill)
 box.append(big,bar,facts([['Since Monday, after driving cost',usd(w.cents)+' of '+usd(s.goal_cents)],['Logged',w.count?(w.minutes/60).toFixed(1)+' h in '+many(w.count,'shift'):'no shifts this week'],
  ...(pace===null?[]:[['Per hour this week',usd(pace)]]),...(left?[['Still needed at '+usd(s.hourly_cents)+' an hour',hoursFor(left,s.hourly_cents)],...(pace>0?[['Still needed at this week’s pace',hoursFor(left,pace)]]:[])]:[])]))
 return box
}
function offerForm(){
 const wrap=el('div',''),answer=el('div',''),f=gigForm('Check an offer','Work it out',send,false);let version=0,idle=null
 wrap.className='split';answer.className='host';answer.ariaLive='polite'
 const pay=gigField(f.fields,'Pay offered, $'),out=gigField(f.fields,'Miles to drop off'),back=gigField(f.fields,'Miles back (optional)'),minutes=gigField(f.fields,'Total minutes with waiting (optional)','number','numeric'),tolls=gigField(f.fields,'Tolls, $ (optional)')
 const more=el('details',''),extra=el('div','');extra.className='fields'
 more.append(el('summary','Count a Spark bonus'),el('p','Counted while this is open. Give your own estimate of the chance to get the bonus in time, with this trip and without it.'),extra)
 const bonus=gigField(extra,'Bonus, $'),done=gigField(extra,'Trips done','number','numeric'),need=gigField(extra,'Trips needed','number','numeric'),take=gigField(extra,'Chance if taken, %'),skip=gigField(extra,'Chance if skipped, %')
 f.box.append(more);f.end();wrap.append(f.box,answer)
 // The answer is read out when it changes, so it is only redrawn when there is something else to say.
 const clear=()=>{
  version++;const s=gig.data?.settings,goal=s?'Goal '+usd(s.hourly_cents)+' an hour · driving cost '+usd(s.cost_cents)+' a mile · '+(s.extra100?miles(s.extra100)+' miles back unless you enter others':'no miles back unless you enter them'):''
  if(idle!==goal)answer.replaceChildren(el('h3','Time budget'),el('p','Enter pay and miles to see how long the trip may take.'),...(goal?[el('p',goal)]:[]))
  idle=goal
 }
 f.box.oninput=more.ontoggle=wrap.clear=()=>{f.release();clear()}
 async function send(){
  clear();const mine=version
  const body={pay_cents:typed(pay,{positive:true,most:500}),miles100:typed(out,{positive:true,most:500}),back100:typed(back,{optional:true,most:500}),minutes:typed(minutes,{optional:true,whole:true,positive:true,most:1440}),tolls_cents:typed(tolls,{optional:true,most:500})??0}
  if(more.open)body.spark={bonus_cents:typed(bonus,{positive:true,most:5000}),completed:typed(done,{whole:true,most:499}),required:typed(need,{whole:true,positive:true,most:500}),take100:typed(take,{most:100}),skip100:typed(skip,{most:100})}
  const r=await api('gig/offer',body,true,10),b=r.scenario
  if(mine!==version)return
  idle=null
  const n=body.minutes,big=el('strong',many(r.budget,'minute'));big.className='big'
  answer.replaceChildren(el('h3',n===null?'Time budget':r.meets?'Meets your goal':'Below your goal'),big,
   el('p',r.net_cents<=0?'The costs use up the whole pay.':!r.budget?'Not one full minute at your goal.':'At most, for everything: pickup, shopping, waiting, delivery and the way back.'),
   facts([['Left after costs',usd(r.net_cents)],['Driving cost'+(body.tolls_cents?' and tolls':''),usd(r.cost_cents)],['All miles',miles(r.miles100)],...(n===null?[]:[['Per hour in '+many(n,'minute'),usd(r.hourly_cents)],['Ask at least',usd(r.minimum_cents)]])]),
   ...(b?[el('h3','With the Spark bonus'),el('p',many(b.remaining,'trip')+' to go before this one. By your estimate this trip is worth '+usd(b.change_cents)+' in bonus. That makes '+many(b.budget,'minute')+(b.hourly_cents===null?'':', or '+usd(b.hourly_cents)+' an hour')+'.')]:[]))
 }
 clear();return wrap
}
function gigShift(s,goal){
 const hour=s.net_cents*60/s.minutes,cost=s.gross_cents-s.net_cents,short=Math.ceil(goal*s.minutes/60)-s.net_cents
 const row=item(s.day+(s.start?' '+s.start:'')+' · '+s.platform,usd(hour)+'/h',usd(s.net_cents)+' after driving cost · '+many(s.minutes,'minute')+' · '+miles(s.miles100)+' miles',short>0?usd(short)+' short of '+usd(goal)+' an hour':'')
 const sum=el('details',''),b=el('button','Remove')
 sum.open=gig.open.has(s.id);sum.ontoggle=()=>sum.open?gig.open.add(s.id):gig.open.delete(s.id)
 b.ariaLabel='Remove the '+s.platform+' shift of '+s.day;b.onclick=()=>gigMove(b,s,true)
 sum.append(el('summary','How it adds up'),el('p',usd(s.gross_cents)+' paid, less '+usd(cost)+' for '+miles(s.miles100)+' miles at '+usd(s.rate_cents)+' a mile, leaves '+usd(s.net_cents)+'. The cost per mile is the one from the day it was saved.'),b)
 row.append(sum);return row
}
async function gigMove(b,s,removed){
 const current=session,said=gig.views.Shifts.said;b.disabled=true
 try{
  await api('gig/shifts/'+s.id+'/removed',{removed},true);if(current!==session)return
  await loadGig();if(current!==session)return
  said.textContent=removed?'Removed the '+s.platform+' shift of '+s.day+'. You can put it back under Removed shifts.':'Put back the '+s.platform+' shift of '+s.day+'.'
 }catch(e){if(current===session)said.textContent=e.message}
 finally{b.disabled=false;if(current===session&&!b.isConnected){said.tabIndex=-1;said.focus()}}
}
function shiftsView(){
 const wrap=el('div',''),split=el('div',''),list=el('div',''),said=el('p',''),f=gigForm('Log a shift','Save shift',send)
 split.className='split log';list.className='host';said.role='status'
 const l=el('label','Platform'),platform=el('select','');platform.className='field';platform.append(...(gig.data?.platforms||[]).map(p=>el('option',p)));l.append(platform);f.fields.append(l)
 const day=gigField(f.fields,'Day','date'),start=gigField(f.fields,'Start time (optional)','time'),pay=gigField(f.fields,'Total pay, $'),driven=gigField(f.fields,'All miles driven'),minutes=gigField(f.fields,'Minutes online with waiting','number','numeric')
 let shown=day.value=today(),asked=''
 // An empty form left open overnight moves on to the new day, unless another day was chosen.
 const roll=()=>{if(day.value===shown&&![pay,driven,minutes,start].some(n=>n.value))shown=day.value=today()}
 f.box.oninput=roll
 f.box.append(el('p','With two apps on at once, count each mile and minute only once.'));f.end()
 async function send(){
  if(!day.value){day.focus();throw Error('Day: choose a day.')}
  if(day.value===shown&&shown!==today()&&asked!==today()){asked=today();day.focus();throw Error('Day: it is past midnight. Check the day, then save again.')}
  if(day.value>today()){day.focus();throw Error('Day: that day has not come yet.')}
  if(start.validity?.badInput){start.focus();throw Error('Start time: enter hours and minutes, or clear it.')}
  // One ID until it is saved. If an answer is lost, pressing again cannot log a second shift.
  gig.shift||='s-'+crypto.randomUUID()
  const body={id:gig.shift,day:day.value,start:start.value?start.value.slice(0,5):null,platform:platform.value,gross_cents:typed(pay,{most:10000}),miles100:typed(driven,{most:2000}),minutes:typed(minutes,{whole:true,positive:true,most:1440})}
  try{await api('gig/shifts',body)}
  catch(e){
   if(e.status!==409)throw e
   gig.shift='';await loadGig();throw Error(/was removed/.test(e.message)?'This shift was saved before and then removed. Put it back under Removed shifts.':'An earlier try was saved with other figures. It is in the list. Remove it there if it is wrong, then save again.')
  }
  gig.shift='';for(const n of [pay,driven,minutes,start])n.value=''
  shown=day.value=today()
  await loadGig()
  return 'Saved.'+(gig.lost?' The list could not be updated. '+gig.lost:'')
 }
 split.append(f.box,list);wrap.append(split,forecastForm());wrap.said=said
 wrap.draw=d=>{
  roll()
  const gone=el('details','');gone.open=gig.open.has('removed');gone.ontoggle=()=>gone.open?gig.open.add('removed'):gig.open.delete('removed')
  gone.append(el('summary','Removed shifts ('+(d.removed_count>d.removed.length?'latest '+d.removed.length+' of ':'')+d.removed_count+')'),el('p','They count in no total.'),...d.removed.map(s=>{const row=item(s.day+' · '+s.platform,usd(s.net_cents)),b=el('button','Put back');b.ariaLabel='Put back the '+s.platform+' shift of '+s.day;b.onclick=()=>gigMove(b,s,false);row.append(b);return row}))
  list.replaceChildren(el('h3','Shifts'),said,el('p',d.count?(d.count>d.shifts.length?'The latest '+d.shifts.length+' of '+d.count:many(d.count,'shift'))+', newest first by when they were saved.':'No shifts logged yet. The first one you save appears here.'),...d.shifts.map(s=>gigShift(s,d.settings.hourly_cents)),...(d.removed.length?[gone]:[]))
 }
 return wrap
}
function planView(){
 const wrap=el('div','');wrap.className='thirds'
 wrap.draw=d=>wrap.replaceChildren(...(d.days.length?[['By weekday',d.days],['By start time',d.periods,'Morning from 5 am, midday from 11, afternoon from 2 pm, evening from 5, overnight from 10.'],['By platform',d.by_platform]].map(([title,groups,note])=>{
  const box=el('div','');box.className='host'
  box.append(el('h3',title),...groups.map(g=>item(g.label,perHour(g.cents,g.minutes)+'/h',many(g.count,'shift')+' · '+(g.minutes/60).toFixed(1)+' h · '+usd(g.cents)+' after driving cost')),...(note?[el('p',note)]:[]));return box
 }):[el('p','No shifts logged up to today. After a few, this shows when and where an hour earns more.')]))
 return wrap
}
function gigSettings(){
 const f=gigForm('Goal and costs','Save settings',send),keys={},car={};let known=null,edited=false,unsure=[],byHand=''
 const limit={goal_cents:[1,50000],hourly_cents:[1,500],cost_cents:[0,5],extra100:[0,200],gas_cents:[0,25],mpg100:[1,200],upkeep_cents:[0,2],wear_cents:[0,2]},within=k=>({least:limit[k][0],most:limit[k][1]})
 f.box.className='host settings'
 for(const [k,label] of [['goal_cents','Weekly goal, $'],['hourly_cents','Hourly goal, $'],['cost_cents','Driving cost per mile, $'],['extra100','Miles back when none are entered']])keys[k]=gigField(f.fields,label)
 const l=el('label',''),tick=el('input',''),vehicle=el('div',''),sum=el('p','');tick.type='checkbox';l.className='tick';l.append(tick,'Work the driving cost out from my vehicle');vehicle.className='fields'
 for(const [k,label] of [['gas_cents','Gas per gallon, $'],['mpg100','Miles per gallon'],['upkeep_cents','Upkeep and tires per mile, $'],['wear_cents','Loss of value per mile, $']])car[k]=gigField(vehicle,label)
 f.box.append(l,vehicle,sum,el('p','Goals count what is left after the driving cost, before tax. A new cost applies to offers and to shifts saved from now on.'));f.end()
 const rate=()=>{const [g,m,u,w]=Object.values(car).map(n=>typed(n,{quiet:true}));return Math.floor((200*g+m)/(2*m))+u+w}
 const show=()=>{
  const cost=keys.cost_cents
  // Unticking the box gives back the cost that stood there.
  if(tick.checked&&!cost.disabled)byHand=cost.value;else if(!tick.checked&&cost.disabled)cost.value=byHand
  vehicle.hidden=sum.hidden=!tick.checked;cost.disabled=!!tick.checked;if(!tick.checked)return
  let r=NaN;try{r=rate()}catch{}
  keys.cost_cents.value=Number.isFinite(r)?amount(r):'';sum.textContent=Number.isFinite(r)?'Comes to '+usd(r)+' a mile.':'Fill in all four to see the cost per mile.'
 }
 const fill=s=>{known=s.revision;edited=keys.cost_cents.disabled=false;for(const k in keys)keys[k].value=amount(s[k]);tick.checked=!!s.vehicle;for(const k in car)car[k].value=s.vehicle?amount(s.vehicle[k]):'';show()}
 f.box.oninput=()=>{edited=true;f.said.textContent='';show()}
 async function send(){
  const body={revision:known,vehicle:null};for(const k in keys)if(k!=='cost_cents'||!tick.checked)body[k]=typed(keys[k],within(k))
  if(tick.checked){body.vehicle={};for(const k in car)body.vehicle[k]=typed(car[k],within(k))}
  try{await api('gig/settings',body)}
  catch(e){
   if(e.lost)unsure.push(body)
   if(e.status!==409)throw e
   edited=true;await loadGig();if(gig.lost)throw Error('The settings changed and could not be read again. '+gig.lost)
   // The other change may be this form's own, saved although its answer was lost.
   const s=gig.data.settings,own=unsure.some(u=>['goal_cents','hourly_cents','extra100',...(u.vehicle?[]:['cost_cents'])].every(k=>u[k]===s[k])&&Object.keys(car).every(k=>u.vehicle?.[k]===s.vehicle?.[k]))
   unsure=[];if(own){known=s.revision;return send()}
   fill(s);throw Error('The settings were changed somewhere else, so yours were not saved. The current ones are shown now.')
  }
  unsure=[];edited=false;known=null;await loadGig();return 'Settings saved.'+(gig.lost?' The page could not be updated. '+gig.lost:'')
 }
 f.box.draw=d=>{if(!edited&&d.settings.revision!==known)fill(d.settings)}
 return f.box
}
function drawGig(){
 const d=gig.data,make={Offer:offerForm,Shifts:shiftsView,Plan:planView,Settings:gigSettings}
 if(!d){gigBox.replaceChildren(el('p',gig.lost?'Your GigCheck records could not be read. '+gig.lost:'Loading your GigCheck records…'),...(gig.lost?[action('Try again',loadGig)]:[]));return}
 if(!gig.top){
  gig.top=el('div','');gig.tabs=el('div','');gig.body=el('div','');gig.tabs.className='tabs';gig.tabs.role='group';gig.tabs.ariaLabel='GigCheck'
  gig.tabs.append(...Object.keys(make).map(name=>{const b=el('button',name);b.onclick=()=>{gig.view=name;drawGig()};return b}))
  gigBox.replaceChildren(gig.top,gig.tabs,gig.body)
 }
 showTag()
 const view=gig.views[gig.view]||=make[gig.view]()
 gig.top.replaceChildren(el('p',gig.lost?'Read at '+gig.read+'. Not updated, so this may be old. '+gig.lost:'Your own records, kept in Atlas. Only the owner’s sign-in shows them. Read at '+gig.read+'.'),gigTop(d))
 for(const b of gig.tabs.children)b.ariaCurrent=String(b.textContent===gig.view)
 for(const v of Object.values(gig.views))v.draw?.(d)
 const s=JSON.stringify(d.settings);if(gig.costs!==s){gig.costs=s;gig.views.Offer?.clear()}
 if(gig.body.children[0]!==view)gig.body.replaceChildren(view)
}
function forgetGig(){gig.shown=samples.hidden=false;gig.asked++;gigBox.replaceChildren();Object.assign(gig,{data:null,read:'',lost:'',view:'Offer',views:{},top:null,tabs:null,body:null,shift:'',costs:'',open:new Set()})}
