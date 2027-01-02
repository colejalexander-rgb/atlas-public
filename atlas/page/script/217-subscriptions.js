// The charges that come again and again, which went up and which are worth a look (SUBS-02). apps/finance/subscriptions.js works them out here, on the page (SUBS-01).
const SUBS='Subscriptions and repeating charges',SUB_EVERY={week:'a week',two_weeks:'every 2 weeks',four_weeks:'every 4 weeks',month:'a month',two_months:'every 2 months',quarter:'a quarter',half_year:'every half year',year:'a year'}
const SUB_MONTHS={month:1,two_months:2,quarter:3,half_year:6,year:12}
function finSubs(newest){
 try{
  const own=fin.data.settings?JSON.parse(fin.data.settings):null,now=new Date();let s
  try{s=FinanceSubscriptions.subscriptions(fin.files,own,{now})}catch(e){if(!own)throw e;s=FinanceSubscriptions.subscriptions(fin.files,null,{now})}
  const age=newest?'From records up to '+dayText(newest)+' · '+(newest===s.today?'today':oldText(newest))+'.':'No posted transactions are in this copy.'
  // As for the bills: on old records what has stopped since would still be counted.
  const ended=!newest?'No posted transaction is in these records.':daysOld(newest)>FinanceFigures.parts.RECORDS_OLD_DAYS?'The records end on '+dayText(newest)+'.':''
  const part=ended?{value:null,doubts:[],unknown:[ended,...s.subscriptions.unknown]}:s.subscriptions
  return finPaceCard(SUBS,part,age,finSubsShown)
 }catch(e){return finCard(SUBS,el('p','These could not be worked out. '+finPlain(e.message)))}
}
const finSubPrice=c=>(c.varies?'about ':'')+dollars(c.amount)+' '+SUB_EVERY[c.every]
function finSubsShown(v){
 const t=v.totals,said=el('p',''),by=ids=>ids.map(id=>v.listed.find(c=>c.id===id)),plain=text=>flat(text).replace(/\d{4}-\d\d-\d\d/g,dayText);said.role='status'
 if(!v.listed.length&&!v.stopped.length)return [finPlanBig('None found'),el('p','No charge comes again and again in these records'+(finOwn('dismissedBills')?.length?', apart from what you left out. All bills, under Bills due, brings it back.':'.'))]
 const guess=c=>c.onlyTwice&&'Seen only twice, so this is a guess.'
 const rise=c=>finItem(c.name,dollars(c.rise.to)+' '+SUB_EVERY[c.every],['was '+dollars(c.rise.from),'up '+c.rise.percent+'%, last rise '+dayText(c.rise.since),dollars(c.rise.perYear)+' more a year'],guess(c))
 const look=c=>finItem(c.name,finSubPrice(c),[c.every==='year'?'':dollars(c.perYear)+' a year'],guess(c),...c.reasons.map(r=>plain(r.text)))
 const entered=c=>c.entered?(!c.varies&&SUB_MONTHS[c.every]===c.entered.everyMonths&&Math.abs(c.entered.amount-c.amount)>Math.max(.01,c.amount*.01)?'you entered '+dollars(c.entered.amount):'entered by you')+(c.entered.decision==='cancel'?', cancellation planned':c.entered.decision==='cancelled'?', marked cancelled':''):''
 const each=c=>{
  const box=finItem(c.name,finSubPrice(c),[c.kind==='bill'?'bill':'subscription','next around '+dayText(c.next),c.every==='year'?'':dollars(c.perYear)+' a year',c.varies&&'from '+dollars(c.varies.low)+' to '+dollars(c.varies.high),entered(c)],guess(c))
  box.append(finButton('Not a repeating charge','Not a repeating charge: '+flat(c.name)+', '+finSubPrice(c),()=>finSend('change',{change:JSON.stringify({op:'dismiss',key:c.key})},(v.listed.some(o=>o!==c&&o.key===c.key)?'Every repeating charge of the merchant of “'+clipped(flat(c.name))+'”':'“'+clipped(flat(c.name))+'”')+' is left out here now, and of what Atlas finds under Bills due. All bills there brings it back.','subs',said)));return box
 }
 const all=finFold('All repeating charges',...v.listed.map(each),said);fin.openers.set('subs',all.children?.[0]||all)
 const long=(title,rows)=>rows.length>5?[...rows.slice(0,5),finFold(title,...rows.slice(5))]:rows,rises=by(v.rises).map(rise),looks=by(v.forgotten).map(look)
 return [finPlanBig(dollars(t.all.perMonth)+' a month'),el('p',many(t.all.count,'charge')+(t.all.count===1?' comes':' come')+' again and again, '+dollars(t.all.perYear)+' a year. Those that come less often are spread over the months.'),
  facts([['Subscriptions, '+t.subscriptions.count,dollars(t.subscriptions.perMonth)+' a month'],['Bills, '+t.bills.count,dollars(t.bills.perMonth)+' a month']]),
  el('h4','Went up in the last year'),...(rises.length?long('More that went up',rises):[el('p','No price rise was found.')]),
  el('h4','Worth a look'),...(looks.length?[el('p','Easy to have forgotten. Atlas cannot see whether you use them.'),...long('More to look at',looks)]:[el('p','Nothing stands out.')]),
  ...(v.listed.length?[all]:[]),
  ...(v.stopped.length?[finFold('Stopped in the last year',...v.stopped.map(c=>finItem(c.name,finSubPrice(c),['last on '+dayText(c.last)],...c.reasons.map(r=>plain(r.text)))))]:[])]
}
