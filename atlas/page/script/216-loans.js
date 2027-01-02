// When each loan is paid off, what a larger payment changes, and the cash with the loans (FIN-11). apps/finance/loans.js works them out here, on the page.
const LOANS_OPEN=6
function finLoans(newest,{own,now,plan}){
 if(!Object.keys(fin.files['finance-data'].manualLoans||{}).length)return []
 try{
  const p=FinanceLoans.loans(fin.files,own,{now,plan})
  const age=newest?'From records up to '+dayText(newest)+' · '+(newest===p.today?'today':oldText(newest))+'.':'No posted transactions are in this copy.'
  // One that the figures cannot read, or none of them without the private settings, can still be put right.
  const seen=new Set((p.loans.value?.rows||[]).map(r=>finLoanEntry(r.id)?.[0])),stray=Object.entries(fin.files['finance-data'].manualLoans).filter(([key,l])=>l&&typeof l==='object'&&!seen.has(key)).map(([key,l])=>{
   const box=item(flat(l.name||'A loan without a name'),'Not known',!p.loans.value?'':FinanceFigures.parts.sanitizeManualLoans([l]).length?'This loan has the same ID as another one, so it is not counted. Remove it and add it again.':'This entry cannot be read as a loan. Press Change to put it right.');box.append(finLoanForm(key,l));return box
  })
  return [finPair(finLoanCard('Loans',p.loans,age,finOwed,...stray),finLoanCard('Cash with the loans',p.cash,age,finLoanCash))]
 }catch(e){return [finCard('Loans',el('p','These could not be worked out. '+finPlain(e.message)))]}
}
function finLoanCard(title,part,age,show,...more){
 const [head,line,...rest]=part.value?show(part.value):[finPlanBig('Not known'),null]
 return finCard(title,head,...(line?[line]:[]),...finPlanWhy(part,'the Budget card','the card How long the cash lasts'),el('p',age),...rest,...more)
}
function finOwed({rows}){
 const known=rows.filter(r=>r.value),left=known.filter(r=>!r.value.paidOff),never=left.filter(r=>r.value.never),off=left.filter(r=>r.value.last).map(r=>r.value.last).sort().at(-1),one=rows.length===1
 const sum=of=>dollars(left.reduce((n,r)=>n+Math.round((of(r.value)||0)*100),0)/100)
 const big=!known.length?'Not known':known.length<rows.length?rows.length-known.length+' of '+rows.length+' not known':never.length?(one?'Never paid off this way':never.length+' of '+rows.length+' never paid off this way'):!left.length?(one?'Paid off':'All paid off'):(one?'Paid off on ':'All paid off by ')+dayText(off)
 const about=!known.length?'What is missing stands beside each loan.':!left.length?'Nothing is left to pay'+(known.length<rows.length?' on the loans that are known.':'.'):(known.length<rows.length?'On the loans that are known, ':'')+sum(v=>v.balance)+' is owed'+(never.length===left.length?'.':', with '+sum(v=>v.interest)+' of interest still to come'+(never.length?' on the loans that end.':'.'))
 const lines=rows.map(finLoan),open=rows.length>LOANS_OPEN+1?LOANS_OPEN:rows.length
 return [finPlanBig(big),el('p',about),...lines.slice(0,open),...(open<rows.length?[finFold('The other loans',...lines.slice(open))]:[]),...(left.length?[finExtra(left)]:[]),
  el('p','This counts on every payment coming on its due day, at the same rate and amount. Fees are not in it.')]
}
const finLoanEntry=id=>Object.entries(fin.files['finance-data'].manualLoans).find(([,l])=>FinanceFigures.parts.sanitizeManualLoans([l])[0]?.id===id)
function finLoan(r){
 const box=finLoanItem(r),was=finLoanEntry(r.id)
 if(was)box.append(finLoanForm(...was))
 return box
}
function finLoanItem(r){
 const v=r.value,name=flat(r.name)
 if(!v)return item(name,'Not known',...r.unknown.map(t=>flat(t)),'Press Change to put it right.')
 if(v.paidOff)return item(name,'Paid off')
 const pays=dollars(v.payment)+' a month at '+v.apr+'%'
 return item(name,dollars(v.balance)+' owed',...(v.never?[pays,finNever(v)]:
  [pays+' · '+(v.payments===1?'1 payment left':v.payments+' payments left'),'Paid off on '+dayText(v.last)+(v.payments>1?', with a last payment of '+dollars(v.lastAmount):' with '+dollars(v.lastAmount))+' · '+dollars(v.interest)+' of interest still to come']))
}
// Adds a loan, or changes one (FIN-13). What the older app holds beyond these fields stays as it is.
function finLoanForm(id,was){
 const parts=FinanceFigures.parts,today=parts.localIsoDate(new Date()),name0=flat(was?.name??''),money=v=>parts.isAmount(v)?parts.toNumber(v).toFixed(2):'',percent0=v=>parts.isAmount(v)?String(Math.round(parts.toNumber(v)*1000)/1000):''
 return finEdit(id===null?'l+':'l'+id,id===null?'Add a loan':'Change',id===null?'':'Change the loan '+name0,({field,fields,draft})=>{
  const name=field('name','Name',was?.name),lender=field('lender','Lender (optional)',was?.lender),rate=field('apr','Interest rate, % a year',percent0(was?.apr)),balance=field('balance','Balance, $',money(was?.startingBalance)),day=field('asOf','Day of this balance',String(was?.balanceAsOf||(was?'':today)).slice(0,10),null,'date')
  const pay=field('payment','Monthly payment, $',finShown(was?.monthlyPayment)),due=field('dueDay','Due day of the month',was?.dueDay||''),match=field('match','Text on the bank charge',String(was?.matchText||'').split(/[\n,;]+/).map(t=>t.trim()).filter(t=>t.length>2).join(', ')),hint=el('p','')
  name.maxLength=lender.maxLength=80;match.maxLength=200;day.max=today;for(const n of [rate,balance,pay])n.inputMode='decimal';due.inputMode='numeric'
  const texts=()=>match.value.split(/[,;]/).map(parts.normalizeText).filter(Boolean),typed=balance.oninput
  // The same matching as the figures use, with what is typed so far.
  const looks=()=>{
   const n=texts().length||lender.value.trim()?FinanceLoans.claimed(fin.files,fin.work.own,{now:fin.work.now,loan:{...was,id:String(was?.id??'').trim()||'new loan',name:'x',lender:lender.value,matchText:texts().join(', '),balanceAsOf:day.value,monthlyPayment:finValue(pay.value),dueDay:due.value}}):undefined
   hint.textContent=n===undefined?'The text finds the payments, so that they come off the balance and do not count as spending. Put a comma between two texts.':n===null?'Which payments fit this loan is not known, because private settings are missing. This page cannot add them yet.':
    [many(n.taken,'payment out fits','payments out fit')+' this loan, '+n.after+' of them after the day of the balance. '+(n.after?'Those come off the balance.':'Nothing comes off the balance.'),
     n.taken?(n.spending?n.spending+' of them do not count as loan payments, because a choice or a rule says otherwise.':'They count as loan payments, not as spending.'):'',
     n.shared?many(n.shared,'payment also fits','payments also fit')+' another loan. Unless the amount and the due day tell them apart, they come off neither and can count as spending.':'',
     n.other?many(n.other,'more payment holds','more payments hold')+' this text and is not counted for this loan: on a credit card, on another account than the loan is paid from, put to another loan, or a card payment or bank fee.':''].filter(Boolean).join(' ')
  }
  // A new balance is of today unless the owner says otherwise.
  balance.oninput=e=>{typed(e);if(was&&draft.asOf===undefined&&day.value!==today)day.value=draft.asOf=today}
  fields.oninput=fields.onchange=looks;looks()
  return {after:[hint],more:was?[['Remove',{op:'loan',id,item:null},'The loan “'+clipped(name0)+'” was removed.']]:[],read(){
   const title=finNeed(name,'Name'),percent=finNeed(rate,'Interest rate').replace(/[%\s]/g,'')
   if(!/^(\d{1,3}(\.\d{0,3})?|\.\d{1,3})$/.test(percent)||Number(percent)>100){rate.focus();throw Error('Interest rate: enter a number from 0 to 100, such as 6.25.')}
   finNeed(balance,'Balance');const cents=finCents(balance,'Balance')
   if(!parts.isRealDay(finNeed(day,'Day of this balance'))||day.value>today){day.focus();throw Error('Day of this balance: enter a day that is not in the future.')}
   if(match.value.length>200||texts().join(', ').length>200){match.focus();throw Error('Text on the bank charge: use at most 200 characters.')}
   for(const text of texts())if(parts.isTooGeneral(text)){match.focus();throw Error('“'+clipped(text)+'” is too short or too general, so it would catch other payments.')}
   const change={op:'loan',...(id===null?{}:{id}),item:{name:title,lender:lender.value.trim(),rate:Math.round(Number(percent)*1000),cents,asOf:day.value,payment:finCents(pay,'Monthly payment'),dueDay:finWhole(due,'Due day of the month',1,31),match:texts().join(', ')}}
   return [change,'Saved. “'+clipped(title)+'” was '+(was?'changed.':'added.')]
  }}
 })
}
const finNever=v=>v.never==='interest'?'The payment does not cover the interest, so this loan is never paid off.':'After 600 payments it is still not paid off.'
// What is typed here stays on the page, like the search, and goes when the owner signs out.
function finExtra(left){
 const box=el('div',''),l=el('label','On top of each monthly payment, $'),n=el('input',''),out=el('div','');box.className='extra';n.type='text';n.className='field';n.ariaLabel='On top of each monthly payment, in dollars';n.inputMode='decimal';n.autocomplete='off';n.spellcheck=false;n.maxLength=14;n.value=fin.extra;out.role='status'
 const show=()=>{
  const typed=String(n.value??'').replace(/[$,\s]/g,'');fin.extra=n.value
  if(!typed)return out.replaceChildren(el('p','Type an amount to see what it changes for each loan.'))
  if(!/^(\d{1,7}(\.\d{0,2})?|\.\d{1,2})$/.test(typed)||!(Number(typed)>0))return out.replaceChildren(el('p','Enter an amount above 0, such as 50.00.'))
  const lines=left.map(r=>{
   const v=r.value,m=FinanceLoans.larger(v,Number(typed)),name=flat(r.name)
   if(m.never)return item(name,'Not paid off',finNever(m))
   return item(name,dayText(m.last),dollars(m.payment)+' a month · '+(v.never?many(m.payments,'payment')+' and '+dollars(m.interest)+' of interest. Without it the loan is never paid off.':many(m.fewer,'payment')+' fewer · '+dollars(m.lessInterest)+' less interest'))
  }),open=lines.length>LOANS_OPEN+1?LOANS_OPEN:lines.length
  out.replaceChildren(el('p','From the next payment on'+(lines.length>1?', for each loan as if only that one got it':'')+'. Paid off on:'),...lines.slice(0,open),...(open<lines.length?[finFold('The other loans with it',...lines.slice(open))]:[]))
 }
 n.oninput=show;l.append(n);box.append(el('h4','A larger payment'),l,out,el('p','Only this page works it out. What you type is not kept or sent.'));show()
 return box
}
function finLoanCash(v){
 const span=s=>s.runsOutOn===null?'More than 24 months':finPlanSpan(s),a=v.withEnds,b=v.goingOn,names=l=>l.length>3?l.length+' loans':l.map(flat).join(', '),later=a.runsOutOn&&b.runsOutOn?Math.round((Date.parse(a.runsOutOn)-Date.parse(b.runsOutOn))/864e5):0
 const change=later>0?'Because loans end, the cash lasts '+many(later,'day')+' longer.':!a.runsOutOn&&b.runsOutOn?'It lasts that long because loans end. Otherwise it would end on '+dayText(b.runsOutOn)+'.':a.runsOutOn?'No '+(v.openEnds.length||v.leftOut.length?'known end of a loan comes':'loan ends')+' early enough to change that day.':'It would also last that long if the loans went on.'
 const stops=v.loans.map(l=>item(flat(l.name),l.paidOff?'paid off':l.last?dayText(l.last):l.unknown?'end not known':'no end',l.paidOff?(l.by?flat(l.by)+(l.still?' is still counted':' is not counted any more'):'Nothing is counted for it'):dollars(l.payment)+' a month · '+(l.by?'instead of your commitment '+flat(l.by):'added here, because none of your commitments pays it')))
 return [finPlanBig(span(a)),el('p',change),
  ...(v.leftOut.length?[el('p','Not in it, so the cash may end sooner: '+names(v.leftOut)+'. What is paid each month is not known.')]:[]),
  ...(v.openEnds.length?[el('p','Counted all the way, because the end is not known: '+names(v.openEnds)+'.')]:[]),
  facts([['Loans stop when paid off',span(a)],['Loans go on, to compare',span(b)],...(a.left===null?[]:[['Cash on '+dayText(v.until),dollars(a.left)]]),...(a.left===null||b.left===null?[]:[['The same if the loans went on',dollars(b.left)]])]),
  el('p','Starts from '+dollars(v.from)+' of cash less cards'+(v.dueToday?', less '+dollars(v.dueToday)+' of loan payments due today':'')+'. Each month '+dollars(v.income)+' comes in and '+dollars(v.everyday)+' of everyday spending goes out, and your commitments on their days.'),
  ...(stops.length?[finFold('When each loan payment ends',...stops)]:[])]
}
