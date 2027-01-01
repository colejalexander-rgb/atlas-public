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
 top.append(el('h3',d.running?'Reading and testing…':d.on?'On':'Off'),el('p','Tests many rules for buying weather contracts against past prices. Paper only: it never signs in, orders or pays.'))
 if(!d.on)top.append(el('p','When on, it reads the exchange’s public price files, about 400 MB the first time and a few MB a day after that.'))
 if(d.last&&!d.last.ok)top.append(el('p','The last read, '+ago(d.last.at)+', failed. '+d.last.why+'.'))
 else if(d.last)top.append(el('p','Read '+ago(d.last.at)+'.'))
 acts.append(flip);top.append(acts)
 const rows=[top]
 if(lab.lost)rows.unshift(el('p','Not updated, so this may be old. '+lab.lost),action('Try again',loadLab))
 if(!d.tried)rows.push(el('p',d.on&&d.last?.ok?'Not enough days with results yet. Rules are scored once there are '+d.needed+'.':'No rule has been tried yet.'))
 else{
  const s=d.stages,counts=el('div','');counts.className='host'
  counts.append(el('h3',many(d.tried,'rule')+' tried'),facts([['Stopped on the older days',s.screen||0],['Stopped at the locked check',s.locked||0],['Live on paper',(s.live||0)+(s.repeat||0)],['Stopped after going live',s.stopped||0],['Waiting for your decision',s.yours||0],
   ['Bar for a winner',d.bar+' (1.6 for a single try)'],['Made-up markets that passed',d.batch?.control??0]]),el('h3','Why rules stopped'),facts(Object.entries(d.reasons).sort((a,b)=>b[1]-a[1])))
  rows.push(counts)
  if(d.best.length){const list=el('div','');list.className='host';list.append(el('h3','The furthest along'),...d.best.map(labRow));rows.push(list)}
 }
 labBox.replaceChildren(...rows)
}
