// Finance on the owner's own records, a copy from the older app (FIN-05). apps/finance/figures.js works everything out here, on the page.
const finBox=el('div',''),fin={shown:false,data:null,files:null,work:null,lost:'',asked:0,day:'',read:'',form:null,shut:null,said:'',busy:false,ticks:{},folds:new Set(),openers:new Map(),rows:0,span:30,at:null,bars:30,barAt:null,extra:'',income:'',reading:null,rest:null}
finBox.id='fin'
// Overview and Settings (FRAME-01). The overview stays drawn while Settings shows, so it keeps its search and its place.
const finTabs=el('div',''),finSet=el('div',''),finSetRows=el('div',''),bankLine=el('div','')
finSet.id='fin-set';bankLine.className='row bank-line';bankLine.hidden=true;fin.view='Overview'
function goFin(name){fin.view=name;drawFinTabs()}
function drawFinTabs(){
 if(!finTabs.children.length){finTabs.className='tabs apptabs';finTabs.role='group';finTabs.ariaLabel='Finance';finTabs.append(...['Overview','Settings'].map(name=>{const b=el('button',name);b.type='button';b.onclick=()=>goFin(name);return b}));finSet.append(atlasSettingsLink('Finance'),bankBox,finSetRows)}
 for(const b of finTabs.children)b.ariaCurrent=String(b.textContent===fin.view)
 finBox.hidden=fin.view!=='Overview';finSet.hidden=!finBox.hidden;drawBankLine();drawFinSet()
}
// Each form stays beside the figures it changes. Settings says what holds now and opens it there.
function finOpen(key){
 fin.rest?.();goFin('Overview');const n=fin.openers.get(key);if(!n)return
 for(let p=n.parentNode;p&&p!==finBox;p=p.parentNode)if(p.tagName==='DETAILS')p.open=true
 if(n.ariaExpanded==='false')n.click();n.focus({preventScroll:true});n.scrollIntoView({block:'center'})
}
function drawFinSet(){
 if(!fin.data?.records||!fin.files){finSetRows.className='';finSetRows.replaceChildren(...(fin.data&&!fin.data.records?[el('p','Spending limits, income and commitments can be set once Atlas has your finance records.')]:[]));return}
 const budget=fin.files['budget-settings']||{},each=Object.values(budget.categoryBudgets||{}).filter(finValue).length,runway=finOwn('runway')||{},items=Array.isArray(runway.items)?runway.items.length:0,travel=fin.openers.get('travel')
 const rows=[['budget','Spending limits',(finValue(budget.monthlySpendLimit)?dollars(finValue(budget.monthlySpendLimit))+' a month':'No monthly limit')+' · '+(each?many(each,'category','categories')+' with a limit':'no category has a limit')],
  ['income','Monthly income',finIncomeLabel(finIncome(runway.monthlyIncome))],['c+','Commitments',items?many(items,'commitment'):'None'],['bills','What counts as a bill',''],
  ['travel','Hotels and flights',travel?/^Count/.test(travel.textContent)?'Left out as work travel':'Count as spending':''],
  ...Object.entries(ASK).map(([id,a])=>{const held=finStored(id);return ['ask-'+id,a.title,held?held.length?held.join(', '):a.empty:'Not answered']})]
 finSetRows.className='host';finSetRows.replaceChildren(el('h3','Figures and rules'),...rows.filter(([key])=>fin.openers.has(key)).map(([key,name,line])=>setRow(name,line,'Change',()=>finOpen(key),'Change: '+name)))
}
const dollars=v=>v==null?'Not known':usd(Math.round(v*100)),dayText=d=>/^\d{4}-\d\d-\d\d$/.test(d)?new Date(+d.slice(0,4),d.slice(5,7)-1,+d.slice(8)).toLocaleDateString('en-US',{year:'numeric',month:'short',day:'numeric'}):'no date'
const monthText=(m,month='long')=>new Date(+m.slice(0,4),m.slice(5)-1,1).toLocaleDateString('en-US',{year:'numeric',month}),daysOld=d=>Math.round((Date.parse(today())-Date.parse(d))/864e5),oldText=d=>{const n=daysOld(d);return n===0?'today':n<0?'dated in the future':many(n,'day')+' old'}
const localDay=t=>{const d=new Date(t);return isNaN(d)?'':d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0')}
const KIND={income:'Income',reimbursable:'Work expense',reimbursement_received:'Work repayment',debt_payment:'Card or loan payment',transfer:'Transfer',unresolved_credit:'Unclassified card credit',ignore:'Ignored'}
async function loadFin(){
 const current=session,mine=++fin.asked,old=()=>current!==session||mine!==fin.asked,drawn=fin.keep&&fin.data?.records
 if(!fin.data)finBox.replaceChildren(el('p','Loading your finance records…'))
 let d
 try{d=await api('ledger/screen',undefined,false,60)}
 catch(e){if(old())return;fin.lost=e.message;if(fin.data)fin.note.textContent='Atlas could not be read again. This was read at '+fin.read+'. '+e.message
  else finBox.replaceChildren(el('p','Your finance records could not be read. '+e.message),action('Try again',loadFin));return}
 if(old())return
 fin.lost='';fin.read=new Date().toLocaleString()
 // The same records again leave the page alone, with what was typed in the search.
 if(fin.data&&fin.day===today()&&['records','settings','imported'].every(k=>fin.data[k]===d[k])&&JSON.stringify([fin.data.edit,fin.data.balances])===JSON.stringify([d.edit,d.balances])){if(fin.note)fin.note.textContent='';return}
 fin.data=d;daily.money=null   // Today works the day the cash runs out from the same records
 if(d.records&&!drawn){finBox.replaceChildren(el('p','Working out the figures…'));await new Promise(r=>setTimeout(r,30));if(old())return}
 drawFin(!finBox.querySelector?.('.host'));drawFinTabs();showTag()
}
// One reading of the records for Finance and Today, so that they are worked out once (SPEED-04). Held while the records, the
// settings and the day are the same, and for ten minutes, because how old the last update is counts by the hour.
function finRead(d){
 const k=fin.reading,day=today()
 if(k&&k.records===d.records&&k.settings===d.settings&&k.day===day&&Date.now()-k.at<6e5)return k
 const files=JSON.parse(d.records),given=d.settings?JSON.parse(d.settings):null,now=new Date();let own=given,f,refused=''
 const read=()=>{FinanceFigures.parts.hold(files,own,{now});return FinanceFigures.figures(files,own,{now})}
 try{f=read()}catch(e){if(!own)throw e;refused=e.message;own=null;f=read()}
 return fin.reading={records:d.records,settings:d.settings,day,at:Date.now(),files,given,own,now,f,refused}
}
function forgetFin(){fin.asked++;FinanceFigures.parts.forget();finBox.replaceChildren();finTabs.replaceChildren();finSet.replaceChildren();finSetRows.replaceChildren();Object.assign(fin,{shown:false,view:'Overview',data:null,files:null,work:null,lost:'',day:'',read:'',note:null,copy:null,fields:null,keep:false,form:null,shut:null,said:'',busy:false,rows:0,told:null,redraw:null,span:30,at:null,bars:30,barAt:null,extra:'',income:'',ticks:{},reading:null,rest:null});fin.folds.clear();fin.openers.clear();forgetBank()}
// Coming back to it: newer records come in, and what is typed in the search stays.
function againFin(){fin.keep=true;loadBank();return loadFin()}
// Ages count from today, so an open page is worked out again on a new day.
function finDay(){drawBank();if(!document.hidden&&fin.shown&&fin.data?.records&&fin.day&&fin.day!==today())drawFin()}
setInterval(finDay,60000);document.addEventListener('visibilitychange',finDay)
// A bank's text can hold marks that turn the reading direction. Each piece keeps that to itself, and a sentence with a name in it goes without them.
const flat=t=>String(t).replace(/[\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069]/g,'')
function finItem(name,value,pieces,...lines){
 const box=item(name,value),p=el('p','');pieces.filter(Boolean).forEach((t,i)=>p.append(...(i?[' · ']:[]),el('bdi',t)));box.append(p,...lines.filter(Boolean).map(t=>el('p',t)))
 return box
}
function finList(title,lines){const box=el('details',''),list=el('ul','');list.append(...lines.map(t=>el('li',flat(t))));box.append(el('summary',title),list);return box}
// Why a figure is not known, or what could make it wrong. It always stands beside the figure.
function finWhy(...parts){
 const unknown=[...new Set(parts.flatMap(p=>p.unknown))],names=unknown.filter(finSettingName),why=[...new Set(unknown.filter(t=>!finSettingName(t)).map(finPlain))],doubts=[...new Set(parts.flatMap(p=>p.unknown.length?[]:p.doubts).map(finPlain))]
 return [...why.map(t=>el('p','Not known: '+flat(t))),...finMissing(names),
  ...(doubts.length?[finList(many(doubts.length,'thing')+' could make this wrong',doubts)]:unknown.length?[]:[el('p','No gaps were found in the records behind this.')])]
}
// Cash less cards, day by day (ORB-13). Only days that Atlas kept are drawn, and a line never crosses a day that is missing.
const SPAN=[7,30,90]
function finHistory(f){
 const box=el('div',''),title=el('h3','Cash less cards'),pick=el('div',''),body=el('div','');box.className='host balance';pick.className='spans';pick.role='group';pick.ariaLabel='How many days'
 const head=el('div','');head.className='row';head.append(title,pick)
 pick.append(...SPAN.map(n=>{const b=el('button',n+' days');b.type='button';b.onclick=()=>{fin.span=n;fin.at=null;draw()};return b}))
 const draw=()=>{for(const [i,b] of [...pick.children].entries())b.ariaPressed=String(SPAN[i]===fin.span);body.replaceChildren(...finDays(fin.data.balances||[],fin.span,AtlasHistory.newest(fin.data.balances||[],fin.day),[...finSilent(f.accounts.value),...finOld(f.accounts.value)]))}
 draw();box.append(head,body);return box
}
// An account the bank did not answer for last time. Its old balance is in the newest day.
function finSilent(a){
 const held=fin.files["finance-data"]?.accounts||{},out=a?[...a.rows.cash,...a.rows.card].filter(r=>held[r.id]?.syncMissing):[];if(!out.length)return []
 const p=el('p','The bank did not answer for '+out.map(a=>flat(a.name||'an account')).join(', ')+' last time, so an older balance is counted.');p.style.color='var(--warn)';p.style.overflowWrap='anywhere';return [p]
}
function finDays(kept,span,now,old){
 const h=AtlasHistory.over(kept,span,now),of=c=>usd(c),between=g=>g.days===1?dayText(g.from):dayText(g.from)+' to '+dayText(g.to)
 const source='Each day keeps the last balance read from the bank, or typed by you for an account that the bank does not send. An account the bank did not answer for counts at its last known balance. Older days can come from the copy of the older app. Loans are not in it.'
 if(!h.latest)return [el('p',kept.length?'No balance was kept in these '+span+' days. The last one is from '+dayText(kept.at(-1)[0])+'.':'No daily balance is kept yet. The next bank update keeps the first.'),el('p',source)]
 const big=el('strong',of(h.latest.cents)),age=daysOld(h.latest.day);big.className='big'
 const moved=h.change===null?'Only one day is kept in this time, so no change is known':(h.change<0?'Down ':h.change>0?'Up ':'No change, ')+(h.change?of(Math.abs(h.change))+' ':'')+'from '+dayText(h.opening.day)+' to '+dayText(h.latest.day)
 const W=600,H=150,lo=h.low.cents,hi=h.high.cents,room=Math.max(100,(hi-lo)*.08),bottom=lo-room,top=hi+room,x=i=>W*i/(span-1),y=c=>H-H*(c-bottom)/(top-bottom),round=n=>n.toFixed(1)
 const label='Cash less cards on '+span+' days up to '+dayText(now)+'. '+many(h.missing,'day')+' without a balance'+(h.waiting?', and none yet today':'')+'. Arrow keys read each day.'
 const plot=drawing('svg',{viewBox:'0 0 '+W+' '+H,preserveAspectRatio:'none',role:'slider',tabindex:'0','aria-label':label,'aria-valuemin':1,'aria-valuemax':span}),cursor=drawing('line',{class:'loc-cursor',y1:0,y2:H,x1:0,x2:0})
 plot.append(...[lo,hi].map(c=>drawing('line',{class:'loc-grid',x1:0,x2:W,y1:round(y(c)),y2:round(y(c))})))
 for(const run of h.runs){
  const pts=run.map(i=>round(x(i))+' '+round(y(h.days[i].cents)))
  if(run.length>1)plot.append(drawing('path',{class:'loc-wash',d:'M'+round(x(run[0]))+' '+H+'L'+pts.join('L')+'L'+round(x(run.at(-1)))+' '+H+'Z'}))
  // One day between two gaps is a point. A line of no length with round ends draws it at any width.
  plot.append(drawing('path',{class:'loc-line'+(run.length>1?'':' alone'),d:'M'+pts.join('L')+(run.length>1?'':'h0')}))
 }
 plot.append(cursor)
 const read=el('p','');read.className='reading'
 const last=h.days.findIndex(d=>d.day===h.latest.day),at=()=>{const i=h.days.findIndex(d=>d.day===fin.at);return i<0?last:i}
 const show=i=>{const at=Math.max(0,Math.min(span-1,i)),d=h.days[at],said=dayText(d.day)+' · '+(d.cents!==null?of(d.cents):h.waiting&&at===span-1?'no balance yet':'no balance was kept');fin.at=at===last?null:d.day;read.textContent=said;cursor.setAttribute('x1',round(x(at)));cursor.setAttribute('x2',round(x(at)));plot.setAttribute('aria-valuenow',at+1);plot.setAttribute('aria-valuetext',said)}
 show(at())
 plot.onpointermove=plot.onpointerdown=e=>{const b=plot.getBoundingClientRect();show(Math.round((span-1)*(e.clientX-b.left)/b.width))}
 plot.onkeydown=e=>{const now=at(),to={ArrowLeft:now-1,ArrowDown:now-1,ArrowRight:now+1,ArrowUp:now+1,PageDown:now-7,PageUp:now+7,Home:0,End:span-1}[e.key];if(to!==undefined){e.preventDefault();show(to)}}
 const frame=el('div',''),ends=el('div','');frame.className='loc';frame.append(plot);ends.className='row';ends.append(el('small',dayText(h.days[0].day)),el('small',dayText(now)))
 const day=d=>of(d.cents)+' on '+dayText(d.day)
 return [big,el('p',moved+'.'),...old,...(age>1?[el('p','The latest balance is '+many(age,'day')+' old.')]:[]),frame,ends,read,facts([['Opening',day(h.opening)],['Lowest',day(h.low)],['Highest',day(h.high)]]),
  el('p',h.missing?many(h.missing,'day')+' of '+span+' without a balance: '+(h.gaps.length>3?h.gaps.length+' gaps, listed below':h.gaps.map(between).join(', '))+'.':h.waiting?'Every day before today has a balance.':'Every day has a balance.'),...(h.waiting?[el('p','Today has none yet.')]:[]),el('p',source),
  finFold('Balance day by day',...[...h.days].reverse().map(d=>item(dayText(d.day),d.cents!==null?of(d.cents):h.waiting&&d.day===now?'none yet':'no balance')))]
}
function finCard(title,...nodes){const box=el('div','');box.className='host';box.append(el('h3',title),...nodes);return box}
// Every control on the cards by its card and its name, so that a redraw can give the keyboard back to the same one. The number of doubts can change.
function finSpots(){
 const seen={},spots=new Map()
 for(const n of finBox.querySelectorAll?.('.host button,.host summary,.host svg,.host .extra input')||[]){
  const name=n.closest('.host').querySelector('h3')?.textContent+'|'+n.tagName+'|'+(n.tagName==='SUMMARY'?n.textContent.replace(/\d+ things? could/,'could'):n.tagName==='svg'?'':n.ariaLabel||n.textContent)
  seen[name]=(seen[name]||0)+1;spots.set(n,name+'|'+seen[name])
 }
 return spots
}
function drawFin(staged){
 fin.rest=null
 const d=fin.data;fin.day=today();fin.note=el('p','');fin.note.role='status'
 // After a sync the search keeps what was typed, the month and the keyboard.
 const was=fin.keep&&fin.fields,typed=was&&was.map(n=>n.value),held=was?was.indexOf(document.activeElement):-1,at=finSpots().get(document.activeElement)
 fin.keep=false;fin.fields=null;fin.shut=null;fin.openers.clear()
 if(!d.records){const none=el('p','');fin.copy=[none];finCopy();finBox.replaceChildren(none,...(d.settings?[]:[el('p','Your private settings are not in Atlas either. This page cannot add them yet.')]));return}
 let f,refused='',work
 try{
  const r=finRead(d);({f,refused}=r)
  fin.files=r.files;fin.work=work={own:r.own,now:r.now}   // the same three for every part, so that what one has read serves the next
 }catch(e){finBox.replaceChildren(fin.note,el('p','The records are here, but the figures could not be worked out. '+finPlain(e.message)));return}
 // From the records themselves, which hold the same days: f.transactions classifies every row, and the top cards do not wait for that.
 const data=fin.files['finance-data'],newest=Object.values(data.transactions).reduce((m,r)=>r.status==='posted'&&/^\d{4}-\d\d-\d\d$/.test(r.date)&&r.date<=f.today&&r.date>m?r.date:m,''),synced=data.lastSync?localDay(data.lastSync):''
 const top=el('div',''),big=el('strong',newest?'Records up to '+dayText(newest)+' · '+(newest===f.today?'today':oldText(newest)):'No posted transactions in this copy');top.className='host';big.className='big'
 const copy=el('p',''),about=facts([['Brought into Atlas',d.imported?new Date(d.imported).toLocaleString():'not known'],['That app’s last bank update',synced?dayText(synced)+', '+oldText(synced):'not known'],['Newest transaction',newest?dayText(newest):'none']]);top.append(big,copy,about);fin.copy=[copy,about.children[1]?.children[0],true];finCopy()
 const rejected=refused?[el('p','Your private settings are not used, because one of them cannot be read. What needs them is not known.')]:[]
 try{work.end=FinanceEndDay.endDay(fin.files,work.own,{now:work.now})}
 catch{work.end={value:null,unknown:["The runway could not be worked out."]}}
 const plan=finPlan(f,newest,work),pace=finPace(f,newest,work),sources=finFold('Sources',top)
 finBox.replaceChildren(fin.note,finTold(),...rejected,finReview(newest,work),plan,sources,...pace.top)
 const rest=()=>{
  fin.rest=null
  try{
   const transactions=finRows(f);transactions.id='finance-transactions'
   finBox.append(...pace.month(),finHistory(f),finPair(finWorth(f),finSpending(f,newest)),...finLoans(newest,work),finSubs(newest,work),finPair(finAccounts(f,data),finAttention(f)),transactions)
  }catch(e){finBox.append(el('p','The other cards could not be drawn. '+finPlain(e.message)));return}      // the top cards alone must not pass for the page
  if(was&&fin.fields){fin.fields.forEach((n,i)=>n.value=typed[i]);if(typed.some(Boolean))fin.redraw();if(held>=0)fin.fields[held].focus({preventScroll:true})}
  if(at)[...finSpots()].find(([,key])=>key===at)?.[0].focus({preventScroll:true})
 }
 if(!staged||!globalThis.requestAnimationFrame)return rest()
 // The first time, the top cards are shown before the rest is worked out. What leads further down finishes it first.
 const later=fin.rest=()=>{
  const focused=finSet.contains?.(document.activeElement)&&document.activeElement.ariaLabel      // Settings is drawn again, and keeps the keyboard
  rest();drawFinTabs();showTag()
  if(focused)[...finSet.querySelectorAll('button')].find(b=>b.ariaLabel===focused)?.focus({preventScroll:true})
 },run=()=>{if(fin.rest===later)later()}
 requestAnimationFrame(()=>setTimeout(run));setTimeout(run,200)      // a hidden tab gets no frame
}
// The summary reads the same calculations as the detailed cards.
function finReview(newest,work){
 const {pace,plan,end}=work
 const day=work.paceReview?.day,first=work.paceReview?.first,month=pace?.runRate.value?.month,left=work.paceReview?.left.value
 const entered=fin.files['budget-settings']?.monthlySpendLimit
 const noLimit=entered==null||String(entered).trim()===''||FinanceFigures.parts.isAmount(entered)&&FinanceFigures.parts.toNumber(entered)===0
 const warning=end.value?end.value.distrust[0]:end.unknown.find(w=>w.includes(' '))      // a missing setting is only a name, which says nothing here
 const bills=plan?.bills.value,bill=bills?.due[0]
 const projected=bill&&bills.detected.some(b=>b.name===bill.name&&b.amount===bill.amount&&b.nextDate===bill.date)
 const knownDay=day&&newest===pace.today&&!day.waiting&&!day.before
 const spend=knownDay?dollars(day.spent):'Not known'
 const pending=day?.pending?' · '+dollars(day.pending)+' pending':''
 const period=month&&first<=month.to&&newest>=month.from?dollars(month.out)+(first>month.from?' so far':' out')+' · '+dayText(first>month.from?first:month.from)+' to '+dayText(month.to):'Not known'
 const limit=noLimit?'No limit':left?left.over?dollars(left.over)+' short':dollars(left.leftToday)+' left today':'Not known'
 const estimate=warning?'Runway unconfirmed':end.value?finPlanSpan(end.value):'Runway unavailable'
 const details=el('div',''),cash=el('p',estimate+(warning?' · '+endText(warning):''));cash.className='fin-confidence'
 const open=jobButton(warning?'Review cash inputs':'View runway',()=>{finRunwayTarget();finJump('#finance-runway')})
 const rows=jobButton('Transactions',()=>finJump('#finance-transactions'))
 details.className='acts';details.append(open,rows)
 const confirmedBills=!!plan?.bills.value&&!!newest&&daysOld(newest)<=FinanceFigures.parts.RECORDS_OLD_DAYS
 const firstBill=!confirmedBills?'Not known':bill?flat(bill.name)+' · '+dayText(bill.date)+' · '+dollars(bill.amount)+(projected?' · projected':''):'None found due'
 const age=el('small',newest?'Records through '+dayText(newest)+' · '+oldText(newest):'No posted records')
 return finCard('Daily review',cash,age,facts([['Today’s spending',spend+pending],['Run rate',period],['Budget',limit],['Next bill',firstBill]]),details)
}
function finJump(selector){
 fin.rest?.()
 const section=finBox.querySelector(selector),title=section?.querySelector('h3')
 if(!title)return null
 title.tabIndex=-1;title.focus({preventScroll:true});section.scrollIntoView({block:'start'});return title
}
function finRunwayTarget(){
 const title=finBox.querySelector('#finance-runway h3')
 if(title){
  title.tabIndex=-1
  const warnings=fin.work?.end?.value?.distrust||[]
  if(warnings.some(w=>/income|commitment|fixed cost/i.test(w))){
   const income=[...title.parentElement.querySelectorAll('summary')].find(n=>n.textContent==='Monthly income and commitments')
   if(income)income.parentElement.open=true
  }
 }
 return title
}
// What the owner changes (FIN-07). Each form is where the thing is shown. One is open at a time, and fin.form keeps what was typed in it,
// so that a redraw loses neither. Atlas stores every change the way the older app does, and can undo it.
const EDITED={transaction:'a transaction',rule:'a rule',budget:'the budget',income:'the monthly income',commitment:'a commitment',bill:'a bill',dismiss:'what counts as a bill',account:'an account',answer:'a card or bill answer',loan:'a loan',travel:'how hotels and flights count',balance:'a balance',retirement:'the retirement balance',checked:'that income and fixed costs are right'}
const COUNTS=[['expense','Spending'],['income','Income'],['reimbursable','Work expense, not spending'],['reimbursement_received','Work repayment'],['debt_payment','Card or loan payment, not spending'],['transfer','Transfer, not spending'],['unresolved_credit','Unclassified card credit'],['ignore','Ignore it']]
function finIncome(value){
 if(value==null||String(value).trim()==='')return null
 const parts=FinanceFigures.parts,amount=parts.toNumber(value)
 return String(value).replace(/[$,\s]/g,'')&&parts.isAmount(value)&&amount>=0?amount:undefined
}
const finIncomeLabel=amount=>amount===null?'Not set':amount===undefined?'Check income':dollars(amount)
const finValue=v=>Number(String(v??'').replace(/[$,\s]/g,''))||0,finShown=v=>finValue(v)?finValue(v).toFixed(2):''
const finOwn=name=>fin.files?.['analysis-settings']?.[name]
function finButton(text,label,press){const b=el('button',text);b.type='button';if(label)b.ariaLabel=label;b.onclick=press;return b}
function finFold(title,...nodes){const d=el('details','');d.append(el('summary',title),...nodes);d.open=fin.folds.has(title);d.ontoggle=()=>{d.open?fin.folds.add(title):fin.folds.delete(title)};return d}
function finEdit(key,text,label,build){
 const box=el('div',''),opener=finButton(text,label,()=>{const mine=fin.form?.key===key;fin.shut?.();if(mine)return opener.focus();fin.form={key,draft:{}};open(true)})
 const shut=()=>{fin.form=fin.shut=null;opener.ariaExpanded='false';box.replaceChildren(opener)}
 const open=byHand=>{
  const form=el('form',''),fields=el('div',''),said=el('p',''),save=el('button','Save'),draft=fin.form.draft,first=[]
  // A label and its field. What was typed stands over what Atlas holds.
  const field=(name,title,value,options,type='text')=>{
   const l=el('label',title),n=el(options?'select':'input','')
   if(options){n.ariaLabel=title;n.append(...options.map(([v,t])=>option(v,t)))}else{n.type=type;n.autocomplete='off';n.spellcheck=false}
   n.className='field';n.value=draft[name]??value??'';n.oninput=n.onchange=()=>{draft[name]=n.value;said.textContent=''};l.append(n);fields.append(l);first.push(n);return n
  }
  const send=(change,done)=>finSend('change',{change:JSON.stringify(change)},done,key,said)
  const {read,after=[],more=[]}=build({field,fields,draft,send})
  form.className='edit';form.noValidate=true;form.ariaLabel=label||text;fields.className='fields';said.role='status';save.type='submit';save.className='primary'
  form.onsubmit=e=>{e?.preventDefault?.();let given;try{given=read()}catch(x){said.textContent=x.message;return}send(...given)}
  form.onkeydown=e=>{if(e.key==='Escape'){e.preventDefault();shut();opener.focus()}}
  form.append(fields,...after,said,save,finButton('Cancel','',()=>{shut();opener.focus()}),...more.map(([name,change,done])=>finButton(name,'',()=>send(change,done))))
  box.replaceChildren(opener,form);opener.ariaExpanded='true';fin.shut=shut
  if(byHand)first[0]?.focus()
 }
 fin.openers.set(key,opener);box.append(opener);opener.ariaExpanded='false'
 if(fin.form?.key===key)open(false)
 return box
}
// One change at a time. The same press again after a lost answer sends the same request, so it counts once.
async function finSend(path,body,done,key,said){
 if(fin.busy)return
 const current=session;fin.busy=true;said.textContent='Saving…'
 try{
  const r=await api('ledger/edit/'+path,{version:fin.data.edit?.version,...body})
  if(current!==session)return
  daily.money=null;fin.form=fin.shut=null;fin.said=r.changed===0?'Nothing was changed. Atlas already holds this.':done
  await finAgain(key)
 }catch(e){
  if(current!==session)return
  if(e.status!==409){said.textContent=e.message;return}
  fin.said=e.message+'. This now shows what Atlas holds. What you typed is still there: press again if you still want it.'
  said.textContent=fin.said;await finAgain(key)
 }finally{if(current===session)fin.busy=false}
}
// Read again, and leave the person where they were.
async function finAgain(key){
 const current=session,top=fin.openers.get(key)?.getBoundingClientRect?.().top
 fin.keep=true;fin.day='';await loadFin()
 if(current!==session)return
 const to=fin.openers.get(key)
 if(to?.isConnected&&to.offsetParent){to.focus({preventScroll:true});if(top!=null)scrollBy(0,to.getBoundingClientRect().top-top)}else fin.told?.focus()
}
// What became of the last press, and the way back.
function finTold(){
 const box=el('div',''),said=el('p',fin.said),last=fin.data.edit?.undo;said.role='status';box.tabIndex=-1;box.className=fin.said?'told':'turn';fin.told=box
 if(last){
  const b=finButton('Undo',"Undo the last change, to "+EDITED[last.what],()=>finSend('undo',{},'Undone. It is as it was before.','undo',said))
  fin.openers.set('undo',b);box.append(...(fin.said?[said]:[el('p','Last change: '+EDITED[last.what]+', '+ago(last.at)+'.')]),b)
 }else box.append(said)
 return box
}
function finCents(n,title){
 const v=String(n.value??'').replace(/[$,\s]/g,'')
 if(!v)return 0
 if(!/^(\d{1,8}(\.\d{0,2})?|\.\d{1,2})$/.test(v)){n.focus();throw Error(title+': enter an amount such as 12.50.')}
 return Math.round(Number(v)*100)
}
function finWhole(n,title,low,high){
 const v=String(n.value??'').trim()
 if(!v)return null
 if(!/^\d{1,2}$/.test(v)||+v<low||+v>high){n.focus();throw Error(title+': enter a number from '+low+' to '+high+'.')}
 return +v
}
function finNeed(n,title){const v=n.value.trim();if(!v){n.focus();throw Error(title+' is empty.')}return v}
function finRowForm(f,r){
 const id=r.id,cat=finOwn('expenseCategoryOverrides')?.[id]??'',kind=finOwn('overrides')?.[id]??'',name='“'+clipped(flat(r.text||'No name'))+'”'
 return finEdit('t'+id,'Change','Change '+flat(r.text||'No name')+', '+dayText(r.date),({field,fields,draft,send})=>{
  const category=field('category','Category',cat,[['','Automatic'],...Object.entries(f.labels)]),counts=field('kind','Counts as',kind,[['','Automatic'],...COUNTS])
  const l=el('label',''),every=el('input',''),hint=el('p','');l.className='tick';every.type='checkbox';every.checked=draft.every??false;l.append(every,'Also every row with this text');fields.append(l)
  const match=field('match','Text to match',String(r.text||'').trim().split(/\s+/).join(' ').slice(0,120).trim()),box=match.parentNode,parts=FinanceFigures.parts,typed=match.oninput
  const looks=()=>{const text=parts.normalizeText(match.value);if(box)box.hidden=!every.checked;hint.textContent=every.checked?many(Object.values(fin.files['finance-data'].transactions).filter(t=>parts.transactionText(t).includes(text)).length,'row holds','rows hold')+' this text. A row you changed by itself keeps its own choice.':'Your category also counts for other purchases of the same merchant that have none of their own.'}
  every.onchange=()=>{draft.every=every.checked;looks()};match.oninput=e=>{typed(e);looks()};looks();match.maxLength=120
  const paired=(Array.isArray(finOwn('transferPairs'))?finOwn('transferPairs'):[]).some(p=>p?.decision==='confirmed'&&(p.outId===id||p.inId===id)),stays='This row is half of a confirmed transfer pair, so it stays a transfer.'
  return {after:[hint],more:cat||kind?[['Back to automatic',{op:'row',id,category:'',kind:''},name+' is automatic again.']]:[],read(){
   const change={op:'row',id}
   if(every.checked){
    const text=match.value.trim().split(/\s+/).join(' ')
    if(text.length<3){match.focus();throw Error('Text to match needs at least 3 characters.')}
    if(!category.value&&!counts.value)throw Error('Choose a category or what it counts as first.')
    return [{...change,every:text,...(category.value?{category:category.value}:{}),...(counts.value?{kind:counts.value}:{})},'Saved as a rule for “'+clipped(text)+'”. You can remove it under Your rules.'+(paired&&counts.value?' '+stays:'')]
   }
   if(category.value!==cat)change.category=category.value
   if(counts.value!==kind&&!paired)change.kind=counts.value
   if(!('category' in change||'kind' in change))throw Error(paired&&counts.value!==kind?stays:'Nothing is changed yet.')
   return [change,'Saved. '+name+' was changed.'+(paired&&counts.value!==kind?' '+stays:'')]
  }}
 })
}
function finRules(f){
 const rows=[['expenseCategoryRules',r=>f.labels[r]||r],['rules',r=>COUNTS.find(c=>c[0]===r)?.[1]||r]].flatMap(([list,say])=>(Array.isArray(finOwn(list))?finOwn(list):[]).map((r,at)=>({list,at,match:flat(r?.match??''),to:say(r?.classification)})))
 if(!rows.length)return []
 const said=el('p','');said.role='status'
 return [finFold('Your rules',...rows.map(r=>{const box=item(r.match,r.to);box.append(finButton('Remove','Remove the rule for '+r.match+', '+r.to,()=>finSend('change',{change:JSON.stringify({op:'unrule',list:r.list,at:r.at})},'The rule for “'+clipped(r.match)+'” was removed.','rules',said)));return box}),said)]
}
function finBudgetForm(f){
 const own=fin.files['budget-settings']||{},limits=own.categoryBudgets||{}
 return finEdit('budget','Set the limits','',({field})=>{
  const limit=field('limit','Monthly limit, $',finShown(own.monthlySpendLimit)),each=Object.entries(f.labels).map(([id,title])=>[id,title,field('c:'+id,title+', $',finShown(limits[id]))])
  limit.inputMode='decimal';for(const [,,n] of each)n.inputMode='decimal'
  return {after:[el('p','An empty box is no limit.')],read:()=>[{op:'budget',limit:finCents(limit,'Monthly limit'),categories:Object.fromEntries(each.map(([id,title,n])=>[id,finCents(n,title)]))},'Saved. The limits were changed.']}
 })
}
function finDueForm(key,text,label,op,at,was){
 const commitment=op==='commitment',what=commitment?'commitment':'bill'
 return finEdit(key,text,label,({field})=>{
  const name=field('name','Name',was?.name),amount=field('amount','Amount, $',finShown(was?.amount)),day=field('dueDay','Due day of the month',was?.dueDay||'')
  name.maxLength=80;amount.inputMode='decimal';day.inputMode='numeric'
  let more={}
  if(commitment){
   const every=field('everyMonths','Every how many months',was?.everyMonths||1),match=field('match','Text on the bank charge',was?.match),type=field('kind','Type',was?.kind||'bill',[['bill','Bill'],['housing','Housing'],['loan','Loan'],['subscription','Subscription']])
   const from=field('nextDate','Counts from (optional)',String(was?.nextDate||'').slice(0,10),null,'date'),decision=field('decision','Cancellation',was?.decision||'keep',[['keep','None'],['cancel','Planned'],['cancelled','Cancelled']]),when=field('cancelledOn','Cancelled on',String(was?.cancelledOn||'').slice(0,10),null,'date')
   every.inputMode='numeric';match.maxLength=120
   const shows=()=>{if(when.parentNode)when.parentNode.hidden=decision.value!=='cancelled'},typed=decision.onchange;decision.onchange=e=>{typed(e);shows()};shows()
   more={everyMonths:()=>finWhole(every,'Every how many months',1,24)??1,match:()=>match.value.trim(),kind:()=>type.value,nextDate:()=>from.value,decision:()=>decision.value,cancelledOn:()=>decision.value!=='cancelled'?'':finNeed(when,'Cancelled on')}
  }
  return {after:commitment?[el('p','The text finds its charges. A cancelled one stops counting at once.')]:[],more:was?[['Remove',{op,at,item:null},'The '+what+' was removed.']]:[],read(){
   const item={name:finNeed(name,'Name'),cents:finCents(amount,'Amount'),dueDay:finWhole(day,'Due day of the month',1,31),...Object.fromEntries(Object.entries(more).map(([k,read])=>[k,read()]))}
   if(!item.cents){amount.focus();throw Error('Amount has to be more than 0.')}
   return [{op,...(at===null?{}:{at}),item},'Saved. “'+clipped(item.name)+'” was '+(was?'changed.':'added.')]
  }}
 })
}
function finCommitments(){
 const runway=finOwn('runway')||{},items=Array.isArray(runway.items)?runway.items:[]
 const amount=finIncome(runway.monthlyIncome),income=item('Monthly income',finIncomeLabel(amount))
 income.append(finEdit('income','Change','Change income',({field})=>{
  const n=field('income','Monthly income, $',amount?.toFixed(2)??'')
  n.inputMode='decimal'
  const hint=el('p',amount===undefined?'The saved income could not be read. Enter an amount or 0 for no income.':'Enter 0 for no income.')
  return {after:[hint],read:()=>{
   if(!n.value.replace(/[$,\s]/g,'')){n.focus();throw Error('Enter 0 for no income, or enter a monthly amount.')}
   return [{op:'income',cents:finCents(n,'Monthly income')},'Saved. The monthly income was changed.']
  }}
 }))
 return [finChecked(runway.checkedOn),finFold('Monthly income and commitments',income,...items.map((c,at)=>{
  const every=+c?.everyMonths||1,box=finItem(flat(c?.name??''),dollars(finValue(c?.amount)),[c?.dueDay&&'due day '+c.dueDay,every>1&&'every '+every+' months',c?.nextDate&&'from '+dayText(c.nextDate),c?.decision==='cancel'&&'cancellation planned',c?.decision==='cancelled'&&'cancelled '+dayText(c.cancelledOn)])
  box.append(finDueForm('c'+at+'|'+(c?.id??c?.name),'Change','Change '+flat(c?.name??''),'commitment',at,c));return box
 }),finDueForm('c+','Add a commitment','','commitment',null,null))]
}
// The owner says that what the day the cash ends stands on is right. Today asks for it again after a month (FIN-17).
function finChecked(on){
 const box=el('div',''),said=el('p',''),day=today(),known=FinanceFigures.parts.isRealDay(String(on||''));said.role='status'
 const b=finButton('Income and commitments are right','',()=>finSend('change',{change:JSON.stringify({op:'checked',day})},'Saved. Today counts on them for '+FinanceEndDay.parts.CHECKED_DAYS+' days.','checked',said));fin.openers.set('checked',b)
 box.append(el('p',known?'You said on '+dayText(on)+' that your monthly income and commitments are right.':'Look through your monthly income and commitments below. Then say that they are right, so that Today can count on the day.'),...(on===day?[]:[b]),said);return box
}
function finBills(v){
 const own=Array.isArray(finOwn('manualBills'))?finOwn('manualBills'):[],gone=Array.isArray(finOwn('dismissedBills'))?finOwn('dismissedBills'):[],said=el('p','');said.role='status'
 const press=(name,label,change,done)=>finButton(name,label,()=>finSend('change',{change:JSON.stringify(change)},done,'bills',said))
 const found=[...(v?.detected||[]).map(b=>[b,'comes again, last on ']),...(v?.suggestions||[]).map(b=>[b,'looks like a bill, seen on '])].map(([b,how])=>{const name=flat(b.name),box=finItem(name,dollars(b.amount),[how+dayText(b.lastDate)]);box.append(press('Not a bill','Not a bill: '+name,{op:'dismiss',key:b.key},'“'+clipped(name)+'” is not listed as a bill now.'));return box})
 const mine=own.map((b,at)=>{const name=flat(b?.name??''),box=finItem(name,dollars(finValue(b?.amount)),['entered by you',b?.dueDay?'due day '+b.dueDay:'no due day']);box.append(finDueForm('b'+at+'|'+(b?.id??b?.name),'Change','Change the bill '+name,'bill',at,b));return box})
 const back=gone.map(key=>{const box=item(flat(key),'not a bill');box.append(press('Bring back','Bring back '+flat(key),{op:'restore',key},'“'+clipped(flat(key))+'” can be listed as a bill again.'));return box})
 const all=finFold('All bills',...mine,...found,...(back.length?[el('h4','You said these are not bills'),...back]:[]),said)
 fin.openers.set('bills',all.children?.[0]||all)
 return [finDueForm('b+','Add a bill','','bill',null,null),all]
}
function finTypeForm(data,id,name,subtype,waiting){
 const was=finOwn('accountTypeOverrides')?.[id]??(['checking','savings','credit_card'].includes(subtype)?subtype:''),titles={checking:'Checking',savings:'Savings',credit_card:'Credit card',...(waiting?{}:{ignore:'Leave it out of cash and cards'})}
 return finEdit('a'+id,'Change','Change the account '+name,({field})=>{
  const type=field('type','Account type',was,[...(was?[]:[['','Choose a type']]),...Object.entries(titles)])
  return {after:waiting?[]:[el('p','Its transactions stay, and still count as spending. While it is left out, new transactions are not brought in.')],read(){
   if(!type.value)throw Error('Choose a type first.')
   return [{op:'account',id,type:type.value},'Saved. “'+clipped(name)+'” '+(type.value==='ignore'?'is left out of cash and cards.':'is a '+titles[type.value].toLowerCase()+' account now.')+(waiting?' It shows after the next sync.':'')]
  }}
 })
}
// An amount and the day it was true (FIN-16). A new amount is of today unless the owner says otherwise.
function finBalanceForm(key,text,label,{title,was,asOf,below,hint,change,done}){
 const parts=FinanceFigures.parts,today=parts.localIsoDate(new Date())
 return finEdit(key,text,label,({field,draft})=>{
  const n=field('balance',title,was),day=field('asOf','Day of this balance',String(asOf||(was?'':today)).slice(0,10),null,'date'),typed=n.oninput;n.inputMode=below?'text':'decimal';day.max=today
  n.oninput=e=>{typed(e);if(draft.asOf===undefined&&day.value!==today)day.value=draft.asOf=today}
  return {after:[el('p',hint)],read(){
   const given=finNeed(n,'Balance'),minus=below&&/^[-\u2212]/.test(given),cents=finCents({value:minus?given.slice(1):given,focus:()=>n.focus()},'Balance')
   if(!/\d/.test(given)||cents>1e9){n.focus();throw Error(cents>1e9?'Balance: enter at most 10,000,000.':'Balance: enter an amount such as 12.50.')}
   if(!parts.isRealDay(finNeed(day,'Day of this balance'))||day.value>today){day.focus();throw Error('Day of this balance: enter a day that is not in the future.')}
   return [{...change,cents:minus?0-cents:cents,asOf:day.value},'Saved. '+done]
  }}
 })
}
const finMoney=v=>FinanceFigures.parts.isAmount(v)?FinanceFigures.parts.toNumber(v).toFixed(2):''
// Only for an account that statements filled. The bank's next sync would take back a balance typed for one it feeds.
function finTyped(a,name){
 const card=a.subtype==='credit_card',held=finMoney(a.ledger),credit=card&&Number(held)>0
 return finBalanceForm('v'+a.id,'Change the balance','Change the balance of '+name,{title:card?'Owed, $':'Balance, $',was:credit?'':card?held.replace('-',''):held,asOf:a.balanceDate||a.balanceAt,below:!card,change:{op:'balance',id:a.id},done:'The balance of “'+clipped(name)+'” was changed.',
  hint:(credit?'This card holds a credit of '+dollars(Number(held))+', which Atlas counts as owed. Type 0 if nothing is owed. ':'')+'The bank does not send this balance, so it stays as you type it until you change it again.'})
}
function finRetirement(){
 const own={...fin.work.own?.profile,...finOwn('profile')},each=String(own.employerMatch||'').trim()?finValue(own.retirementPerPaycheck):0,has=!!own.retirementAsOf||!!finValue(own.retirementBalance)
 return finBalanceForm('retirement',has?'Change the retirement balance':'Add a retirement balance','',{title:'Retirement balance, $',was:has?finMoney(own.retirementBalance):'',asOf:own.retirementAsOf,change:{op:'retirement'},done:'The retirement balance was '+(has?'changed.':'added.'),
  hint:each?'Atlas adds '+dollars(each)+' for each paycheck after that day.':'Nothing is added for the paychecks after that day, because the private settings lack an amount for each or the text that finds them.'})
}
// What is said about where the records come from follows the bank connection.
function finCopy(){
 if(!fin.copy)return
 const [p,label,records]=fin.copy,fed=!!bank.data?.last_good
 p.textContent=records?(fed?'Atlas adds to these records from your bank.':'This is a copy of your older Finance app. It does not update by itself.')
  :'No finance records are in Atlas yet. '+(bank.data?'Connect your bank under Settings, or have a copy of your older Finance app brought in.':'They come from a copy of your older Finance app.')
 if(label)label.textContent=fed?'Last bank update':'That app’s last bank update'
}
// Bills, budget and how long the cash lasts (FIN-04). apps/finance/plan.js works them out here, on the page. Missed payments are listed
// under Needs attention, so here they are only counted.
function finPlan(f,newest,work){
 let p
 try{p=work.plan=FinancePlan.plan(fin.files,work.own,{now:work.now})}catch(e){return finCard('Bills, budget and cash',el('p','These could not be worked out. '+finPlain(e.message)))}
 const age=newest?'From records up to '+dayText(newest)+' · '+(newest===p.today?'today':oldText(newest))+'.':'No posted transactions are in this copy.',month=p.today.slice(0,7)
 // As for spending: a month the records do not reach is not a month with its whole limit left.
 const budget=newest.startsWith(month)?p.budget:{value:null,doubts:[],unknown:p.budget.unknown.length?p.budget.unknown:[newest&&newest<month?'The records end before '+monthText(month)+'.':'No posted transaction is in '+monthText(month)+'.']}
 // The runway's own warnings are things that could make it wrong, so they stand with its doubts, and first.
 const warned=(p.runway.value?.attention||[]).filter(a=>['charged_after_cancel','payment_not_seen','card_gap'].includes(a.kind)).map(a=>a.text),runway={...p.runway,doubts:[...warned,...p.runway.doubts]}
 // The runway, the bills due and what is left of the budget count from today. On old records the cash would seem to last longer and bills would drop off,
 // and a payment made since would still count as missed.
 const ended=!newest?'No posted transaction is in these records.':daysOld(newest)>FinanceFigures.parts.RECORDS_OLD_DAYS?'The records end on '+dayText(newest)+'.':''
 const current=part=>ended?{value:null,doubts:[],unknown:[ended,...part.unknown]}:part
 const box=el('div',''),asks=finAsks()
 const cash=finPlanCard('How long the cash lasts',{...current(runway),here:!!work.own},age,finPlanRunway,asks.waiting),due=finPlanCard('Bills due',current(p.bills),age,v=>finPlanBills(v,p.today)),spend=finPlanCard('Budget',budget.value?current(budget):budget,age,finPlanBudget)
 cash.id='finance-runway'
 const warnings=work.end?.value?.distrust
 if(warnings?.length){
  const note=el('p','Runway unconfirmed · '+endText(warnings[0]))
  const [head,...rest]=cash.children,others=warnings.length>1?[finFold(many(warnings.length-1,'more warning','more warnings'),...warnings.slice(1).map(w=>el('p',endText(w))))]:[]
  cash.replaceChildren(head,note,...others,...rest)
 }
  cash.append(...asks.answered,...finCommitments());due.append(...finBills(p.bills.value));spend.append(finBudgetForm(f))
 box.append(finPair(cash,due),
  finPair(spend,...(p.missed.value?.length?[ended?finPlanCard('Missed payments',current(p.missed),age):finPlanMissed(p.missed)]:[])))
 return box
}
// The headline first, then why it is not known or what could make it wrong, then how old the records are.
function finPlanCard(title,part,age,show,asks=[]){
 const [head,...rest]=part.value?show(part.value):[finPlanBig('Not known')]
 return finCard(title,head,...finPlanWhy(part),...asks,el('p',age),...rest)
}
function finPlanBig(text){const n=el('strong',text);n.className='big';return n}
function finPlanWhy(part,where='this card',lists='this card'){
 const names=part.unknown.filter(finSettingName),other=part.unknown.filter(t=>!finSettingName(t))
 // What would make it known. Each reason has its own way out, and the same one is said once.
 const newer='bring newer finance records into Atlas, from the bank or from the older app',limit='set it with Set the limits, on '+where,list='add or change it under Monthly income and commitments, on '+lists
 const way=t=>/^The records start/.test(t)?'bring in older finance records, or wait for a whole month':finSettingName(t)||finPlain(t)!==t?'':/monthly limit/.test(t)?limit:/commitments are entered|more than one merchant/.test(t)?list:newer
 const ways=[...new Set(part.unknown.map(way))].filter(Boolean)
 return [...finMissing(names,where==='this card'&&lists==='this card'&&part.here),
  ...(!names.length||other.length?finWhy({unknown:other,doubts:part.doubts}):[]),...(ways.length?[el('p','To know it: '+ways.join('; and ')+'.')]:[])]
}
// The day the cash ends and the months until then. The arithmetic looks 730 days ahead.
const finPlanSpan=s=>s.runsOutOn===null?'More than 24 months':s.daysLeft===0?'No cash is left':dayText(s.runsOutOn)+' · '+(s.daysLeft/30.4375).toFixed(1)+' months'
function finPlanRunway(v){
 const s=v.scenarios
 return [finPlanBig(finPlanSpan(s.asIs)),facts([['As it is',finPlanSpan(s.asIs)],['After planned cancellations',finPlanSpan(s.afterCuts)],['Bills and loans only',finPlanSpan(s.essentials)]]),
  el('p','Starts from '+dollars(v.freeCash)+' of cash less cards. Each month '+dollars(v.spending)+' goes out and '+dollars(v.monthlyIncome)+' comes in.'),finTryIncome(v)]
}
// What is typed here stays on the page, like the larger loan payment, and goes when the owner signs out (FIN-16).
function finTryIncome(v){
 const box=el('div',''),l=el('label','If this came in each month, $'),n=el('input',''),out=el('div','');box.className='extra';n.type='text';n.className='field';n.inputMode='decimal';n.autocomplete='off';n.spellcheck=false;n.maxLength=14;n.value=fin.income;out.role='status'
 const change=(a,b)=>{
  if(a.runsOutOn===b.runsOutOn)return 'no change'
  if(!a.runsOutOn)return 'instead of '+dayText(b.runsOutOn)
  if(!b.runsOutOn)return 'instead of more than 24 months'
  const days=a.daysLeft-b.daysLeft;return many(Math.abs(days),'day')+(days>0?' longer':' shorter')
 }
 const show=()=>{
  const typed=String(n.value??'').replace(/[$,\s]/g,'');fin.income=n.value
  if(!typed)return out.replaceChildren(el('p','Type a monthly income to see how long the cash would last with it.'))
  if(!/^(\d{1,7}(\.\d{0,2})?|\.\d{1,2})$/.test(typed))return out.replaceChildren(el('p','Enter an amount such as 2500.00, or 0.'))
  const s=FinancePlan.parts.runwayWith(v,Number(typed)),line=(name,key)=>item(name,finPlanSpan(s[key]),change(s[key],v.scenarios[key]))
  out.replaceChildren(el('p','With '+dollars(Number(typed))+' a month instead of '+dollars(v.monthlyIncome)+', from today on:'),line('As it is','asIs'),line('After planned cancellations','afterCuts'),line('Bills and loans only','essentials'))
 }
 const zero=jobButton('Try $0 income',()=>{n.value='0';show();n.focus()}),reset=jobButton('Reset',()=>{n.value='';show();n.focus()})
 n.oninput=show;l.append(n);box.append(el('h4','Another income'),l,jobRowOf(zero,reset),out,el('p','Only this page works it out. What you type is not kept or sent, and your saved income stays.'));show()
 return box
}
function finPlanBills(v,day){
 const total=v.due.reduce((sum,b)=>sum+Math.round(b.amount*100),0)/100,rest=el('details','')
 const rows=v.due.map(b=>{const n=Math.round((Date.parse(b.date)-Date.parse(day))/864e5);return item(flat(b.name),dollars(b.amount),dayText(b.date)+' · '+(n?'in '+many(n,'day'):'today'))})
 if(rows.length>8)rest.append(el('summary','Show '+(rows.length-8)+' more'),...rows.slice(8))
 return [finPlanBig(rows.length?dollars(total)+' due':'None found due'),el('p','Today and the next 14 days. All bills come to '+dollars(v.monthlyTotal)+' a month.'),...rows.slice(0,8),...(rows.length>8?[rest]:[])]
}
function finPlanBudget(v){
 const left=n=>n<0?dollars(-n)+' over':dollars(n)+' left',used=r=>r.spent/r.limit
 const rows=v.categoryRows.filter(r=>r.limit).sort((a,b)=>used(b)-used(a)||a.remaining-b.remaining)
 return [finPlanBig(left(v.monthlyRemaining)+' this month'),
  facts([['Free to spend this month',dollars(v.safeDiscretionaryThisMonth)],['Free to spend this week',dollars(v.safeDiscretionaryThisWeek)],['Monthly limit',dollars(v.monthlySpendLimit)],['Spent so far',dollars(v.spent)],
   ...(v.safetyBuffer?[['Safety buffer',dollars(v.safetyBuffer)]]:[])]),
  ...(v.remainingNeedsReserve?[el('p','Free to spend also holds back '+dollars(v.remainingNeedsReserve)+' for needs not paid yet.')]:[]),
  ...(rows.length?[el('h4','Categories with a limit, the fullest first'),...rows.map(r=>item(r.label,left(r.remaining),dollars(r.spent)+' of '+dollars(r.limit)+' spent'))]:[el('p','No category has a limit.')])]
}
function finPlanMissed(part){
 const n=part.value.length
 return finCard('Missed payments',finPlanBig(many(n,'payment looks missed','payments look missed')),el('p',(n===1?'It is':'They are')+' listed under Needs attention.'),...finWhy(part))
}
function finPair(...n){const box=el('div','');box.className='split';box.append(...n);return box}
// The day of a balance where the owner is. asOf comes from its time in UTC, which is tomorrow already on an evening in America.
const finAsOf=r=>String(fin.files['finance-data'].accounts[r.id]?.balanceDate||r.asOf||'').slice(0,10)
function finWorth(f){
 const w=f.netWorth.value,a=f.accounts.value,big=el('strong',dollars(w?.netWorth));big.className='big'
 const days=a?[...a.rows.cash,...a.rows.card].map(finAsOf).filter(Boolean).sort():[]
 return finCard('Net worth',big,el('p',days.length?'From balances of '+(days[0]===days.at(-1)?dayText(days[0]):dayText(days[0])+' to '+dayText(days.at(-1)))+'.':'No balance has a date.'),...finOld(a),
  facts([['Cash',dollars(a?.cash)],['Owed on cards',dollars(a?.cardDebt)],['Owed on loans',dollars(f.loans.value?.total)],...(w?.retirement?[['Retirement, estimated',dollars(w.retirement.estimate)]]:[])]),
  ...(!w&&a?[el('p','Cash less cards is '+dollars(a.position)+'.')]:[]),...finWhy(f.netWorth),finRetirement())
}
// A balance that only a statement brings can be months old beside live ones, so how much of the total that is stands in the open.
function finOld(a){
 const old=a?[...a.rows.cash.map(r=>[r,r.amount]),...a.rows.card.map(r=>[r,-r.amount])].filter(([r,n])=>r.stale&&n):[]
 if(!old.length)return []
 const p=el('p',dollars(old.reduce((sum,[,n])=>sum+Math.round(n*100),0)/100)+' of cash and cards comes from '+many(old.length,'old or undated balance')+': '+old.map(([r])=>flat(r.name)).join(', ')+'.');p.style.color='var(--warn)';p.style.overflowWrap='anywhere';return [p]
}
// Whether every hotel and flight is work travel, as the older app has it (FIN-14). One press changes it.
function finTravel(f){
 const said=el('p','');said.role='status'
 if(!f.travel)return [el('p','Whether hotels and flights count as spending is not known, because private settings are missing. This page cannot add them yet.')]
 const {on,rows,refunds,total,stray,strayTotal}=f.travel,b=finButton(on?'Count hotels and flights as spending':'Leave hotels and flights out as work travel','',()=>finSend('change',{change:JSON.stringify({op:'travel',spending:on})},on?'Hotels and flights count as spending now, in past months too.':'Hotels and flights count as work travel now and are out of spending, in past months too.','travel',said))
 fin.openers.set('travel',b)
 return [el('p',on?'Every hotel and flight counts as work travel, so it is not in spending. In these records that is '+many(rows,'payment')+', '+dollars(total)+' in all'+(refunds?' after '+many(refunds,'refund'):'')+'.':'Hotels and flights count as spending. If one was for work, press Change beside it under Transactions and choose “Work expense, not spending”.'),
  ...(stray?[el('p',many(stray,'refund')+', '+dollars(strayTotal)+(on?', would not come off spending by '+(stray===1?'itself':'themselves')+' then':', '+(stray===1?'is':'are')+' not taken off spending')+', but count as income or as an unclassified credit. To take one off, press Change beside it under Transactions and choose “Spending”.')]:[]),b,said]
}
function finSpending(f,newest){
 const month=f.today.slice(0,7),before=new Date(Date.UTC(+month.slice(0,4),month.slice(5)-2,1)).toISOString().slice(0,7)
 // A month the records do not reach is not a month without spending.
 const seen=(part,m)=>f.transactions.some(r=>r.status==='posted'&&r.date<=f.today&&String(r.date).startsWith(m))?part:{value:null,unknown:part.unknown.length?part.unknown:[newest&&newest<m?'The records end before '+monthText(m)+'.':'No posted transaction is in '+monthText(m)+'.'],doubts:[]}
 const now=seen(f.month,month),last=seen(f.lastMonth,before),table=el('table',''),head=el('tr',''),body=el('tbody',''),top=el('thead','')
 const line=(tag,name,...cells)=>{const r=el('tr',''),h=el('th',name);h.scope='row';r.append(h,...cells.map(c=>el(tag,c)));return r}
 for(const t of ['Category',monthText(month,'short')+' so far',monthText(before,'short')]){const h=el('th',t);h.scope='col';head.append(h)}
 const ids=[...new Set([now,last].flatMap(p=>Object.keys(p.value?.categories||{})))],of=(p,id)=>p.value?.categories[id]||0
 ids.sort((a,b)=>of(now,b)-of(now,a)||of(last,b)-of(last,a))
 top.append(head);body.append(line('td','All spending',dollars(now.value?.headline),dollars(last.value?.headline)),...ids.map(id=>line('td',f.labels[id]||id,now.value?dollars(of(now,id)):'–',last.value?dollars(of(last,id)):'–')));table.append(top,body)
 return finCard('Spending',table,el('p','Card and loan payments, transfers and work expenses are not in it.'),...finTravel(f),el('h4',monthText(month)),...finWhy(now),el('h4',monthText(before)),...finWhy(last))
}
function finAccounts(f,data){
 const a=f.accounts.value,out=[]
 const line=r=>{const box=finItem(r.name,dollars(r.amount),[r.institution,finAsOf(r)?'balance of '+dayText(finAsOf(r))+', '+oldText(finAsOf(r)):'no date for this balance',r.delayed&&'reports once a month',data.accounts[r.id]?.closed&&'closed']);box.append(finTypeForm(data,r.id,flat(r.name),data.accounts[r.id]?.subtype,false),...(r.group!=='excluded'&&data.accounts[r.id]?.source==='statements'?[finTyped(data.accounts[r.id],flat(r.name))]:[]));return box}
 if(a)for(const [title,rows] of [['Cash',a.rows.cash],['Cards, owed',a.rows.card],['Not counted',a.rows.excluded]])if(rows.length)out.push(el('h4',title),...rows.map(line))
 const waiting=Object.values(data.unsupportedAccounts||{}).filter(w=>!data.accounts[w.id])   // one that is in the records has its button above
 if(waiting.length)out.push(el('h4','Waiting for a type'),...waiting.map(w=>{const name=flat(w.name||'Account'),box=finItem(name,finOwn('accountTypeOverrides')?.[w.id]?'type chosen':'not counted',[w.institution]);box.append(finTypeForm(data,w.id,name,'',true));return box}))
 if(f.loans.value?.rows.length)out.push(el('h4','Loans, owed'),...f.loans.value.rows.map(l=>item(l.name,dollars(l.balance),(l.balanceAsOf?'balance of '+dayText(l.balanceAsOf):'no date for the balance')+(l.lastPaymentDate?' less payments up to '+dayText(l.lastPaymentDate):''))))
 return finCard('Accounts and cards',...out,...finWhy(f.accounts,f.loans),finLoanForm(null,null))
}
function finAttention(f){
 const all=f.attention.items.map(i=>el('p',flat(i.text))),rest=el('details','');for(const p of all)p.className='item'
 if(all.length>6)rest.append(el('summary','Show '+(all.length-6)+' more'),...all.slice(6))
 return finCard('Needs attention',...(all.length?[...all.slice(0,6),...(all.length>6?[rest]:[])]:[el('p','Nothing was found by the checks that ran.')]),el('p','This list does not check yet: '+f.attention.notChecked.join(', ')+'.'))
}
function finRows(f){
 const PAGE=50,box=finCard('Transactions'),fields=el('div',''),said=el('p',''),list=el('div',''),more=el('button','Show more'),l=el('label','Search by name, account, category or amount'),m=el('label','Month'),find=el('input',''),month=el('select','')
 const rows=f.transactions.map(r=>{const kind=r.kind==='expense'?f.labels[r.category]||r.category:KIND[r.kind]||'';return {r,kind,money:r.amount==null?null:0-r.amount}})
 fin.fields=[find,month]
 fields.className='fields';said.role='status';find.type='search';find.autocomplete='off';find.spellcheck=false;find.className=month.className='field';l.append(find);m.append(month);fields.append(l,m)
 month.append(option('','All months'),...[...new Set(rows.map(x=>String(x.r.date).slice(0,7)))].filter(x=>/^\d{4}-\d\d$/.test(x)).sort().reverse().map(x=>option(x,monthText(x))))
 let hits=rows,shown=0,wait
 const rowItem=({r,kind,money})=>{const box=finItem(r.text||'No name',money==null?'unknown':dollars(money),[dayText(r.date),r.account||'account not in this copy',kind,r.status==='pending'?'pending, not counted':r.status!=='posted'&&'not counted'],!r.detail.toLowerCase().startsWith(r.text.toLowerCase())&&r.detail,r.note&&'Note: '+r.note);box.append(finRowForm(f,r));return box}
 const show=()=>{list.append(...hits.slice(shown,shown+PAGE).map(rowItem));shown=Math.min(hits.length,shown+PAGE);fin.rows=shown;more.hidden=shown>=hits.length;said.textContent=many(hits.length,'transaction')+', newest first'+(more.hidden?'':'. The first '+shown+' are shown')+'.'}
 const draw=()=>{
  const words=String(find.value||'').toLowerCase().replace(/[$,]/g,'').split(/\s+/).filter(Boolean),in_=month.value||''
  // The text to search is put together once per row, the first time it is needed.
  hits=rows.filter(x=>(!in_||String(x.r.date).startsWith(in_))&&(!words.length||(x.hay??=[x.r.text,x.r.detail,x.r.account,x.kind,x.r.note,x.r.date,x.money==null?'':x.money.toFixed(2)].join(' ').toLowerCase().replace(/[$,]/g,''),words.every(w=>x.hay.includes(w)))))
  const want=fin.rows;shown=0;list.replaceChildren();do show();while(shown<want&&shown<hits.length)
 }
 find.oninput=()=>{clearTimeout(wait);wait=setTimeout(()=>{fin.rows=0;draw()},150)};month.onchange=()=>{fin.rows=0;draw()};more.onclick=show;fin.redraw=draw
 box.append(el('p','A minus is money out. Only this page searches them. What you type to search is not sent or kept.'),...finRules(f),fields,said,list,more);const want=fin.rows;do show();while(shown<want&&shown<hits.length)
 return box
}
