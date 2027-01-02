// Food (FOOD-01): what can be cooked from what is there, the kitchen, and what to buy where. Atlas does every sum and puts the recipes in order:
// the page only shows and sends. Each answer to a change holds the whole page as it now stands, so a poor connection needs one answer and not two.
const foodBox=el('div',''),eat={shown:false,view:'Cook',data:null,lost:'',read:'',asked:0,views:null,open:new Set(),quick:false,easy:false,said:'',queue:Promise.resolve(),undoing:false,seen:new Set(),pending:new Map(),waiting:0,failed:[]}
foodBox.id='food'
const EATVIEWS=['Cook','Kitchen','Shopping','Settings'],EATPLACE={fridge:'Fridge',freezer:'Freezer',counter:'Counter',pantry:'Pantry'},CHOP=['no chopping','a little chopping','some chopping']
const foodOf=id=>eat.data.foods.find(f=>f.id===id),foodNamed=text=>{const t=text.trim().toLowerCase();return t?eat.data.foods.find(f=>f.name.toLowerCase()===t):null}
const inWords=names=>names.length<2?names.join(''):names.slice(0,-1).join(', ')+' and '+names.at(-1),foodSaid=f=>f.name.toLowerCase().replace(/^(.*), (canned|dry)$/,'$2 $1'),foodNames=ids=>inWords(ids.map(id=>foodSaid(foodOf(id))))
const foodFinds=(f,typed)=>typed.split(/\s+/).every(w=>f.name.toLowerCase().includes(w))
const foodHolds=()=>!!eat.data&&(eat.data.trips.length>0||eat.data.foods.some(f=>f.have||f.staple))
const foodHost=(title,...nodes)=>{const box=el('div','');box.className='host';box.append(el('h3',title),...nodes);return box}
// A button that keeps its place when its list is drawn again, because its label says what it is for.
function foodButton(text,label,run,pressed){const b=el('button',text);b.type='button';if(label)b.ariaLabel=label;if(pressed!==undefined)b.ariaPressed=String(pressed);b.onclick=run;return b}
async function loadFood(){
 const current=session,mine=++eat.asked,old=()=>current!==session||mine!==eat.asked
 try{const d=await api('food?today='+today(),undefined,false,10);if(old())return;if(!d.foods)throw Error('Atlas sent nothing to show.');foodTook(d)}
 catch(e){if(old())return;eat.lost=e.message;drawFood()}
 showTag()
}
function foodTook(view){eat.data=view;eat.lost='';eat.read=new Date().toLocaleTimeString();drawFood()}
// One change. What a read on its way would show is older than this, so it is set aside. An answer that got lost is asked for again by the same press.
async function sendFood(path,body){
 const current=session,mine=++eat.asked
 try{const r=await resaleWithin(api('food/'+path,{...body,today:today()}));if(current!==session)throw Error('Session ended');if(mine===eat.asked)foodTook(r.view);else loadFood();showTag();return r}
 catch(e){if(current===session&&mine===eat.asked)e.read=loadFood();throw e}
}
// A press in a list. Presses wait for each other, so that none is lost when several foods are tapped quickly. An undo is one at a time. When its
// answer gets lost, went tells from a new reading whether it arrived: what then stands on the button is another change.
function pressFood(path,body,say,went){
 const current=session
 if(path==='undo'){if(eat.undoing)return;eat.undoing=true}
 if(!eat.waiting++)eat.failed=[]
 return eat.queue=eat.queue.then(async()=>{
  if(current!==session)return
  try{const r=await sendFood(path,body);if(current===session)tellFood(eat.failed.length?eat.failed.join(' '):typeof say==='function'?say(r):say,!!eat.failed.length)}
  catch(e){if(current!==session)return;const what=body.food&&foodOf(body.food);eat.failed.push((what?what.name+' was not saved: ':'')+e.message);tellFood(eat.failed.join(' '),true);if(e.lost&&went&&e.read){await e.read;const said=current===session&&eat.data&&!eat.lost&&went(eat.data);if(said)tellFood(said)}}
  finally{if(current===session){eat.waiting--;if(path==='undo')eat.undoing=false;const p=eat.pending.get(body.food);if(path==='have'&&p&&!--p.n){eat.pending.delete(body.food);drawFood()}}}
 })
}
function tellFood(text,bad=false){const t=eat.views.told;t.textContent=text||'';t.className=bad?'told bad':'told'}
function goFood(name){eat.view=name;drawFood();tellFood('');return loadFood()}
function drawFood(){
 let v=eat.views
 if(!v){
  v=eat.views={tabs:el('div',''),note:el('p',''),again:foodButton('Read again','',loadFood),told:el('p',''),undo:foodButton('Undo','',()=>{const u=eat.data.undo;if(u)pressFood('undo',{seq:u.seq},r=>'Undone: '+foodSmall(r.said)+'.',d=>d.undo?.seq!==u.seq&&'Undone: '+foodSmall(u.said)+'.')}),line:el('div',''),body:el('div',''),names:el('datalist',''),stores:el('datalist','')}
  v.tabs.className='tabs apptabs';v.tabs.role='group';v.tabs.ariaLabel='Food';v.tabs.append(...EATVIEWS.map(name=>foodButton(name,'',()=>goFood(name))))
  v.told.role='status';v.told.tabIndex=-1;v.line.className='eatline';v.names.id='food-names';v.stores.id='food-stores';v.line.append(v.told,v.undo);foodBox.replaceChildren(v.tabs,v.note,v.again,v.line,v.body,v.names,v.stores)
 }
 for(const b of v.tabs.children)b.ariaCurrent=String(b.textContent===eat.view)
 const d=eat.data
 v.note.textContent=eat.lost?(d?'Read at '+eat.read+'. Not updated, so this may be old. ':'Your kitchen could not be read. ')+eat.lost:d?'':'Loading your kitchen…';v.note.hidden=!v.note.textContent;v.again.hidden=!eat.lost
 v.undo.hidden=!d?.undo;if(d?.undo){v.undo.textContent='Undo: '+foodSmall(d.undo.said);v.undo.title=d.undo.said}
 if(!d){v.body.replaceChildren();return}
 // Filled again only when they changed: an iPhone closes its suggestions otherwise.
 fillList(v.names,d.foods.map(f=>f.name));fillList(v.stores,d.stores)
 v.parts||={};const part=v.parts[eat.view]||=({Cook:cookView,Kitchen:kitchenView,Shopping:shopView,Settings:foodSettings})[eat.view]()
 if(v.body.firstChild!==part.box)v.body.replaceChildren(part.box)
 keepPlace(v.body,part.draw,v.told)
}
const foodSmall=t=>t[0].toLowerCase()+t.slice(1)
function fillList(list,values){const said=values.join('\n');if(list.said!==said){list.said=said;list.replaceChildren(...values.map(x=>option(x,'')))}}
function foldFood(key,title,...nodes){const n=el('details','');n.open=eat.open.has(key);n.ontoggle=()=>n.open?eat.open.add(key):eat.open.delete(key);n.append(el('summary',title),...nodes);return n}
function typedFood(box,label,list='food-names',most=60){const n=resaleField(box,label,'',most,true);n.setAttribute('list',list);n.enterKeyHint='next';return n}
// A form that opens with a press and closes when it is saved. What is typed in it stays while the lists are drawn again.
function foodForm(title,button,opener,send){
 const f=gigForm(title,button,async()=>{const current=session,said=await send();if(current===session&&said!==undefined){shut();tellFood(said)}}),close=foodButton('Clear and close','',()=>{if(f.go.ariaDisabled==='true'){f.said.textContent='Still saving. Wait a moment.';return}f.release();shut()})
 const shut=()=>{const held=f.box.contains(document.activeElement);f.box.hidden=true;f.box.reset?.();f.cleared?.();opener.hidden=false;if(held)opener.focus()}
 f.box.hidden=true;f.close=close;f.open=first=>{f.release();f.said.textContent='';f.box.hidden=false;opener.hidden=true;f.box.scrollIntoView?.({block:'nearest'});first.focus()}
 f.box.addEventListener('input',()=>{f.said.textContent=''})
 return f
}

