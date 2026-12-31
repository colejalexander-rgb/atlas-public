// The retail arbitrage test, inside Income experiments (195-income.js), on the owner's own records (INCOME-02). Atlas does every sum, with the rules of experiments/lab.py, and words each
// answer. The page keeps what is being typed and times the lookup. It asks no marketplace for anything: the link is the owner's to press.
const resaleBox=el('div',''),resale={data:null,lost:'',read:'',asked:0,views:null,answer:'',open:new Set()}
resaleBox.id='resale'
const soldItems=words=>'https://www.ebay.com/sch/i.html?_nkw='+encodeURIComponent(words)+'&LH_Sold=1&LH_Complete=1'
const RESALE_COSTS=[['tax','Sales tax, %'],['shipping','Shipping, $'],['packaging','Packaging, $'],['travel','Travel, $'],['returns','Return allowance, $'],['handling','Handling minutes']]
const resaleName=i=>i.name||'Item without a name'
// ".70" and "8." are how a figure is often typed on a phone. Only the zero or the stray dot is put right.
const resaleFigure=v=>/^\.\d+$/.test(v)?'0'+v:/^\d+\.$/.test(v)?v.slice(0,-1):v
// api() gives a write no time limit. These can all be sent again safely, so after a while they are offered again.
function resaleWithin(asked){
 let timer;asked.catch(()=>{})
 return Promise.race([asked,new Promise((_,no)=>{timer=setTimeout(()=>no(Object.assign(Error('Atlas did not answer. Try again.'),{lost:true})),20000)})]).finally(()=>clearTimeout(timer))
}
// A write answers with the test as it now stands. One that something newer has overtaken is read again instead.
function resaleTook(r,mine){
 if(mine!==resale.asked||!r.view)return loadResale()
 resale.data=r.view;resale.lost='';resale.read=new Date().toLocaleTimeString();drawResale();showTag()
}
// Plain text fields: what is typed is sent as it is, and lab.py says what it cannot read.
function resaleField(box,label,mode,most=12,wide=false){
 const n=gigField(box,label,'text');if(mode)n.inputMode=mode;n.maxLength=most;n.autocomplete='off'
 if(wide)box.children[box.children.length-1].className='wide'
 return n
}
function resaleCount(i){
 const of=resale.data.limits.items,taken=i.taken?'Taken out. ':''
 return taken+(!i.finished?'Not counted until it is finished. Its lookup minutes already count.':!i.counts?'Finished after the first '+of+', so it does not count. Its lookup minutes still do.':(i.taken?'It still counts':'Counts')+' as item '+i.number+' of '+of+'.')
}
async function loadResale(){
 const current=session,mine=++resale.asked,old=()=>current!==session||mine!==resale.asked
 try{const d=await api('resale?today='+today(),undefined,false,10);if(old())return;if(!d.verdict)throw Error('Atlas sent nothing to show.');resale.data=d;resale.lost='';resale.read=new Date().toLocaleTimeString()}
 catch(e){if(old())return;resale.lost=e.message}
 drawResale();showTag()
}
// One form for a new item and for changing one. It is made once, so nothing typed is lost when the list is read again.
function resaleForm(){
 const f=gigForm('Check an item','Save item',send),n={},later=el('div',''),costs=el('details',''),extra=el('div',''),look=el('a','See what it sold for'),shops=el('datalist',''),close=el('button','Clear and close')
 n.name=resaleField(f.fields,'Item','',120,true)
 const l=el('label','Condition');n.condition=el('select','');n.condition.className='field';l.append(n.condition);f.fields.append(l)
 n.place=resaleField(f.fields,'Shop','',80);n.place.setAttribute?.('list','resale-shops');shops.id='resale-shops'
 n.price=resaleField(f.fields,'Price in the shop, $','decimal',12,true)
 look.className='look';look.target='_blank';look.rel='noopener noreferrer';look.referrerPolicy='no-referrer'
 later.className=extra.className='fields'
 n.sold_price=resaleField(later,'Low sold price with shipping, $','decimal')
 n.sold=resaleField(later,'Sold in 14 days','numeric')
 n.lookup=resaleField(later,'Lookup minutes','numeric',12,true)
 for(const [k,label] of RESALE_COSTS)n[k]=resaleField(extra,label,k==='handling'?'numeric':'decimal')
 costs.append(el('summary','Costs for this item'),extra);close.type='button'
 f.box.append(look,later,costs,shops);f.end();f.box.append(close);f.box.hidden=true
 const go=f.go,title=f.box.children[0]
 let id='',editing=null,started=0,running=false,typed=false,base=0,least=1,turn=0,asked=false,pressed=false,kept=false,sending=null
 // The lookup is timed from opening the form until saving, unless the minutes are corrected by hand. An item that is not
 // finished yet goes on from the minutes it has.
 const tick=()=>{if(running)n.lookup.value=String(base+Math.max(least,Math.ceil((Date.now()-started)/60000)))}
 const entries=()=>{const body={};for(const k in n)body[k]=['name','condition','place'].includes(k)?n[k].value.trim():resaleFigure(n[k].value.trim());return body}
 // An iPhone may reload Atlas while the lookup is open. So the press on the link also keeps a new item, as not finished:
 // the number sold is left out, so it cannot count before it is saved. It holds nothing up, and if it fails the form is as it was.
 // keepalive lets the request leave even if the phone suspends the page at once, which api() does not ask for.
 function keepDraft(){
  if(editing||go.ariaDisabled==='true')return
  const current=session,sent=id,mine=++resale.asked,body=entries()
  // Hours on the clock are not a lookup. They are left out here, and a save asks about them.
  if(running&&+body.lookup>30)body.lookup=''
  pressed=true;close.textContent='Close, keep in the list'
  sending=fetch('/v1/resale/items?today='+today(),{method:'POST',keepalive:true,cache:'no-store',headers:{Authorization:'Bearer '+credential,'Content-Type':'application/json'},
   body:JSON.stringify({...body,sold:'',id:sent,day:today(),turn:++turn,since:running?Math.floor(started/1000):null,request_id:crypto.randomUUID()})})
  .then(r=>{if(!r.ok)throw Error();return r.json()})
  sending.then(d=>{if(current!==session)return;if(sent===id)kept=true
   // An answer that comes after the form closed is not shown yet, so read again.
   if(mine===resale.asked)resaleTook(d,mine);else if(sent!==id&&!resale.data?.items.some(x=>x.id===sent))loadResale()})
  // A read that was on its way has been set aside for this, so read again.
  .catch(()=>{if(current!==session)return;if(sent===id&&!kept){pressed=false;close.textContent='Clear and close'}if(mine===resale.asked)loadResale()})
 }
 const link=()=>{
  const words=n.name.value.trim();look.ariaDisabled=String(!words)
  if(words){look.href=soldItems(words);look.removeAttribute?.('tabindex')}else{look.removeAttribute?.('href');look.tabIndex=0}
 }
 const nameFirst=()=>{f.said.textContent='Type the item first.';n.name.focus()}
 look.onclick=()=>{if(!n.name.value.trim())return nameFirst();tick();keepDraft()}
 // The keyboard's return key goes to the next field, so a half filled item is not saved by it.
 for(const k in n)n[k].enterKeyHint='next'
 f.box.onkeydown=e=>{
  if(e.key!=='Enter'||e.target.tagName!=='INPUT')return
  e.preventDefault()
  const order=[n.name,n.condition,n.place,n.price,n.sold_price,n.sold,n.lookup,...(costs.open?RESALE_COSTS.map(([k])=>n[k]):[]),go]
  order[order.indexOf(e.target)+1]?.focus()
 }
 look.onkeydown=e=>{if(e.key==='Enter'&&!n.name.value.trim()){e.preventDefault();nameFirst()}}
 f.box.oninput=e=>{typed=true;if(e.target===n.lookup)running=false;else tick();link();f.said.textContent=''}
 const shut=()=>{f.box.hidden=true;running=typed=false;id='';editing=null;for(const k in n)n[k].value='';drawResale()}
 // What the link kept, or a save that got no answer, may be in Atlas, so the list is read again and says so.
 close.onclick=async()=>{
  if(go.ariaDisabled==='true'){f.said.textContent='Still saving. Wait a moment.';return}
  // "Keep in the list" is not true until Atlas has answered the press. Until then the form keeps what was typed.
  if(pressed&&!kept){
   const current=session,form=id,gone=()=>current!==session||form!==id||go.ariaDisabled==='true'
   f.said.textContent='Keeping it. Wait a moment.'
   try{await resaleWithin(sending)}catch{
    if(gone())return
    pressed=false;close.textContent='Clear and close';f.said.textContent='Atlas did not answer, so this may not be in the list. Press Save item to try again, or Clear and close.';return
   }
   if(gone())return
  }
  const current=session,was=editing?'':id,linked=pressed;f.release();shut();resale.views.check.focus();await loadResale();if(current!==session)return
  const left=resale.data.items.find(x=>x.id===was)
  resale.views.told.textContent=left&&!left.finished?resaleName(left)+' is kept in the list as not finished. Press Change to finish it.':!left&&linked?'The item may take a moment to show in the list.':''
 }
 function open(i){
  // Opening another item never throws away what was typed.
  if(go.ariaDisabled==='true'){f.said.textContent='Still saving. Wait a moment.';return}
  if(!f.box.hidden&&typed){f.said.textContent='Save this item or close it first.';n.name.focus();return}
  f.release();typed=asked=pressed=kept=false;turn=0;sending=null;close.textContent='Clear and close';editing=i||null;id=i?i.id:'r-'+crypto.randomUUID()
  const from=i||resale.data.usual,was=i?.condition
  n.condition.replaceChildren(...['','New','Open box','Used','For parts',...(was&&!['New','Open box','Used','For parts'].includes(was)?[was]:[])].map(c=>{const o=el('option',c||'Choose');o.value=c;return o}))
  for(const k in n)n[k].value=i?i[k]:from[k]||''
  title.textContent=i?'Change '+resaleName(i):'Check an item';go.textContent=i?'Save change':'Save item'
  costs.open=RESALE_COSTS.some(([k])=>!n[k].value)
  // An item the link kept not long ago goes on from when its clock started, through a reload. Empty minutes stay empty.
  const recent=!!i&&!i.finished&&!!i.since&&Date.now()/1000-i.since<7200
  base=i&&!recent?+i.lookup||0:0;least=i&&!recent?0:1;started=recent?i.since*1000:Date.now()
  running=!i||recent||(!i.finished&&/^\d+$/.test(i.lookup));tick();link();resale.answer='';f.box.hidden=false;drawResale();n.name.focus()
 }
 async function send(){
  const current=session,item=editing,sent=id,timed=running
  tick();running=false   // a second try sends the same minutes
  // A form left open for hours would use up the test's lookup minutes without anyone noticing.
  const counted=+n.lookup.value-base
  if(timed&&!asked&&counted>30){asked=true;throw Error('The clock counted '+counted+' minutes for this lookup. Correct the lookup minutes, or save again to keep them.')}
  const body=entries(),mine=++resale.asked
  let r
  try{r=await resaleWithin(api((item?'resale/items/'+item.id:'resale/items')+'?today='+today(),item?{...body,revision:item.revision}:{...body,id:sent,day:today(),turn:++turn}))}
  catch(e){
   if(current!==session)return
   if(e.status!==409)loadResale()      // a read on its way was set aside for this save
   if(e.status===409&&item){
    await loadResale();const now=resale.data.items.find(x=>x.id===item.id);if(now)editing=now
    throw Error('This item has changed since it was opened, perhaps by your earlier try. Check it in the list, then save again to replace it with what is here.')
   }
   if(!e.lost)running=timed
   go.textContent='Try again'
   throw e.lost?Error('Atlas did not answer. What you typed is still here. Try again: it cannot be added twice.'):e
  }
  if(current!==session)return
  resale.answer=sent;shut();await resaleTook(r,mine);if(current!==session)return
  resale.views.answer.querySelector?.('.answer')?.focus()
 }
 return {box:f.box,open,tick,shops,
  // Usual costs saved while a new item is open fill the fields that are still empty.
  usual:u=>{if(!f.box.hidden&&!editing)for(const [k] of RESALE_COSTS)n[k].value||=u[k]}}
}
function resaleUsual(){
 const f=gigForm('Usual costs','Save usual costs',send),box=el('details',''),sum=el('summary',''),n={}
 for(const [k,label] of RESALE_COSTS)n[k]=resaleField(f.fields,label,k==='handling'?'numeric':'decimal')
 f.box.append(el('p','Each new item starts with these, and can differ. Type 0 for a cost you do not have. An empty one is not counted as zero.'));f.end()
 box.append(sum,f.box)
 let known=null,edited=false,first=true
 f.box.oninput=()=>{edited=true;f.said.textContent=''}
 async function send(){
  const current=session,body={revision:known};for(const k in n)body[k]=resaleFigure(n[k].value.trim())
  const mine=++resale.asked
  let r
  try{r=await resaleWithin(api('resale/usual?today='+today(),body))}
  catch(e){
   if(current!==session)throw e
   if(e.status!==409){loadResale();throw e}
   // What was typed stays. Only the revision is brought up to date, so that saving again replaces the others.
   await loadResale();known=resale.data.usual.revision
   throw Error('The usual costs were changed somewhere else, perhaps by your earlier try. What you typed is still here. Save again to keep it.')
  }
  if(current!==session)return
  edited=false;await resaleTook(r,mine);if(current!==session)return
  resale.views.form.usual(resale.data.usual)
  return 'Usual costs saved.'
 }
 box.draw=u=>{
  if(!edited&&u.revision!==known){known=u.revision;for(const k in n)n[k].value=u[k]}
  const missing=RESALE_COSTS.filter(([k])=>!u[k]).length
  sum.textContent='Usual costs'+(missing?': '+missing+' not set yet':'')
  if(first){first=false;box.open=!!missing}
 }
 return box
}
function resaleVerdict(d){
 const box=el('div',''),v=d.verdict,l=d.limits,bar=el('div',''),fill=el('i',''),big=el('strong',v.done+' of '+l.items+' items, '+v.passes+' passed, '+v.lookup+' of '+l.lookup_minutes+' minutes')
 box.className='host';big.className='big';bar.className='goal';bar.ariaHidden='true';fill.style.width=Math.min(100,v.done/l.items*100)+'%';bar.append(fill)
 const word=v.answer[0].toUpperCase()+v.answer.slice(1),said=el('p','');said.className='verdict';said.append(el('b',word+': '),v.why+'.')
 box.append(big,bar,said,el('p','Promising needs '+l.passes+' passes that pay $'+l.hourly_dollars+' an hour or more'+(v.passes?'. So far '+usd(v.hourly)+' an hour':'')+'. The test ends on '+l.end_date+'.'))
 return box
}
function resaleAnswer(i){
 const box=el('div',''),big=el('strong',i.headline);box.className='host answer';box.tabIndex=-1;big.className='big'
 box.append(el('h3',resaleName(i)),big,...i.reasons.map(t=>el('p',t+'.')),
  ...(i.finished?[facts([['If it sells for '+resale.data.less,i.low_says],['Selling fees',usd(i.fees)],['Sales tax','$'+i.tax_amount]])]:[]),el('p',resaleCount(i)))
 return box
}
function resaleRow(i){
 const row=item(resaleName(i),i.headline,[i.condition,i.place,i.price&&'$'+i.price+' in the shop',i.sold_price&&'sold for $'+i.sold_price,i.sold&&i.sold+' sold in 14 days'].filter(Boolean).join(' · '),
  i.passed?'':i.reasons.join('. ')+'.',resaleCount(i))
 const more=el('details',''),acts=el('div',''),change=el('button','Change'),take=el('button',i.taken?'Put back':'Take out'),typed=(v,unit='$')=>v===''?'empty':unit+v
 more.open=resale.open.has(i.id);more.ontoggle=()=>more.open?resale.open.add(i.id):resale.open.delete(i.id)
 more.append(el('summary','Figures'),facts([['Day',i.day],['Sales tax',typed(i.tax,'')+(i.tax===''?'':'%')+(i.tax_amount?' · $'+i.tax_amount:'')],
  ...RESALE_COSTS.slice(1,5).map(([k,label])=>[label.replace(', $',''),typed(i[k])]),['Handling minutes',typed(i.handling,'')],['Lookup minutes',typed(i.lookup,'')],
  ...(i.finished?[['Selling fees',usd(i.fees)],['Left',usd(i.left)],['If it sells for '+resale.data.less,i.low_says]]:[])]))
 acts.className='acts';change.type=take.type='button'
 change.ariaLabel='Change '+resaleName(i);take.ariaLabel=(i.taken?'Put back ':'Take out ')+resaleName(i)
 change.onclick=()=>{const v=resale.views;v.form.open(i);v.form.box.scrollIntoView?.({block:'nearest'})}
 take.onclick=async()=>{
  const current=session,v=resale.views,mine=++resale.asked;take.disabled=true;v.told.textContent=''
  try{const r=await resaleWithin(api('resale/items/'+i.id+'/taken?today='+today(),{taken:!i.taken},true));if(current!==session)return
   // The keyboard follows only if it is still here: the answer may come while another field is being typed in.
   const idle=[take,document.body,null].includes(document.activeElement)
   await resaleTook(r,mine);if(current!==session)return
   v.told.textContent=(i.taken?'Put back ':'Took out ')+resaleName(i)+'.'+(i.taken?'':' It still counts in the test.');if(idle)v.told.focus()}
  catch(e){if(current===session){v.told.textContent=e.message;take.disabled=false;loadResale()}}
 }
 acts.append(change,take);row.append(more,acts)
 return row
}
function drawResale(){
 const d=resale.data
 if(!d){resaleBox.replaceChildren(el('p',resale.lost?'Your retail arbitrage test could not be read. '+resale.lost:'Loading your retail arbitrage test…'),...(resale.lost?[action('Try again',loadResale)]:[]));return}
 let v=resale.views
 if(!v){
  v=resale.views={note:el('p',''),again:el('button','Read again'),top:el('div',''),answer:el('div',''),check:el('button','Check an item'),form:resaleForm(),usual:resaleUsual(),list:el('div',''),told:el('p','')}
  const split=el('div',''),left=el('div',''),right=el('div','')
  split.className='split';right.className='host';v.check.className='primary check';v.check.type='button';v.check.onclick=()=>v.form.open();v.told.role='status';v.told.tabIndex=-1;v.again.type='button';v.again.onclick=loadResale
  left.append(v.answer,v.check,v.form.box,v.usual);right.append(el('h3','Items'),v.told,v.list);split.append(left,right);resaleBox.replaceChildren(v.note,v.again,v.top,split)
 }
 v.note.textContent=resale.lost?'Read at '+resale.read+'. Not updated, so this may be old. '+resale.lost:'Your own records, kept in Atlas. Nothing is bought, and Atlas asks no shop or marketplace for anything.'
 v.again.hidden=!resale.lost
 v.top.replaceChildren(resaleVerdict(d))
 const answered=d.items.find(i=>i.id===resale.answer)
 v.answer.replaceChildren(...(answered?[resaleAnswer(answered)]:resale.answer&&resale.lost?[el('p','Saved. The answer could not be read yet.')]:[]))
 v.check.hidden=!v.form.box.hidden
 v.usual.draw(d.usual)
 v.form.shops.replaceChildren(...[...new Set(d.items.map(i=>i.place).filter(Boolean))].map(p=>{const o=el('option','');o.value=p;return o}))
 v.list.replaceChildren(...(d.items.length?d.items.map(resaleRow):[el('p','No items yet. In a shop, press Check an item.')]))
}
// Coming back from the lookup, and while the form stays open, the minutes move on.
setInterval(()=>resale.views?.form.tick(),5000)
document.addEventListener('visibilitychange',()=>resale.views?.form.tick())
function forgetResale(){resale.asked++;resaleBox.replaceChildren();Object.assign(resale,{data:null,read:'',lost:'',views:null,answer:'',open:new Set()})}
