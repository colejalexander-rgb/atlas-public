// When each loan is paid off, what a larger payment changes, and the cash with the loans (FIN-11). finance/loans.js works them out here, on the page.
const LOANS_OPEN=6
function finLoans(newest,{own,now,plan}){
 if(!Object.keys(fin.files['finance-data'].manualLoans||{}).length)return []
 try{
  const p=FinanceLoans.loans(fin.files,own,{now,plan})
  const age=newest?'From records up to '+dayText(newest)+' · '+(newest===p.today?'today':oldText(newest))+'.':'No posted transactions are in this copy.'
  return [finPair(finLoanCard('Loans',p.loans,age,finOwed),finLoanCard('Cash with the loans',p.cash,age,finLoanCash))]
 }catch(e){return [finCard('Loans',el('p','These could not be worked out. '+e.message))]}
}
function finLoanCard(title,part,age,show){
 const [head,line,...rest]=part.value?show(part.value):[finPlanBig('Not known'),null]
 return finCard(title,head,...(line?[line]:[]),...finPlanWhy(part,'the Budget card','the card How long the cash lasts'),el('p',age),...rest)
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
function finLoan(r){
 const v=r.value,name=flat(r.name)
 if(!v)return item(name,'Not known',...r.unknown.map(t=>flat(t)),'Loans come from the older app. Put it right there and bring the records into Atlas again.')
 if(v.paidOff)return item(name,'Paid off')
 const pays=dollars(v.payment)+' a month at '+v.apr+'%'
 return item(name,dollars(v.balance)+' owed',...(v.never?[pays,finNever(v)]:
  [pays+' · '+(v.payments===1?'1 payment left':v.payments+' payments left'),'Paid off on '+dayText(v.last)+(v.payments>1?', with a last payment of '+dollars(v.lastAmount):' with '+dollars(v.lastAmount))+' · '+dollars(v.interest)+' of interest still to come']))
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