// ─── Cook ───────────────────────────────────────────────────────────────────
const costWords=r=>r.cents==null?'cost unknown':(r.unknown?'at least ':r.about?'about ':'')+usd(r.cents)+' a serving'
function cookView(){
 const box=el('div',''),top=el('div',''),picks=el('div',''),quick=foodButton('15 minutes or less','',()=>{eat.quick=!eat.quick;drawFood()},false),easy=foodButton('No chopping','',()=>{eat.easy=!eat.easy;drawFood()},false),list=el('div',''),own=foodButton('Add my own recipe','',()=>openRecipe()),copy=foodButton('Copy my kitchen for an AI chat','',copyKitchen),acts=el('div','')
 const f=foodForm('Add a recipe','Save recipe',own,saveRecipe),n={};let editing=null,id=''
 n.name=resaleField(f.fields,'Name','',80,true);n.minutes=resaleField(f.fields,'Minutes','numeric',4);n.servings=resaleField(f.fields,'Servings','numeric',2)
 n.chop=choice(f.fields,'Chopping',...CHOP.map((t,i)=>[String(i),sentence(t)]));n.needs=longField(f.fields,'Ingredients, one on a line, such as 1 lb ground beef',4000);n.needs.rows=5;n.steps=longField(f.fields,'Steps, one on a line',8000);n.steps.rows=5;f.end();f.box.append(f.close)
 picks.className=acts.className='acts';picks.append(quick,easy);acts.append(own,copy);top.append(picks);list.className='dishes';box.append(top,list,acts,f.box)
 function openRecipe(r){
  if(!f.box.hidden){f.said.textContent='Save this recipe or close it first.';f.box.scrollIntoView?.({block:'nearest'});n.name.focus();return}
  editing=r||null;id=r?r.id:'own-'+crypto.randomUUID();f.box.children[0].textContent=r?'Change '+r.name:'Add a recipe'
  if(r){n.name.value=r.name;n.minutes.value=r.minutes;n.servings.value=r.servings;n.chop.value=String(r.chop);n.needs.value=r.uses.map(u=>u.text).join('\n');n.steps.value=r.steps.join('\n')}
  f.open(n.name)
 }
 async function saveRecipe(){
  if(!n.name.value.trim()){n.name.focus();throw Error('Name: type a name first.')}
  const minutes=wholeOf(n.minutes,4),servings=wholeOf(n.servings,2);if(!minutes){n.minutes.focus();throw Error('Minutes: type how long it takes.')}if(!servings){n.servings.focus();throw Error('Servings: type how many it feeds.')}
  if(!n.needs.value.trim()){n.needs.focus();throw Error('Ingredients: type at least one.')}
  const name=n.name.value.trim();await sendFood('recipes',{id,new:!editing,name,minutes,servings,chop:+n.chop.value,needs:n.needs.value,steps:n.steps.value});return 'Saved '+name+'.'
 }
 const draw=()=>{
  const d=eat.data,filled=d.foods.some(f=>f.have)
  quick.ariaPressed=String(eat.quick);easy.ariaPressed=String(eat.easy);picks.hidden=copy.hidden=!filled
  if(!filled){list.replaceChildren(foodHost('What can you cook?',el('p','Tap what is in your kitchen. Then Atlas shows what you can make from it, cheapest and easiest first.'),(b=>{b.className='primary';return b})(foodButton('Fill my kitchen','',()=>goFood('Kitchen')))));return}
  const fit=d.recipes.filter(r=>(!eat.quick||r.minutes<=15)&&(!eat.easy||!r.chop)),by=[fit.filter(r=>!r.missing.length),fit.filter(r=>r.missing.length===1),fit.filter(r=>r.missing.length>1)]
  const group=(title,rows,empty)=>{const g=el('section','');g.className='host';g.append(el('h3',title+' ('+rows.length+')'),...(rows.length?rows.map(dish):[el('p',empty)]));return g}
  const more=foldFood('more-dishes','More missing ('+by[2].length+')',...by[2].map(dish));more.className='host'
  list.replaceChildren(group('Ready to cook',by[0],eat.quick||eat.easy?'Nothing with these choices.':'Nothing yet. The next group needs one thing.'),group('One thing missing',by[1],'Nothing lacks just one thing.'),...(by[2].length?[more]:[]))
 }
 function dish(r){
  const n=el('details',''),sum=el('summary',''),standing=el('span',r.missing.length?'Needs '+foodNames(r.missing):'Ready'),acts=el('div',''),needs=el('ul',''),steps=el('ol','')
  n.className='dish';n.open=eat.open.has('dish '+r.id);n.ontoggle=()=>n.open?eat.open.add('dish '+r.id):eat.open.delete('dish '+r.id);standing.className='standing'+(r.missing.length?'':' good')
  sum.append(el('b',r.name+(r.favorite?' ★':'')),standing,el('small',[r.minutes+' min',CHOP[r.chop],costWords(r),r.kcal&&'about '+r.kcal+' kcal'].filter(Boolean).join(' · ')))
  needs.append(...r.uses.map(u=>{const f=u.food&&foodOf(u.food),li=el('li',u.text),say=[u.extra&&'can be left out',u.counted&&f&&(u.have?u.other&&'you have '+foodSaid(f):!u.extra&&'not there'),!f&&'Atlas does not know this one, so look yourself',!u.have&&!u.extra&&u.instead.length&&u.counted&&'or '+foodNames(u.instead)].filter(Boolean).join(', ')
   if(u.counted&&f&&!u.have&&!u.extra)li.className='gone';if(say)li.append(el('small',' '+say));return li}))
  steps.append(...r.steps.map(t=>el('li',t)))
  const press=(text,path,body,say)=>foodButton(text,text+': '+r.name,()=>pressFood(path,body,say))
  acts.className='acts'
  acts.append(...(r.missing.length?[press('Put what is missing on the list','recipes/want',{id:r.id},x=>'On your list: '+foodNames(x.foods)+'.')]:[]),press(r.favorite?'Not a favorite':'Favorite','recipes/mark',{id:r.id,what:r.favorite?'not favorite':'favorite'},r.favorite?r.name+' is no favorite any more.':r.name+' comes earlier from now on.'),
   press('Hide','recipes/mark',{id:r.id,what:'hidden'},r.name+' is hidden. Settings has it.'),...(r.own?[foodButton('Change','Change: '+r.name,()=>openRecipe(r)),press('Remove','recipes/remove',{id:r.id},'Removed '+r.name+'.')]:[]))
  n.append(sum,el('p',['For '+r.servings+(r.servings>1?' servings':' serving'),r.how,r.per_dollar&&'about '+r.per_dollar+' kcal for a dollar',r.unknown&&many(r.unknown,'price')+' or amount'+(r.unknown>1?'s':'')+' unknown'].filter(Boolean).join(' · ')),needs,...(r.steps.length?[steps]:[]),acts)
  return n
 }
 return {box,draw}
}
// For an AI chat of the owner's choice. Atlas only puts the text on the clipboard, and the owner decides where it goes.
async function copyKitchen(){
 const text='I have these foods: '+eat.data.foods.filter(f=>f.have).map(f=>f.name).join(', ')+'. Give me three cheap meals with little chopping and little effort that use mostly these. For each, list the amounts, the steps and anything I would have to buy.'
 try{await navigator.clipboard.writeText(text);tellFood('Copied. Paste it into the chat you like.')}catch{tellFood('This browser did not let Atlas copy.',true)}
}

