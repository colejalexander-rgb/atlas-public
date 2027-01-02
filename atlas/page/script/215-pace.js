// What is left per day, the run rate, daily spending (FIN-09) and the record by month (FIN-10). apps/finance/pace.js works them out here, on the page (FIN-08).
const BARS=[30,60]
function finPace(f,newest,work){
 const {own,now}=work
 try{
  const p=work.pace=FinancePace.pace(fin.files,own,{now})
  const age=newest?'From records up to '+dayText(newest)+' · '+(newest===p.today?'today':oldText(newest))+'.':'No posted transactions are in this copy.'
  // As for the budget: a month the records do not reach is not a month with its whole limit left.
  const first=Object.values(fin.files['finance-data'].transactions).reduce((least,r)=>r.status==='posted'&&/^\d{4}-\d\d-\d\d$/.test(r.date)&&r.date<least?r.date:least,p.today)
  const month=p.today.slice(0,7),gap=newest<month?'The records end before '+monthText(month)+'.':first>month+'-01'?'The records start on '+dayText(first)+', after this month began.':''
  const left=p.left.value&&gap?{value:null,doubts:[],unknown:[gap]}:p.left
  // After the newest posted row nothing is known, also when a purchase is pending on a later day.
  const days=(p.daily.value?.days||[]).map(d=>d.date>newest?{...d,waiting:true,spent:null,everyday:null,bills:null}:d)
  work.paceReview={left,first,day:days.at(-1)}
  return {top:[finPair(finPaceCard('Left per day',left,age,v=>finLeft(v,days.at(-1))),finPaceCard('Run rate',p.runRate,age,v=>finRate(v,first))),finDaily(f,p.daily,days,age)],month:()=>[finByMonth(own,now,age)]}
 }catch(e){return {top:[finCard('Run rate and daily spending',el('p','These could not be worked out. '+finPlain(e.message)))],month:()=>[]}}
}
// As on the cards for bills and budget: the headline, one line on what it is, why it can be wrong and how old it is. Then the detail.
function finPaceCard(title,part,age,show){
 const [head,line,...rest]=part.value?show(part.value):[finPlanBig('Not known'),null]
 return finCard(title,head,...(line?[line]:[]),...finPlanWhy(part,'the Budget card'),el('p',age),...rest)
}
function finLeft(v,today){
 const cut=n=>Math.round(n*100)/100,past=cut(v.spent+v.pending-v.limit),go=many(v.days,'day')+' to go, with today.'
 const day=v.days===1?'Today is the last day of the month.':'For each of the '+v.days+' days up to '+dayText(v.until)+', with today.'
 const share=v.leftToday<0?dollars(-v.leftToday)+' over today’s share':dollars(v.leftToday)+' of today’s share is left'
 const spent=v.today>0?share+', after '+dollars(v.today)+' today.':v.today<0?dollars(-v.today)+' more came back than was spent today.':today?.ids.length?'Everyday spending today comes to $0.00.':'No everyday spending yet today, as far as the records say.'
 const paid=today?.bills>0?' '+dollars(today.bills)+' of commitments was paid today.':''
 // Money that is only kept back is not spent, so that is a shortfall and not a limit that was passed.
 const [head,line]=!v.over?[dollars(v.perDay)+' a day',day+' '+spent+paid]:past>0?[dollars(past)+' over the limit','Nothing is left of this month’s limit. '+go]
  :[dollars(v.over)+' short','The limit is not passed: '+(past?dollars(-past)+' of it is not spent':'all of it is spent')+'. '+(v.heldTotal&&v.buffer?'What is still to come and your safety buffer need':v.buffer?'Your safety buffer needs':'What is still to come needs')+' more than that. '+go]
 return [finPlanBig(head),el('p',line),
  facts([['Left this month',dollars(v.left)],['Monthly limit',dollars(v.limit)],['Spent so far',dollars(v.spent)],['Pending',dollars(v.pending)],['Still to come',dollars(v.heldTotal)],...(v.buffer?[['Safety buffer',dollars(v.buffer)]]:[])]),
  el('p','Kept back is only what you entered as a commitment or a bill, not a charge that Atlas found by itself.'),
  ...(v.held.length?[finFold('Still to come this month',...v.held.map(h=>item(flat(h.name),dollars(h.amount),h.date?dayText(h.date):'no due day')))]:[])]
}
function finRate(v,first){
 const m=v.month,b=v.before,short=first>m.from,rows=[['Money out','out'],['Money in','in'],['Difference','net']],table=el('table',''),top=el('thead',''),head=el('tr',''),body=el('tbody','')
 for(const t of ['',short?'So far':'Latest month',...(b?[b.months===1?'The month before':'Average before']:[])]){const h=el(t?'th':'td',t);if(t)h.scope='col';head.append(h)}
 body.append(...rows.map(([name,key])=>{const r=el('tr',''),h=el('th',name);h.scope='row';r.append(h,el('td',dollars(m[key])),...(b?[el('td',dollars(b[key]))]:[]));return r}));top.append(head);table.append(top,body)
 // A falling difference is less money kept, so it is said that way and not as good or bad.
 const way=(name,h)=>name+(h.way==='steady'?' is steady':' is '+h.way+' '+dollars(Math.abs(h.change)))
 const heads=v.heading?rows.map(([name,key])=>way(name,v.heading[key])).join('. ')+', compared with '+(b.months===1?'the month before':'the average of the '+b.months+' months before')+'.':'Which way it is heading is not known: the records do not hold a whole month before it.'
 // Nothing of the month is here, so not even its zeros are known.
 if(first>m.to)return [finPlanBig('Not known'),el('p','The records start on '+dayText(first)+', after the month up to '+dayText(m.to)+' that this would show.')]
 // Records that start inside the month do not say what a month costs.
 const amount=m.out<0?dollars(-m.out)+' more came back than went out':dollars(m.out)+(short?' so far':' a month'),since=dayText(short?first:m.from)+' to '+dayText(m.to)
 return [finPlanBig(amount),el('p',short?'This is not a whole month: the records start on '+dayText(first)+'. It is from '+since+'. '+dollars(m.in)+' came in.':(m.out<0?'From ':'What went out from ')+since+'. '+dollars(m.in)+' came in.'),table,el('p',heads),
  facts([['Everyday',dollars(m.everyday)],['Commitments',dollars(m.bills)],['Loan payments',dollars(m.loans)],...(!v.entered?[]:[['Income you entered',dollars(v.entered)+' a month']])]),
  el('p','Card payments and transfers are not in it. What was bought with a card is.'),
  ...(v.months.length>1?[finFold('The months compared',...[...v.months].reverse().map(x=>item(dayText(x.from)+' to '+dayText(x.to),dollars(x.out),dollars(x.in)+' in · '+(x.net<0?dollars(-x.net)+' more out than in':dollars(x.net)+' more in than out'))))]:[])]
}
// On its own, so that a mistake here leaves the other cards.
function finByMonth(own,now,age){
 try{return finPaceCard('Month by month',FinancePace.record(fin.files,own,{now}).record,age,finRecord)}catch(e){return finCard('Month by month',el('p','This could not be worked out. '+finPlain(e.message)))}
}
const NOT_WHOLE={empty:'no records',beside:'may be incomplete',unpaid:'income may be missing',unbought:'purchases may be missing'}
// The months in whole dollars, so that four columns fit a phone. The sum of rounded amounts can be off by one.
function finMonths(rows){
 const whole=v=>v===null?'–':dollars(Math.round(v)||0).replace('.00',''),table=el('table',''),top=el('thead',''),head=el('tr',''),body=el('tbody','');table.className='months'
 for(const t of ['Month','In','Out','Kept']){const h=el('th',t);h.scope='col';head.append(h)}
 body.append(...rows.map(m=>{const r=el('tr',''),h=el('th',''),note=m.soFar?'so far':NOT_WHOLE[m.why],kept=el('td',whole(m.kept));h.scope='row';h.append(el('span',monthText(m.month,'short')),...(note?[el('small',note)]:[]));if(m.rate!=null)kept.append(el('small',m.rate.toFixed(1)+'%'));r.append(h,el('td',whole(m.in)),el('td',whole(m.out)),kept);return r}))
 const box=el('div','');box.className='wide';top.append(head);table.append(top,body);box.append(table);return box
}
function finRecord(v){
 const t=v.together,all=[...(v.soFar?[{...v.soFar,soFar:true}]:[]),...[...v.months].reverse()],open=v.soFar?7:6,span=t.months===1?'the last whole month':'the last '+t.months+' whole months'
 const went=t.out<0?dollars(-t.out)+' more came back than went out':dollars(t.out)+' went out',said=dollars(t.in)+' came in and '+went+' over '+span+', so '+(t.kept<0?dollars(-t.kept)+' more went out than came in.':dollars(t.kept)+' was kept.')
 const big=t.rate===null?'No savings rate':t.rate<0?(-t.rate).toFixed(1)+'% more spent than came in':t.rate.toFixed(1)+'% kept'
 const starts=v.cut?' Only the last '+v.months.length+' months are shown.':v.starts.slice(8)==='01'?'':' The records start on '+dayText(v.starts)+', so '+monthText(v.starts.slice(0,7))+' is left out.'
 const marked=v.months.some(m=>m.why)?' A month with a mark is not in the percentage, because part of it can be missing.':''
 return [finPlanBig(big),el('p',said+(t.rate===null?' Without money in there is no share of it to give.':'')),finMonths(all.slice(0,open)),
  ...(all.length>open?[finFold('Earlier months',finMonths(all.slice(open)))]:[]),
  el('p','The percentage is the savings rate: what was kept as a share of what came in. Loan payments count as money out. Card payments, transfers and work expenses are not in it.'+marked+starts)]
}
function finDaily(f,part,days,age){
 const v=part.value,title=el('h3','Daily spending')
 if(!v)return finPaceCard('Daily spending',part,age)
 const box=el('div',''),head=el('div',''),pick=el('div',''),body=el('div','');box.className='host bars';head.className='row';pick.className='spans';pick.role='group';pick.ariaLabel='How many days of spending'
 head.append(title,pick);pick.append(...BARS.map(n=>finButton(n+' days','',()=>{fin.bars=n;fin.barAt=null;draw()})))
 const draw=()=>{for(const [i,b] of [...pick.children].entries())b.ariaPressed=String(BARS[i]===fin.bars);body.replaceChildren(...finBars(f,v,days))}
 draw();const over=v.week&&v.month?' Over 30 days it is '+dollars(v.month.perDay)+' a day.':v.week?' The records do not reach back 30 days.':''
 box.append(head,finPlanBig(v.week?dollars(v.week.perDay)+' a day':'Not known'),el('p',v.week?'Everyday spending over the 7 days up to '+dayText(v.week.to)+', without your commitments.'+(v.week.perDay<0?' More came back than was spent.':'')+over:'The records do not reach back 7 days, so there is no average yet.'),
  ...finPlanWhy(part),el('p',age),body)
 return box
}
function finBars(f,v,all){
 const days=all.slice(-fin.bars),n=days.length,W=600,H=150,seen=days.filter(d=>d.everyday!==null),hi=Math.max(1,v.month?.perDay||0,...seen.map(d=>d.everyday))*1.05,lo=Math.min(0,v.month?.perDay||0,...seen.map(d=>d.everyday))*1.05,y=m=>H*(hi-m)/(hi-lo),step=W/n,round=x=>x.toFixed(1)
 const label='Everyday spending on '+n+' days up to '+dayText(days.at(-1).date)+'. Arrow keys read each day.'
 const plot=drawing('svg',{viewBox:'0 0 '+W+' '+H,preserveAspectRatio:'none',role:'slider',tabindex:'0','aria-label':label,'aria-valuemin':1,'aria-valuemax':n}),mark=drawing('rect',{class:'bar-at',y:0,height:H,width:round(step),x:0})
 plot.append(mark,drawing('line',{class:'loc-grid',x1:0,x2:W,y1:round(y(0)),y2:round(y(0))}))
 for(const [i,d] of days.entries())if(d.everyday===null)plot.append(drawing('rect',{class:'bar-none',x:round(i*step),width:round(step),y:round(H-6),height:6}));else if(d.everyday)plot.append(drawing('rect',{class:'bar',x:round(i*step+step*.15),width:round(step*.7),y:round(Math.min(y(0),y(d.everyday))),height:round(Math.max(1.5,Math.abs(y(d.everyday)-y(0))))}))
 if(v.month)plot.append(drawing('line',{class:'bar-mean',x1:0,x2:W,y1:round(y(v.month.perDay)),y2:round(y(v.month.perDay))}))
 const parts=d=>[...(d.waiting?['nothing posted yet']:d.before?['before the first record']:[dollars(d.everyday)+' everyday',d.bills&&dollars(d.bills)+' commitments']),d.pending&&dollars(d.pending)+' pending'].filter(Boolean).join(' · ')
 const read=el('p',''),bought=finFold('Purchases of that day');read.className='reading'
 // f.transactions classifies every row, so it is asked only once the list is open.
 let byId;const fold=bought.children?.[0],toggled=bought.ontoggle
 const last=Math.max(0,days.findLastIndex(d=>!d.waiting||d.ids.length)),at=()=>{const i=days.findIndex(d=>d.date===fin.barAt);return i<0?last:i}
 let shown=-1
 // The rows are drawn only while the list is open, so a hidden one is not found twice by a search in the browser.
 const list=()=>{
  const d=days[shown],rows=bought.open?d.ids.map(id=>(byId||=new Map(f.transactions.map(r=>[r.id,r]))).get(id)).filter(Boolean):[]
  bought.replaceChildren(fold,...(rows.length?rows.map(r=>finItem(r.text||'No name',dollars(r.amount),[r.account||'account not in this copy',f.labels[r.category]||r.category,r.status==='pending'&&'pending'])):bought.open?[el('p',d.waiting||d.before?'Nothing posted for this day is here.':'No purchase is in the records of this day.')]:[]))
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
 const waits=days.filter(d=>d.waiting).length,early=days.filter(d=>d.before).length
 return [frame,ends,read,el('p','Each bar is everyday spending.'+(v.month?' The dashed line is the 30-day average.':'')+' Your commitments and pending purchases are given in words.'+(early?' '+(early===1?'The first day is':'The first '+early+' days are')+' before the first record.':'')+(waits?' '+(waits===1?'Nothing is posted yet for the last day.':'Nothing is posted yet for the last '+waits+' days.'):'')+(early||waits?' A low foot marks a day without records.':'')),
  bought,finFold('Spending day by day',...[...days].reverse().map(d=>item(dayText(d.date),d.spent!==null?dollars(d.spent):d.waiting?'nothing posted':'no records',d.ids.length||d.spent===null?parts(d):'')))]
}
