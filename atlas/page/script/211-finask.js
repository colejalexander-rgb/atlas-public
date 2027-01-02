// The two things only the owner can say (FIN-18). Asked on How long the cash lasts until answered, changed there and from Settings.
const ASK={
 unlistedCards:{title:'Cards that leave purchases out',question:'Do any of your cards leave purchases out of the transaction list?',none:'None of them',empty:'None',note:'Atlas goes by the bank’s name, so two cards of one bank are answered together.'},
 neverBills:{title:'Repeating charges that are not bills',question:'Is any of these not a bill?',none:'All of these are bills',empty:'All are bills',note:'A tick takes every charge of that merchant out of Subscriptions and repeating charges.'}}
// No internal name of a setting is shown. A message of the figures that holds one says only that a setting cannot be read.
const finSettingName=t=>/^(words|profile|plan)(\.\w+)+( was not supplied)?$/.test(t)
const finPlain=t=>/\b(?:words|profile|plan)\.[a-zA-Z]|^(?:words|profile|plan) ha|^The (?:file has a setting|owner.s settings)/.test(t)?'One of your private settings cannot be read.':t
// What stands in place of a list of setting names.
function finMissing(names,here){
 if(!names.length)return []
 const asked=names.filter(n=>n.startsWith('plan.')).length,rest=names.length>asked
 return [el('p',rest?'Not known: some private settings that Atlas sorts your transactions with are missing. This page cannot add them yet.':'Not known: Atlas needs your answer to '+(asked>1?'two questions':'a question')+(here?' on this card.':' on the card How long the cash lasts.'))]
}
// The stored list, its readable words apart from the ones that cannot be read. Null when no list is stored.
function finHeld(setting){
 const held=fin.work?.own?.plan?.[setting]
 if(!Array.isArray(held))return null
 const good=[],bad=[]
 for(const w of held)try{FinanceFigures.parts.anyOf([w],setting);good.push(w)}catch{bad.push(String(w))}
 return {good,bad}
}
// The answer as it is stored, or null when there is none that the figures can use.
function finStored(setting){const held=finHeld(setting);return held&&!held.bad.length?held.good:null}
const finFits=(word,name)=>FinanceFigures.parts.anyOf([word],'name').test(name)
// What can be ticked, and the names that the settings cannot hold. Null when Atlas cannot list them.
function finChoices(setting){
 const parts=FinanceFigures.parts,choices=new Map(),cannot=[]
 if(setting==='unlistedCards'){
  for(const a of Object.values(fin.files['finance-data'].accounts)){
   if(a.subtype!=='credit_card'||a.closed)continue
   const bank=String(a.institution||''),word=parts.normalizeText(bank),name=flat(a.name||'A card')
   // The two places that read this list take the bank's name a little differently.
   if(!bank||!parts.canName(bank)||!finFits(word,bank.toLowerCase())){cannot.push(bank?name+' at '+flat(bank):name);continue}
   choices.set(word,{word,bank:flat(bank),name:flat(bank),cards:[...(choices.get(word)?.cards||[]),name]})
  }
  return {list:[...choices.values()].map(c=>({word:c.word,name:c.name,label:c.bank+' · '+c.cards.join(', ')})),cannot}
 }
 let found
 try{found=FinanceSubscriptions.subscriptions(fin.files,{...fin.work.own,plan:{...fin.work.own?.plan,neverBills:[]}},{now:fin.work.now}).subscriptions.value}catch{}
 if(!found)return null
 for(const c of found.listed)if(!c.entered)choices.set(c.key,[...(choices.get(c.key)||[]),c])
 const list=[]
 for(const [key,all] of choices){
  const name=flat(all[0].name)
  if(parts.canName(key))list.push({word:key,name,label:name+' · '+all.map(c=>dollars(c.amount)+' on '+dayText(c.last)).join(', ')});else cannot.push(name)
 }
 return {list,cannot}
}
// The boxes of one question. draft keeps what was ticked through a redraw, and words() gives what Save would store.
// A stored word also fits longer names that hold it. Such a box is ticked with the one that covers it, and says so.
function finTicks(setting,draft,choices=finChoices(setting)){
 const held=finHeld(setting),stored=held?.good||[],nodes=[],boxes=[]
 const box=(id,text,was)=>{const l=el('label',''),n=el('input','');l.className='tick';n.type='checkbox';n.checked=draft[id]??was;l.append(n,el('bdi',text));nodes.push(l);boxes.push(n);return n}
 if(!choices)return {nodes:[el('p','Atlas cannot list your repeating charges yet.')],boxes,words:null}
 if(held?.bad.length)nodes.push(el('p','Atlas cannot read this stored text, and saving takes it out: '+held.bad.map(flat).join(', ')+'.'))
 const covers=(a,b)=>a!==b&&finFits(a.word,b.word)
 const ticks=choices.list.map(c=>{
  const also=choices.list.filter(o=>covers(c,o)).map(o=>o.name)
  // A stored word that also fits a box covering this one was that box's tick, not this one's.
  const chosen=stored.some(w=>finFits(w,c.word)&&!choices.list.some(o=>covers(o,c)&&finFits(w,o.word)))
  return {c,id:'c:'+c.word,n:box('c:'+c.word,c.label+(also.length?' · a tick also covers '+also.join(', '):''),chosen)}
 })
 const own=new Map(ticks.map(t=>[t,t.n.checked]))
 const covered=t=>ticks.some(o=>o!==t&&own.get(o)&&covers(o.c,t.c))
 const sync=()=>{for(const t of ticks){const by=covered(t);t.n.disabled=by;t.n.checked=by||own.get(t)}}
 for(const t of ticks)t.n.onchange=()=>{own.set(t,t.n.checked);draft[t.id]=t.n.checked;sync()}
 sync()
 // A stored word that fits nothing shown here stays unless its box is cleared.
 const extra=stored.filter(w=>!choices.list.some(c=>finFits(w,c.word))).map(w=>{const n=box('w:'+w,'Also stored: '+flat(w),true);n.onchange=()=>{draft['w:'+w]=n.checked};return [w,n]})
 for(const name of choices.cannot)nodes.push(el('p','Atlas cannot store a choice for '+name+', because that name is too short or too general.'))
 if(!choices.list.length&&!choices.cannot.length)nodes.push(el('p',setting==='neverBills'?'Atlas found no repeating charge.':'Atlas found no open credit card.'))
 const words=()=>{
  const off=ticks.filter(t=>!t.n.checked).map(t=>t.c.word)
  const kept=[...stored.filter(w=>choices.list.some(c=>finFits(w,c.word))&&!off.some(word=>finFits(w,word))),...extra.filter(([,n])=>n.checked).map(([w])=>w)]
  return [...kept,...ticks.filter(t=>t.n.checked&&!covered(t)).map(t=>t.c.word).filter(word=>!kept.some(w=>finFits(w,word)))]
 }
 return {nodes,boxes,words}
}
const finAnswer=(setting,words)=>({op:'answer',setting,words}),ANSWERED='Saved your answer.'
function finQuestion(setting){
 const choices=finChoices(setting)
 // Where other settings are missing too, the card says that instead. Otherwise the question says why it has nothing to tick.
 if(!choices&&fin.work.plan.missing.some(n=>!n.startsWith('plan.')))return null
 const ask=ASK[setting],ticks=finTicks(setting,fin.ticks[setting]??={},choices),box=el('div',''),said=el('p',''),row=el('div','');box.className='ask';said.role='status';row.className='jobgo'
 box.append(el('h4',ask.question),el('p',ask.note),...ticks.nodes)
 if(!ticks.words){box.append(said);return box}
 const press=words=>finSend('change',{change:JSON.stringify(finAnswer(setting,words))},ANSWERED,'ask-'+setting,said)
 const none=finButton(ask.none,'',()=>press([]));fin.openers.set('ask-'+setting,none)
 if(ticks.boxes.length){const save=finButton('Save ticked','Save ticked: '+ask.question,()=>{const words=ticks.words();if(words.length)press(words);else said.textContent='Tick what applies first, or press “'+ask.none+'”.'});save.className='primary';row.append(save)}
 row.append(none);box.append(said,row)
 return box
}
function finAnswered(setting){
 const ask=ASK[setting],stored=finStored(setting),box=el('div',''),line=el('p',ask.title+': '+(stored.length?stored.map(flat).join(', '):ask.empty)+'.');box.className='ask';line.style.overflowWrap='anywhere'
 box.append(line,finEdit('ask-'+setting,'Change','Change: '+ask.title,({fields,draft,send})=>{
  const ticks=finTicks(setting,draft)
  fields.append(el('p',ask.question+' '+ask.note),...ticks.nodes)
  return {more:[[ask.none,finAnswer(setting,[]),ANSWERED]],read(){if(!ticks.words)throw Error('Atlas cannot list your repeating charges yet.');return [finAnswer(setting,ticks.words()),ANSWERED]}}
 }))
 return box
}
// The questions that wait, and the answers given, for the card How long the cash lasts. Without settings there is nothing to add them to.
function finAsks(){
 const waiting=[],answered=[]
 if(!fin.work?.own)return {waiting,answered}
 for(const setting of Object.keys(ASK))if(finStored(setting))answered.push(finAnswered(setting));else{const q=finQuestion(setting);if(q)waiting.push(q)}
 if(fin.data.edit?.undo?.what==='answer'){
  const said=el('p','');said.role='status'
  answered.push(finButton('Undo the last answer','',()=>finSend('undo',{},'Undone. It is as it was before.','undo',said)),said)
 }
 return {waiting,answered}
}