// ─── Kitchen ────────────────────────────────────────────────────────────────
// A yes or no for each food. The owner keeps the amounts in their head.
function kitchenView(){
 const box=el('div',''),find=el('input',''),l=el('label','Find a food'),hint=el('p','Tap what you have. Tap it again when it is gone.'),groups=el('div',''),adds=el('div',''),own=el('div',''),opener=foodButton('Add a food of my own','',()=>openFood()),n={};let editing=null,id=''
 find.className='field';find.autocomplete='off';find.maxLength=60;find.type='search';l.append(find);find.oninput=()=>draw();adds.className='chips';groups.className='places'
 const f=foodForm('Add a food','Save food',opener,async()=>{
  const name=n.name.value.trim();if(!name){n.name.focus();throw Error('Name: type a name first.')}
  await sendFood('foods',{id,new:!editing,name,place:n.place.value,size:n.size.value.trim()});find.value='';drawFood();return 'Saved '+name+'.'
 })
 n.name=resaleField(f.fields,'Name','',60,true);n.place=choice(f.fields,'Where it is kept',...Object.entries(EATPLACE));n.size=resaleField(f.fields,'Usual package, such as 16 oz (optional)','',20,true);f.end();f.box.append(f.close)
 function openFood(x,name=''){
  if(!f.box.hidden){f.said.textContent='Save this food or close it first.';f.box.scrollIntoView?.({block:'nearest'});n.name.focus();return}
  editing=x||null;id=x?x.id:'own-'+crypto.randomUUID();f.box.children[0].textContent=x?'Change '+x.name:'Add a food';n.name.value=x?x.name:name;n.place.value=x?x.place:'pantry';n.size.value=x?x.usual:'';f.open(n.name)
 }
 box.append(foodHost('What do you have?',hint,l,adds),groups,opener,f.box,own)
 function chip(x){
  const b=foodButton(x.name,'I have: '+x.name,()=>{const have=b.ariaPressed!=='true';b.ariaPressed=String(have);eat.seen.add(x.id);eat.pending.set(x.id,{have,n:(eat.pending.get(x.id)?.n||0)+1});pressFood('have',{food:x.id,have},x.name+(have?' is there.':x.staple?' is gone. It is on your list.':' is gone.'))},eat.pending.get(x.id)?.have??x.have)
  return b
 }
 const draw=()=>{
  const d=eat.data,typed=find.value.trim().toLowerCase(),first=new Set(d.first)
  // The order is the same all the time, so that a food stays under the finger that tapped it.
  const shown=d.foods.filter(x=>typed?foodFinds(x,typed):x.have||x.staple||x.own||first.has(x.id)||eat.seen.has(x.id))
  groups.replaceChildren(...Object.entries(EATPLACE).map(([p,title])=>[title,shown.filter(x=>x.place===p)]).filter(([,rows])=>rows.length).map(([title,rows])=>{const chips=el('div','');chips.className='chips';chips.append(...rows.map(chip));return foodHost(title,chips)}))
  adds.replaceChildren(...(typed&&!foodNamed(typed)?[foodButton('Add “'+find.value.trim()+'”','',()=>openFood(null,find.value.trim()))]:[]),...(typed&&!shown.length?[el('p','Atlas does not know this one.')]:[]))
  const mine=d.foods.filter(x=>x.own),fold=foldFood('own foods','Your own foods ('+mine.length+')',...mine.map(x=>{const r=item(x.name,'');r.append(foodButton('Change','Change: '+x.name,()=>openFood(x)));return r}));fold.className='host'
  own.replaceChildren(...(mine.length?[fold]:[]))
 }
 return {box,draw}
}

