// What is left per day, the run rate and daily spending (FIN-09). finance/pace.js works them out here, on the page (FIN-08).
const BARS=[30,60]
function finPace(f,newest){
 try{
  const own=fin.data.settings?JSON.parse(fin.data.settings):null,now=new Date();let p
  try{p=FinancePace.pace(fin.files,own,{now})}catch(e){if(!own)throw e;p=FinancePace.pace(fin.files,null,{now})}
  const age=newest?'From records up to '+dayText(newest)+' · '+(newest===p.today?'today':oldText(newest))+'.':'No posted transactions are in this copy.'
  return [finPair(finPaceCard('Left per day',p.left,age,finLeft),finPaceCard('Run rate',p.runRate,age,finRate)),finDaily(f,p,age)]
 }catch(e){return [finCard('Run rate and daily spending',el('p','These could not be worked out. '+e.message))]}
}
// As on the cards for bills and budget: the headline, one line on what it is, why it can be wrong and how old it is. Then the detail.
function finPaceCard(title,part,age,show){
 const [head,line,...rest]=part.value?show(part.value):[finPlanBig('Not known'),null]
 return finCard(title,head,...(line?[line]:[]),...finPlanWhy(part,'the Budget card'),el('p',age),...rest)
}
function finLeft(v){
 const day=v.days===1?'Today is the last day of the month.':'For each of the '+v.days+' days up to '+dayText(v.until)+', with today.'
 const today_=v.over?'':v.today>0?(v.leftToday<0?dollars(-v.leftToday)+' over today’s share':dollars(v.leftToday)+' of today’s share is left')+', after '+dollars(v.today)+' today.':'Nothing is spent yet today, as far as the records say.'
 return [finPlanBig(v.over?dollars(v.over)+' over the limit':dollars(v.perDay)+' a day'),el('p',v.over?'Nothing is left of this month’s limit. '+many(v.days,'day')+' to go, with today.':day+' '+today_),
  facts([['Left this month',dollars(v.left)],['Monthly limit',dollars(v.limit)],['Spent so far',dollars(v.spent)],['Pending',dollars(v.pending)],['Still to come',dollars(v.heldTotal)],...(v.buffer?[['Safety buffer',dollars(v.buffer)]]:[])]),
  el('p','Kept back is only what you entered as a commitment or a bill, not a charge that Atlas found by itself.'),
  ...(v.held.length?[finFold('Still to come this month',...v.held.map(h=>item(flat(h.name),dollars(h.amount),h.date?dayText(h.date):'no due day')))]:[])]
}
function finRate(v){
 const m=v.month,b=v.before,rows=[['Money out','out'],['Money in','in'],['Difference','net']],table=el('table',''),top=el('thead',''),head=el('tr',''),body=el('tbody','')
 for(const t of ['','Latest month',...(b?[b.months===1?'The month before':'Average before']:[])]){const h=el(t?'th':'td',t);if(t)h.scope='col';head.append(h)}
 body.append(...rows.map(([name,key])=>{const r=el('tr',''),h=el('th',name);h.scope='row';r.append(h,el('td',dollars(m[key])),...(b?[el('td',dollars(b[key]))]:[]));return r}));top.append(head);table.append(top,body)
 // A falling difference is less money kept, so it is said that way and not as good or bad.
 const way=(name,h)=>name+(h.way==='steady'?' is steady':' is '+h.way+' '+dollars(Math.abs(h.change)))
 const heads=v.heading?rows.map(([name,key])=>way(name,v.heading[key])).join('. ')+', compared with '+(b.months===1?'the month before':'the average of the '+b.months+' months before')+'.':'Which way it is heading is not known: the records do not hold a whole month before it.'
 return [finPlanBig(dollars(m.out)+' a month'),el('p','What went out from '+dayText(m.from)+' to '+dayText(m.to)+'. '+dollars(m.in)+' came in.'),table,el('p',heads),
  facts([['Everyday',dollars(m.everyday)],['Commitments',dollars(m.bills)],['Loan payments',dollars(m.loans)],...(v.entered==null?[]:[['Income you entered',dollars(v.entered)+' a month']])]),
  el('p','Card payments and transfers are not in it. What was bought with a card is.'),
  ...(v.months.length>1?[finFold('The months compared',...[...v.months].reverse().map(x=>item(dayText(x.from)+' to '+dayText(x.to),dollars(x.out),dollars(x.in)+' in · '+(x.net<0?dollars(-x.net)+' more out than in':dollars(x.net)+' more in than out'))))]:[])]
}
function finDaily(f,p,age){
 const part=p.daily,v=part.value,title=el('h3','Daily spending')
 if(!v)return finPaceCard('Daily spending',part,age)
 const box=el('div',''),head=el('div',''),pick=el('div',''),body=el('div','');box.className='host bars';head.className='row';pick.className='spans';pick.role='group';pick.ariaLabel='How many days of spending'
 head.append(title,pick);pick.append(...BARS.map(n=>finButton(n+' days','',()=>{fin.bars=n;fin.barAt=null;draw()})))
 const draw=()=>{for(const [i,b] of [...pick.children].entries())b.ariaPressed=String(BARS[i]===fin.bars);body.replaceChildren(...finBars(f,v))}
 draw();const over=v.week&&v.month?' Over 30 days it is '+dollars(v.month.perDay)+' a day.':v.week?' The records do not reach back 30 days.':''
 box.append(head,finPlanBig(v.week?dollars(v.week.perDay)+' a day':'Not known'),el('p',v.week?'Everyday spending over the 7 days up to '+dayText(v.week.to)+', without your commitments.'+over:'The records do not reach back 7 days, so there is no average yet.'),
  ...finPlanWhy(part),el('p',age),body)
 return box
}
function finBars(f,v){
 const days=v.days.slice(-fin.bars),n=days.length,W=600,H=150,seen=days.filter(d=>d.everyday!==null),hi=Math.max(1,v.month?.perDay||0,...seen.map(d=>d.everyday))*1.05,lo=Math.min(0,...seen.map(d=>d.everyday))*1.05,y=m=>H*(hi-m)/(hi-lo),step=W/n,round=x=>x.toFixed(1)
 const label='Everyday spending on '+n+' days up to '+dayText(days.at(-1).date)+'. Arrow keys read each day.'
 const plot=SVG('svg',{viewBox:'0 0 '+W+' '+H,preserveAspectRatio:'none',role:'slider',tabindex:'0','aria-label':label,'aria-valuemin':1,'aria-valuemax':n}),mark=SVG('rect',{class:'bar-at',y:0,height:H,width:round(step),x:0})
 plot.append(mark,SVG('line',{class:'loc-grid',x1:0,x2:W,y1:round(y(0)),y2:round(y(0))}))
 for(const [i,d] of days.entries())if(d.everyday)plot.append(SVG('rect',{class:'bar',x:round(i*step+step*.15),width:round(step*.7),y:round(Math.min(y(0),y(d.everyday))),height:round(Math.max(1.5,Math.abs(y(d.everyday)-y(0))))}))
 if(v.month)plot.append(SVG('line',{class:'bar-mean',x1:0,x2:W,y1:round(y(v.month.perDay)),y2:round(y(v.month.perDay))}))
 const parts=d=>[...(d.waiting?['nothing has come from the bank yet']:d.before?['before the first record']:[dollars(d.everyday)+' everyday',d.bills&&dollars(d.bills)+' commitments']),d.pending&&dollars(d.pending)+' pending'].filter(Boolean).join(' · ')
 const read=el('p',''),bought=finFold('Purchases of that day');read.className='reading'
 const byId=new Map(f.transactions.map(r=>[r.id,r])),fold=bought.children?.[0],toggled=bought.ontoggle
 const last=Math.max(0,days.findLastIndex(d=>!d.waiting)),at=()=>{const i=days.findIndex(d=>d.date===fin.barAt);return i<0?last:i}
 let shown=-1
 // The rows are drawn only while the list is open, so a hidden one is not found twice by a search in the browser.
 const list=()=>{
  const d=days[shown],rows=bought.open?d.ids.map(id=>byId.get(id)).filter(Boolean):[]
  bought.replaceChildren(fold,...(rows.length?rows.map(r=>finItem(r.text||'No name',dollars(r.amount),[r.account||'account not in this copy',f.labels[r.category]||r.category,r.status==='pending'&&'pending'])):bought.open?[el('p',d.waiting||d.before?'No records of this day are here.':'No purchase is in the records of this day.')]:[]))
 }
 bought.ontoggle=()=>{toggled();list()}
 const show=to=>{
  const i=Math.max(0,Math.min(n-1,to)),d=days[i];if(i===shown)return
  shown=i;fin.barAt=i===last?null:d.date;const said=dayText(d.date)+' · '+parts(d);read.textContent=said;mark.setAttribute('x',round(i*step));plot.setAttribute('aria-valuenow',i+1);plot.setAttribute('aria-valuetext',said)
  list()
 }
 show(at())
 plot.onpointermove=plot.onpointerdown=e=>{const b=plot.getBoundingClientRect();show(Math.floor(n*(e.clientX-b.left)/b.width))}
 plot.onkeydown=e=>{const now=at(),to={ArrowLeft:now-1,ArrowDown:now-1,ArrowRight:now+1,ArrowUp:now+1,PageDown:now-7,PageUp:now+7,Home:0,End:n-1}[e.key];if(to!==undefined){e.preventDefault();show(to)}}
 const frame=el('div',''),ends=el('div','');frame.className='loc';frame.append(plot);ends.className='row';ends.append(el('small',dayText(days[0].date)),el('small',dayText(days.at(-1).date)))
 const waits=days.filter(d=>d.waiting).length
 return [frame,ends,read,el('p','Each bar is everyday spending.'+(v.month?' The dashed line is the 30-day average.':'')+' Your commitments and pending purchases are given in words.'+(waits?' '+(waits===1?'The last day has':'The last '+waits+' days have')+' no records yet.':'')),
  bought,finFold('Spending day by day',...[...days].reverse().map(d=>item(dayText(d.date),d.spent!==null?dollars(d.spent):'no records',d.ids.length||d.spent===null?parts(d):'')))]
}
