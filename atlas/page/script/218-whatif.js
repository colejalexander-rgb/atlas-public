// Cash what-ifs (FIN-19). apps/finance/loans.js works them out, on the runway and the loan payments. What is chosen here stays on the
// page: it is neither stored nor sent, and goes when the owner signs out.
const WHATIF_EVERY=[['once','Once'],['week','Every week'],['2weeks','Every 2 weeks'],['month','Every month']]
function finWhatIf(part,work){
 const box=finFold('Try a what-if'),fold=box.ontoggle
 let built=false
 const build=()=>{if(box.open&&!built){built=true;try{box.append(...finWhatIfBody(part,work))}catch(e){box.append(el('p','The what-if could not be worked out. '+finPlain(e.message)))}}}
 box.ontoggle=()=>{fold();build()};build()
 // Another part of Atlas puts figures in and opens it, drawn anew so that they show (INCOME-08).
 fin.whatifOpen=()=>{built=false;box.replaceChildren(box.firstChild);box.open=true;build();return box.firstChild}
 return finCard('What if',el('p','Try no income, later pay, less spending or temporary earnings. Your records do not change.'),box)
}
function finWhatIfBody(part,work){
 if(!part.value)return [...journeyMarks(),journeyLinks(),el('p','A what-if starts from the runway, and that is not known.'),...finPlanWhy(part)]
 const p=FinanceLoans,loans=FinanceLoans.loans(fin.files,work.own,{now:work.now,plan:work.plan}),cash=loans.count?loans.cash:null
 const base=p.start(part.value,cash?.value||null,!!cash&&!cash.value),draft=fin.whatif??={},box=el('div',''),out=el('div',''),fields=el('div','');box.className='extra whatif';const marks=el('div','');fields.className='fields';out.role='status'
 const saved=dollars(base.income)+' a month',buffer=finShown(fin.files['budget-settings']?.safetyBuffer)
 const field=(name,title,value,options,type='text')=>{
  const l=el('label',title),n=el(options?'select':'input','')
  if(options){n.ariaLabel=title;n.append(...options.map(([v,t])=>option(v,t)))}else{n.type=type;n.autocomplete='off';n.spellcheck=false;if(type==='text'){n.inputMode='decimal';n.maxLength=14}}
  n.className='field';n.value=draft[name]??value;n.oninput=n.onchange=()=>{draft[name]=n.value;show()};l.append(n);fields.append(l);return {l,n}
 }
 const months=field('months','Look ahead','6',[['3','3 months'],['6','6 months'],['12','12 months'],['24','24 months']])
 const income=field('income','Income','saved',[['saved','As saved, '+saved],['none','No income'],['other','Another amount a month'],['pay','New pay from a first payday']])
 const amount=field('amount','Amount a month after tax, $',''),each=field('each','Take-home each payday, $',''),first=field('first','First payday, not the first day of work','',null,'date'),every=field('every','How often','2weeks',WHATIF_EVERY)
 const keep=el('label',''),kept=el('input',''),leave=el('label',''),left=el('input','')
 for(const [l,n,name,title] of [[keep,kept,'keep','Keep counting the saved '+saved+' too'],[leave,left,'leave','Leave out cancellations you plan']]){l.className='tick';n.type='checkbox';n.checked=draft[name]??false;n.onchange=()=>{draft[name]=n.checked;show()};l.append(n,title);fields.append(l)}
 field('cut','Spend less each month, $','')
 const earns=field('extra','Temporary earnings after costs and tax, $',''),from=field('from','Earnings first arrive','',null,'date'),often=field('often','Earnings come','once',WHATIF_EVERY),last=field('last','Earnings end','',null,'date')
 field('buffer','Buffer to keep each month, $',buffer);field('share','Share of pay kept after tax, %','')
 const money=n=>{const v=String(draft[n]??'').replace(/[$,\s]/g,'');return !v?null:/^(\d{1,8}(\.\d{0,2})?|\.\d{1,2})$/.test(v)?Number(v):NaN}
 const reset=finButton('Reset','Reset the what-if',()=>{fin.whatif={};journey.earn=null;journey.trying=false;box.replaceWith(...finWhatIfBody(part,work));finBox.querySelector('.whatif select')?.focus()})
 function show(){
  marks.replaceChildren(...journeyMarks())
  const way=income.n.value
  amount.l.hidden=way!=='other';each.l.hidden=first.l.hidden=every.l.hidden=keep.hidden=way!=='pay';last.l.hidden=often.n.value==='once'
  const extra={amount:money('extra'),first:from.n.value,every:often.n.value,last:often.n.value==='once'?'':last.n.value},typed=money('buffer')
  const r=p.preview(base,{months:Number(months.n.value),income:way,amount:money(way==='pay'?'each':'amount'),first:first.n.value,every:every.n.value,keepSaved:kept.checked,cut:money('cut'),leaveOut:left.checked,extra,
   buffer:draft.buffer===undefined?Number(buffer)||0:typed})
  out.replaceChildren(...finWhatIfShown(r,base,{way,money,extra,keep:kept.checked,every:every.n.value,first:first.n.value}))
 }
 const doubts=[...new Set([...(cash?.value?cash.doubts:[]),...part.doubts,...(work.end?.value?.distrust||[]).map(endText)])]
 const unsaid=cash&&!cash.value?finPlanWhy(cash,'the Budget card','this card'):[]
 box.append(marks,journeyLinks(),fields,reset,out,
  el('p','Starts from '+(base.dueToday?dollars(part.value.freeCash)+' of cash less cards, less '+dollars(base.dueToday)+' of loan payments due today.':dollars(base.cash)+' of cash less cards.')+' Commitments fall on their days'+(cash?.value?', loan payments until each is paid off':'')+', and '+dollars(base.everyday)+' of everyday spending is spread over each month, as is a monthly income.'),
  ...unsaid,...finWhy({unknown:[],doubts}),el('p','Only this page works it out. Nothing is saved or sent.'))
 show()
 return [box]
}
function finWhatIfShown(r,base,c){
 const label=el('p','What-if · not your records');label.className='whatif-tag'
 if(r.problems.length)return [label,...r.problems.map(t=>el('p',t))]
 const a=r.asSaved,b=r.tried,span=many(r.months,'month'),short=s=>s.short?dayText(s.short):'Not in '+span
 const table=el('table',''),top=el('thead',''),head=el('tr',''),body=el('tbody','')
 for(const t of ['','What-if','As saved']){const h=el(t?'th':'td',t);if(t)h.scope='col';head.append(h)}
 body.append(...[['First day short',short],['Lowest balance',s=>dollars(s.lowest.balance)],['Lowest on',s=>dayText(s.lowest.date)],['On '+dayText(r.until),s=>dollars(s.end)]].map(([name,of])=>{const row=el('tr',''),h=el('th',name);h.scope='row';row.append(h,el('td',of(b)),el('td',of(a)));return row}));top.append(head);table.append(top,body)
 const how=v=>WHATIF_EVERY.find(([id])=>id===v)[1].toLowerCase(),changed=[]
 if(c.way==='none')changed.push('No income.')
 if(c.way==='other')changed.push(dollars(r.income)+' a month comes in instead of '+dollars(base.income)+'.')
 if(c.way==='pay')changed.push('Pay of '+dollars(c.money('each'))+', '+how(c.every)+', first on '+dayText(c.first)+'. '+(c.keep?'The saved income is counted too.':'The saved income of '+dollars(base.income)+' a month is left out.'))
 if(r.everyday!==base.everyday)changed.push('Everyday spending is '+dollars(r.everyday)+' a month instead of '+dollars(base.everyday)+'.')
 if(r.left.length)changed.push('Left out: '+r.left.map(flat).join(', ')+'.')
 if(c.extra.amount)changed.push('Temporary earnings of '+dollars(c.extra.amount)+', '+how(c.extra.every)+', from '+dayText(c.extra.first)+(c.extra.last?' to '+dayText(c.extra.last):'')+'.')
 const short_of=base.loansUnknown?'Loan payments that are not among your commitments are not known, so they are left out.':base.leftOut.length?'The payments of '+base.leftOut.map(flat).join(', ')+' are not known. Only what a commitment covers of them is counted.':''
 const m=r.monthly,share=c.money('share'),fair=share>0&&share<=100
 const yearly=share===null?'For a yearly pay before tax, type the share of pay you would keep.':fair?(short_of?'At least ':'About ')+dollars(Math.round(m.total*1200/share))+' a year before tax, only if you keep '+share+'%. It is not a tax estimate.':'Share of pay kept: enter a number up to 100.'
 return [label,finPlanBig(b.short?'Short from '+dayText(b.short):'Not short in '+span),...(short_of?[el('p',short_of+' Money may run short sooner than shown.')]:[]),table,
  ...(b.lowest.balance<0?[el('p','Other cash needed once: '+dollars(-b.lowest.balance)+', starting by '+dayText(b.short)+', to stay at zero or above until '+dayText(r.until)+'.')]:[]),
  el('h4','What changed'),...(changed.length?changed:['Nothing yet. Both columns are what is saved.']).map(t=>el('p',t)),...r.notes.map(t=>el('p',t)),
  el('h4','To break even each month'),facts([['Commitments',dollars(m.commitments)],['Everyday spending',dollars(m.everyday)],['Loan payments',base.loansUnknown?'Not known':dollars(m.loans)+(base.leftOut.length?', not all':'')],['Buffer',dollars(m.buffer)],['Has to come in',(short_of?'At least ':'')+dollars(m.total)]]),el('p',yearly)]
}