// ─── Shopping ───────────────────────────────────────────────────────────────
function shopView(){
 const box=el('div',''),split=el('div',''),left=el('div',''),right=el('div',''),list=el('div',''),staples=el('div',''),trips=el('div',''),answer=el('div','')
 const add=gigForm('Put something on the list','Add',async()=>{const f=foodNamed(want.value);if(!f){want.focus();throw Error(want.value.trim()?'Atlas does not know “'+want.value.trim()+'”. Add it under Kitchen first.':'Type a food first.')}await sendFood('mark',{food:f.id,what:'wanted'});want.value='';tellFood(f.name+' is on your list.')}),want=typedFood(add.fields,'Food');add.end()
 const receipt=receiptForm(),check=priceForm(answer);const acts=el('div','');acts.className='acts';acts.append(receipt.opener,check.opener,foodButton('Whole list in Shopping','',()=>goApp('Shopping')));split.className='split';left.append(list);right.append(add.box,staples,trips);split.append(left,right);box.append(acts,receipt.box,check.box,answer,split)
 const draw=()=>{
  const d=eat.data,wanted=d.shopping.map(foodOf),stores=[...new Set(wanted.map(f=>f.best?.store||''))].sort((a,b)=>!a-!b||a.localeCompare(b)),o=d.one_stop
  const line=f=>{const r=item(f.name,f.best?(f.best.assumed?'about ':'')+usd(f.best.usual_cents):'no price yet',f.best?'for '+f.usual+', last seen '+dayText(f.best.day):''),acts=el('div','');acts.className='acts'
   acts.append(foodButton('Got it','Got it: '+f.name,()=>pressFood('have',{food:f.id,have:true},f.name+' is in the kitchen.')),...(f.wanted?[foodButton('Take off','Take off: '+f.name,()=>pressFood('mark',{food:f.id,what:'not wanted'},f.staple&&!f.have?f.name+' stays, because it is a staple and you do not have it.':f.name+' is off your list.'))]:[]));r.append(acts);return r}
  list.replaceChildren(foodHost('To buy ('+wanted.length+')',...(wanted.length?stores.flatMap(s=>[...(stores.length>1||s?[el('h4',s?'Cheapest at '+s:'No store known yet')]:[]),...wanted.filter(f=>(f.best?.store||'')===s).map(line)]):[el('p','Nothing to buy. Staples come here by themselves when they are not there.')]),
   ...(o?[(p=>{p.className='stop';return p})(el('p','For the '+o.foods+' with known prices: '+usd(o.split_cents)+' in '+many(o.stores,'store')+(o.store?', or '+usd(o.cents)+' all at '+o.store+'. The extra stops save '+usd(o.cents-o.split_cents)+'.':'. No single store has a price for all of them.')))]:[])))
  const some=d.foods.filter(f=>f.staple||f.have||d.first.includes(f.id)),on=d.foods.filter(f=>f.staple).length,chips=el('div','');chips.className='chips'
  chips.append(...some.map(f=>foodButton(f.name,'Staple: '+f.name,()=>pressFood('mark',{food:f.id,what:f.staple?'not staple':'staple'},f.name+(f.staple?' is no staple any more.':' is a staple.')),f.staple)))
  const fold=foldFood('staples','Staples ('+on+')',el('p','What you always want in the house. About 20 is plenty.'),chips);fold.className='host';staples.replaceChildren(fold)
  trips.replaceChildren(...(d.trips.length?[(n=>{n.className='host';return n})(foldFood('trips','Receipts ('+d.trips.length+')',...d.trips.map(t=>{const r=item(t.store||'Store not noted',usd(t.cents),dayText(t.day)+' · '+many(t.rows,'food'));r.append(foodButton('Remove','Remove the receipt of '+t.day+(t.store?' from '+t.store:'')+', '+usd(t.cents),()=>pressFood('trips/remove',{id:t.id},'The receipt and its prices are out. Your kitchen stays as it is.')));return r})))]:[]))
  receipt.draw()
 }
 return {box,draw}
}
const JUDGED={lowest:'Lowest price so far',good:'Good price',usual:'Usual price',high:'High price',unknown:'Too early to say'}
function priceForm(answer){
 const opener=foodButton('Check a price in the shop','',()=>{answer.replaceChildren();if(!n.store.value)n.store.value=last;f.open(n.food)}),n={};let id='',last='',sent=''
 const f=foodForm('Check a price','Check',opener,async()=>{
  const x=foodNamed(n.food.value);if(!x){n.food.focus();throw Error(n.food.value.trim()?'Atlas does not know “'+n.food.value.trim()+'”. Add it under Kitchen first.':'Food: type what it is.')}
  const cents=centsOf(n.price,0);if(!cents){n.price.focus();throw Error('Price: enter dollars, such as 2.49.')}
  const body={food:x.id,cents,size:n.size.value.trim(),store:n.store.value.trim()},now=JSON.stringify(body);if(now!==sent){id='p-'+crypto.randomUUID();sent=now}
  const r=await sendFood('price',{id,...body});last=body.store;sent=''
  const big=el('strong',JUDGED[r.word]),host=foodHost(r.name+', '+usd(r.cents)+' for '+(r.assumed?'about ':'')+r.size,big);big.className='big '+(r.word==='high'?'high':['lowest','good'].includes(r.word)?'good':'')
  host.append(el('p',r.word==='unknown'?'Atlas has '+many(r.known,'earlier price')+' for it and needs three.':'For this size you usually pay '+usd(r.usual_cents)+', and the best was '+usd(r.best_cents)+'.'),...(r.how_many?[el('p',r.how_many>1?'Worth buying '+r.how_many+': you would use them before they go bad, within two months.':'One is enough for now.')]:[]));answer.replaceChildren(host);return 'The price is kept.'
 })
 n.food=typedFood(f.fields,'Food');n.price=resaleField(f.fields,'Price, $','decimal',9);n.size=resaleField(f.fields,'Size, such as 16 oz','',20);n.store=typedFood(f.fields,'Store (optional)','food-stores',40);f.end();f.box.append(f.close)
 n.food.addEventListener('input',()=>{const x=foodNamed(n.food.value);n.size.placeholder=x?x.usual:''})
 return {opener,box:f.box}
}
function receiptForm(){
 const opener=foodButton('Add a receipt','',()=>{f.open(text)}),rows=el('div',''),told=el('p',''),extra=el('button','Add a row'),text=el('textarea',''),read=el('button','Read it');let id='',again=false,held=[]
 opener.className='primary'
 const f=foodForm('Add a receipt','Save receipt',opener,async()=>{
  if(!held.length){text.focus();throw Error('Read a receipt or add a row first.')}
  const body=held.map(r=>r.read());if(!body.some(r=>!r.skip)){throw Error('No row is food.')}
  const store=n.store.value.trim();if(!n.day.value){n.day.focus();throw Error('Day: choose the day of the receipt.')}
  id||='t-'+crypto.randomUUID()
  try{const r=await sendFood('trips',{id,day:n.day.value,store,rows:body,again});return r.late?'Saved the prices. The receipt is over a week old, so your kitchen stays as it is.':'Saved. '+many(r.foods,'food')+' came in, and Atlas has the prices.'}
  catch(e){if(e.status===409&&/Press Save again/.test(e.message))again=true;throw e}
 }),n={}
 const l=el('label','Text of the receipt');l.className='wide';text.className='field';text.rows=4;text.maxLength=20000;text.spellcheck=false;text.autocomplete='off';l.append(text);read.type=extra.type='button';told.role='status'
 const how=el('p','On an iPhone, tap the box, choose Scan Text and hold the camera over the receipt. The picture stays on your phone. You can also paste text, or add rows by hand.')
 f.fields.before(how);f.fields.append(l,read);read.className='wide';n.store=typedFood(f.fields,'Store (optional)','food-stores',40);n.day=resaleField(f.fields,'Day','',10);n.day.type='date';n.day.value=today();told.tabIndex=-1;f.box.append(told,rows,extra);f.end();f.box.append(f.close)
 f.cleared=()=>{held=[];rows.replaceChildren();told.textContent='';id='';again=false;n.day.value=today()}
 f.box.addEventListener('input',()=>{again=false})
 extra.onclick=()=>{const r=receiptRow({label:'',cents:null,qty:1,size:'',food:null,skip:false,sure:false},drop);held.push(r);rows.append(r.box);r.first.focus()}
 const drop=r=>{held=held.filter(x=>x!==r);r.box.remove();extra.focus()}
 let asked=0
 read.onclick=async()=>{
  if(!text.value.trim()){text.focus();told.textContent='There is no text yet.';return}
  const current=session,mine=++asked;told.textContent='Reading…'
  let r;try{r=await api('food/read',{text:text.value,today:today()},true,15)}catch(e){if(current===session&&mine===asked)told.textContent=e.message;return}
  if(current!==session||mine!==asked||f.box.hidden)return
  // Rows that were worked on stay as they are, also when the text is read again.
  const kept=held.filter(h=>h.touched);held=r.rows.map(x=>{const at=kept.findIndex(h=>h.label&&h.label===x.label);return at<0?receiptRow(x,drop):kept.splice(at,1)[0]}).concat(kept.filter(h=>!h.label));rows.replaceChildren(...held.map(x=>x.box));if(r.store)n.store.value=r.store;if(r.day)n.day.value=r.day;again=false
  const unsure=r.rows.filter(x=>!x.sure&&x.food).length,open=r.rows.filter(x=>!x.food&&!x.skip).length
  told.textContent=!r.rows.length?'No prices were found in this text. Try again with the whole receipt in view, or add rows by hand.':[many(r.rows.length,'row')+' read.',unsure&&many(unsure,'match','matches')+' guessed: look them over.',open&&many(open,'row')+' to name, or to mark as not food.',r.uneven&&'The names and the prices came in two columns that did not match, so a price may stand at the wrong food. Check each one.',!r.day&&'No day was found, so check it.',r.differs===null?'':r.uneven&&!r.differs?'':r.differs?'The rows add up to '+usd(Math.abs(r.differs))+(r.differs>0?' more':' less')+' than the receipt says, so check the prices.':'The rows add up to the receipt.',r.left.length&&'Without a price: '+r.left.join(', ')+'.',r.more&&many(r.more,'more row')+' did not fit.'].filter(Boolean).join(' ')
 }
 return {opener,box:f.box,draw:()=>held.forEach(r=>r.draw())}
}
// One line of a receipt. What Atlas already knows is closed, and what it does not know is open.
function receiptRow(x,drop){
 const box=el('details',''),sum=el('summary',''),fields=el('div',''),l=el('label',''),skip=el('input',''),out=el('button','Remove this row');fields.className='fields';box.className='bought';box.open=!x.food&&!x.skip
 const food=typedFood(fields,'What it is'),price=resaleField(fields,'Price, $','decimal',9),qty=resaleField(fields,'How many','numeric',2),size=resaleField(fields,'Size of one (optional)','',20,true)
 skip.type='checkbox';skip.checked=!!x.skip;l.className='tick wide';l.append(skip,'Not food');out.type='button';fields.append(l,out);food.value=x.food?foodOf(x.food)?.name||'':'';price.value=inDollars(x.cents);qty.value=x.qty;size.value=x.size
 const draw=()=>{const f=foodNamed(food.value);size.placeholder=f?f.usual:'';sum.replaceChildren(el('b',skip.checked?'Not food':food.value.trim()?food.value.trim()+(f?'':' (new)'):'What is this?'),el('span',price.value?'$'+price.value:''),el('small',[x.label,qty.value>1&&qty.value+' of them',size.value,!skip.checked&&food.value===(x.food&&foodOf(x.food)?.name)&&!x.sure&&'guessed'].filter(Boolean).join(' · ')));box.classList.toggle('open-question',!skip.checked&&!food.value.trim())}
 box.append(sum,fields);box.addEventListener('input',()=>{me.touched=true;draw()});skip.onchange=()=>{me.touched=true;draw()}
 const me={box,draw,first:food,label:x.label,touched:!x.label,read(){
  const shown=n=>{box.open=true;n.focus()},f=foodNamed(food.value),label=x.label||food.value.trim();let cents,many
  if(skip.checked){try{return {label,cents:centsOf(price,0)??0,skip:true}}catch(e){shown(price);throw e}}
  if(!food.value.trim()){shown(food);throw Error((x.label||'A row')+': type what it is, or tick Not food.')}
  box.open=box.open||!price.value.trim();cents=centsOf(price,0);if(cents==null){shown(price);throw Error(food.value+': type the price.')}many=wholeOf(qty,2)||1
  return {label,cents,qty:many,size:size.value.trim(),food:f?f.id:null,name:f?'':food.value.trim()}
 }}
 out.onclick=()=>drop(me);draw();return me
}

