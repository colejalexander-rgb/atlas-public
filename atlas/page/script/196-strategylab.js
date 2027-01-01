// The strategy lab (INCOME-07). Atlas does every sum: the page shows them and holds the one switch.
const labBox=el('div',''),lab={data:null,lost:'',asked:0,timer:0}
labBox.id='lab'
const LABSTAGE={yours:'Passed every check. Your decision',repeat:'Fresh repeat',live:'Live on paper',stopped:'Stopped after going live',locked:'Stopped at the locked check'}
async function loadLab(){
 const current=session,mine=++lab.asked,old=()=>current!==session||mine!==lab.asked
 clearTimeout(lab.timer)
 try{const d=await api('lab',undefined,false,15);if(old())return;if(!d.stages)throw Error('Atlas sent nothing to show.');lab.data=d;lab.lost=''}
 catch(e){if(old())return;lab.lost=e.message}
 drawLab()
 if(lab.data?.running&&!lab.lost)lab.timer=setTimeout(()=>{if(current===session&&income.shown&&income.view==='Strategy lab'&&tab==='Apps')loadLab()},5000)
}
const labFigure=f=>f&&f.n?(f.mean>0?'+':'')+f.mean.toFixed(1)+' cents over '+many(f.n,'trade'):'no trades yet'
function labRow(r){
 return item(r.rule,LABSTAGE[r.stage],'Older days: '+labFigure(r.older),r.locked&&'Locked days: '+labFigure(r.locked),r.live&&'Live on paper: '+labFigure(r.live),r.why)
}
async function labSwitch(on,button){
 const current=session;button.disabled=true
 try{await api('lab',{on},true);if(current===session)await loadLab()}catch(e){if(current===session){lab.lost=e.message;drawLab()}}
}
function drawLab(){
 const d=lab.data
 if(!d){labBox.replaceChildren(el('p',lab.lost?'The strategy lab could not be read. '+lab.lost:'Loading the strategy lab…'),...(lab.lost?[action('Try again',loadLab)]:[]));return}
 const top=el('div',''),acts=el('div',''),flip=el('button',d.on?'Switch off':'Switch on');top.className='host';acts.className='acts';flip.type='button';if(!d.on)flip.className='primary';flip.onclick=()=>labSwitch(!d.on,flip)
 const invalid=!!d.batch?.control,failed=!!lab.lost||d.last?.ok===false
 const stale=d.on&&!!d.last?.at&&Date.now()-Date.parse(d.last.at)>2*864e5
 const s=d.stages,active=(s.live||0)+(s.repeat||0)
 const title=failed?'Read failed':stale?'Last reading is stale':invalid?'Control failed':!d.on?'Off':d.running?'Reading files':s.yours?'Paper review due':active?'Following on paper':s.stopped?'Paper runs stopped':d.tried?'No rule passed the screen':'Waiting for valid data'
 const state=el('p',failed||stale?'Current evidence is inconclusive.':invalid?'This batch is invalid. Review why the control passed.':!d.tried?'No rule has been tried yet.':s.yours?'Review the evidence and decide whether to stop or continue on paper.':active?'Rules need independent forward observations before review.':'Review the completed paper screen.')
 const rules=el('details','');rules.append(el('summary','Paper test rules'),el('p','Four weeks and at least 300 paper trades are required for the first forward check. A repeat needs 600 fresh trades. Starting 1 March 2027 UTC, a rule below 2 cents per trade stops.'))
 const controls=el('details','');controls.append(el('summary','Reader settings'),el('p','The reader uses public price files. The first read is about 400 MB.'),acts)
 top.append(el('h3',title),el('p','Paper only · No orders or purchases'),state,rules,controls)
 if(d.last&&!d.last.ok)top.append(el('p','The last read, '+ago(d.last.at)+', failed. '+d.last.why+'.'))
 else if(d.last)top.append(el('p','Read '+ago(d.last.at)+'.'))
 if(d.batch?.end)top.append(el('p','Scored history through '+dayText(d.batch.end)+' · '+many(d.batch.days,'valid day')+'.'))
 acts.append(flip)
 const rows=[top]
 if(lab.lost)rows.unshift(el('p','Not updated, so this may be old. '+lab.lost),action('Try again',loadLab))
 if(!d.tried&&d.on&&d.last?.ok)rows.push(el('p','Rules are scored once '+d.needed+' days have results.'))
 else if(d.tried){
  const counts=el('div','');counts.className='host'
  counts.append(el('h3',many(d.tried,'rule')+' tried'),facts([['Stopped on the older days',s.screen||0],['Stopped at the locked check',s.locked||0],['Live on paper',(s.live||0)+(s.repeat||0)],['Stopped after going live',s.stopped||0],['Waiting for your decision',s.yours||0],
   ['Bar for a winner',d.bar+' (1.6 for a single try)'],['Made-up markets that passed',d.batch?.control??0]]),el('h3','Why rules stopped'),facts(Object.entries(d.reasons).sort((a,b)=>b[1]-a[1])))
  rows.push(counts)
  if(d.best.length&&!failed&&!stale&&!invalid){const list=el('div','');list.className='host';list.append(el('h3','The furthest along'),...d.best.map(labRow));rows.push(list)}
 }
 labBox.replaceChildren(...rows)
}