// ─── Settings ───────────────────────────────────────────────────────────────
function foodSettings(){
 const box=el('div',''),names=el('div',''),hidden=el('div',''),split=el('div','');split.className='split';split.append(names,hidden);box.append(atlasSettingsLink('Food'),split)
 const draw=()=>{
  const d=eat.data
  names.replaceChildren(foodHost('Names on receipts ('+d.names.length+')',el('p','What you matched once is matched by itself. Forget a wrong one and Atlas asks again.'),...d.names.map(n=>{const r=item(n.label,n.food?foodOf(n.food)?.name||'gone':'not food',n.size);r.append(foodButton('Forget','Forget: '+n.label,()=>pressFood('names/forget',{id:n.id},'Forgot '+n.label+'.')));return r})))
  hidden.replaceChildren(foodHost('Hidden recipes ('+d.hidden.length+')',...(d.hidden.length?d.hidden.map(h=>{const r=item(h.name,'');r.append(foodButton('Show again','Show again: '+h.name,()=>pressFood('recipes/mark',{id:h.id,what:'shown'},h.name+' is back.')));return r}):[el('p','None.')])),
   foodHost('What the figures mean',el('p','Calories are rough, general figures. They are no health advice, and Atlas does not check for allergies.'),el('p','Prices are your own, from receipts and shelves of the last year. Atlas asks no shop, and buys nothing.')))
 }
 return {box,draw}
}
function forgetFood(){eat.asked++;foodBox.replaceChildren();Object.assign(eat,{shown:false,view:'Cook',data:null,lost:'',read:'',views:null,open:new Set(),quick:false,easy:false,queue:Promise.resolve(),undoing:false,seen:new Set(),pending:new Map(),waiting:0,failed:[]})}
