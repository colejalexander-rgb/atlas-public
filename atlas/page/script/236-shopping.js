// Shopping (SHOP-01): the owner's shops, one list that holds Food's, and what was paid where. Atlas does every sum and asks no shop.
// A search link is opened by this browser when it is pressed, and by nothing else. Food's rows are ticked in Food.
const buyBox=el('div',''),buy={shown:false,view:'List',data:null,lost:'',asked:0,views:null,open:new Set(),queue:Promise.resolve(),foodUndo:null,undoing:false}
buyBox.id='shopping'
const BUYVIEWS=['List','Prices','Shops','Settings']
const buyShop=id=>buy.data.shops.find(s=>s.id===id),buyFood=name=>{const t=name.trim().toLowerCase();return buy.data.foods.find(f=>f.name.toLowerCase()===t)}
const buyPaid=p=>usd(p.cents)+(p.size?' for '+p.size:'')+' at '+p.store+', '+dayText(p.day)
const buyLines=price=>price?['Paid '+buyPaid(price.last),price.best&&(price.best.store!==price.last.store||price.best.cents!==price.last.cents)?'Cheapest '+buyPaid(price.best):'']:['No price yet']
function buyLink(url,text){let host;try{host=new URL(url).host}catch{return el('p',text+': this link cannot be read.')}const a=el('a',text+' ('+host+')');a.href=url;a.target='_blank';a.rel='noopener noreferrer';a.className='out';return a}
const buyActs=(...nodes)=>{const box=el('div','');box.className='acts';box.append(...nodes);return box}
function buyFold(key,title,...nodes){const n=el('details','');n.open=buy.open.has(key);n.ontoggle=()=>n.open?buy.open.add(key):buy.open.delete(key);n.append(el('summary',title),...nodes);return n}
async function loadBuy(){
 const current=session,mine=++buy.asked,old=()=>current!==session||mine!==buy.asked
 try{const d=await api('shops?today='+today(),undefined,false,10);if(old())return;if(!d.shops)throw Error('Atlas sent nothing to show.');buyTook(d)}
 catch(e){if(old())return;buy.lost=e.message;drawBuy()}
 showTag()
}
// Food's undo is offered only while its last change is still the one made here.
function buyTook(view){buy.data=view;buy.lost='';if(buy.foodUndo&&view.food_undo?.seq!==buy.foodUndo.seq)buy.foodUndo=null;drawBuy()}
function tellBuy(text,bad=false){const t=buy.views.told;t.textContent=text||'';t.className=bad?'told bad':'told'}
async function sendBuy(path,body){
 const current=session,mine=++buy.asked,r=await resaleWithin(api('shops/'+path,{...body,today:today()}))
 if(current!==session)throw Error('Session ended')
 buy.foodUndo=null;if(mine===buy.asked)buyTook(r.view);else loadBuy()
 return r
}
// What is about food is Food's to keep: it is said to Food, and the list is read again.
async function sendBuyFood(path,body){
 const current=session,r=await resaleWithin(api('food/'+path,{...body,today:today()}))
 if(current!==session)throw Error('Session ended')
 buy.foodUndo=path==='undo'?null:r.view.undo;await loadBuy();return r
}
// A press in the list. Presses wait for each other, so that none is lost.
function pressBuy(send,say){
 const current=session
 return buy.queue=buy.queue.then(async()=>{
  if(current!==session)return
  try{await send();if(current===session)tellBuy(say)}catch(e){if(current===session){tellBuy(e.message,true);if(e.lost||[404,409].includes(e.status))loadBuy()}}
 })
}
// One undo at a time. When its answer is lost, a new reading tells whether it arrived: another change then stands on the button.
function undoBuy(){
 const current=session,food=buy.foodUndo,u=food||buy.data.undo;if(!u||buy.undoing)return
 buy.undoing=true
 return buy.queue=buy.queue.then(async()=>{
  if(current!==session)return
  try{await(food?sendBuyFood:sendBuy)('undo',{seq:u.seq});if(current===session)tellBuy('Undone: '+u.said+'.')}
  catch(e){if(current!==session)return;tellBuy(e.message,true);await loadBuy();if(current===session&&e.lost&&buy.data&&!buy.lost&&(food?buy.data.food_undo:buy.data.undo)?.seq!==u.seq)tellBuy('Undone: '+u.said+'.')}
  finally{if(current===session)buy.undoing=false}
 })
}
function goBuy(name){buy.view=name;drawBuy();tellBuy('');return loadBuy()}
function drawBuy(){
 let v=buy.views
 if(!v){
  v=buy.views={tabs:el('div',''),note:el('p',''),again:foodButton('Read again','',loadBuy),line:el('div',''),told:el('p',''),body:el('div',''),names:el('datalist',''),stores:el('datalist',''),
   undo:foodButton('Undo','',undoBuy)}
  v.tabs.className='tabs apptabs';v.tabs.role='group';v.tabs.ariaLabel='Shopping';v.tabs.append(...BUYVIEWS.map(name=>foodButton(name,'',()=>goBuy(name))))
  v.told.role='status';v.told.tabIndex=-1;v.line.className='buyline';v.names.id='buy-names';v.stores.id='buy-stores';v.line.append(v.told,v.undo);buyBox.replaceChildren(v.tabs,v.note,v.again,v.line,v.body,v.names,v.stores)
 }
 for(const b of v.tabs.children)b.ariaCurrent=String(b.textContent===buy.view)
 const d=buy.data,u=buy.foodUndo||d?.undo
 v.note.textContent=buy.lost?(d?'Not updated, so this may be old. ':'Your list could not be read. ')+buy.lost:d?'':'Loading your list…';v.note.hidden=!v.note.textContent;v.again.hidden=!buy.lost
 v.undo.hidden=!u;if(u)v.undo.textContent='Undo: '+u.said
 if(!d){v.body.replaceChildren();return}
 fillList(v.names,[...d.foods.map(f=>f.name),...d.things.map(t=>t.name)]);fillList(v.stores,d.stores)
 v.parts||={};const part=v.parts[buy.view]||=({List:buyList,Prices:buyPrices,Shops:buyShops,Settings:buySettings})[buy.view]()
 if(v.body.firstChild!==part.box)v.body.replaceChildren(part.box)
 keepPlace(v.body,part.draw,v.told)
}
// A form that opens with a press and closes when it is saved. What is typed in it stays while the list is drawn again.
function buyForm(title,button,opener,send){
 const f=gigForm(title,button,async()=>{const current=session,said=await send();if(current===session&&said!==undefined){shut();tellBuy(said)}}),close=foodButton('Clear and close','',()=>{if(f.go.ariaDisabled==='true'){f.said.textContent='Still saving. Wait a moment.';return}f.release();shut()})
 const shut=()=>{const held=f.box.contains(document.activeElement);f.box.hidden=true;f.box.reset?.();f.cleared?.();opener.hidden=false;if(held)opener.focus()}
 f.box.hidden=true;f.close=close;f.open=first=>{f.release();f.said.textContent='';f.box.hidden=false;opener.hidden=true;f.box.scrollIntoView?.({block:'nearest'});first.focus()}
 f.box.addEventListener('input',()=>{f.said.textContent=''})
 return f
}
function buyTyped(box,label,list,most){const n=resaleField(box,label,'',most,true);if(list)n.setAttribute('list',list);return n}
const buyPick=()=>[['','No shop yet'],...buy.data.shops.map(s=>[s.id,s.name])]
function buyOptions(n,rows){const said=JSON.stringify(rows);if(n.said_!==said){const was=n.value;n.said_=said;n.replaceChildren(...rows.map(([v,t])=>option(v,t)));n.value=rows.some(([v])=>v===was)?was:''}}

// ─── The list ───────────────────────────────────────────────────────────────
function buyList(){
 const box=el('div',''),list=el('div',''),n={};let id='',sent=''
 const add=gigForm('Put something on the list','Add',async()=>{
  const name=n.name.value.trim(),shop=n.shop.value;if(!name){n.name.focus();throw Error('What: type what to buy.')}
  const food=buyFood(name)
  if(food){await sendBuyFood('mark',{food:food.id,what:'wanted'});if(shop)await sendBuy('place',{id:food.id,food:true,shop})}
  else{const body={name,shop,note:n.note.value.trim()},now=JSON.stringify(body);if(now!==sent){id='i-'+crypto.randomUUID();sent=now}await sendBuy('items',{id,...body});sent=''}
  n.name.value=n.note.value='';tellBuy((food?food.name:name)+' is on your list.')
 })
 n.name=buyTyped(add.fields,'What','buy-names',80);n.shop=choice(add.fields,'Buy at',['','No shop yet']);n.note=buyTyped(add.fields,'Note (optional)','',120);add.end()
 box.append(add.box,list)
 const row=x=>{
  const r=item(x.name,x.price?usd((x.price.best||x.price.last).cents):'',...buyLines(x.price),x.note,x.food&&x.staple&&!x.have?'A staple you are out of':''),shop=x.shop&&buyShop(x.shop),more=[]
  const got=async()=>{if(!x.food)return sendBuy('items/remove',{id:x.id});await sendBuyFood('have',{food:x.id,have:true});if(x.item)await sendBuy('items/remove',{id:x.item})}
  const off=async()=>{if(!x.food)return sendBuy('items/remove',{id:x.id});if(x.wanted)await sendBuyFood('mark',{food:x.id,what:'not wanted'});if(x.item)await sendBuy('items/remove',{id:x.item})}
  const move=el('select',''),l=el('label','Buy '+x.name+' at');move.className='field';move.append(...buyPick().map(([v,t])=>option(v,t)));move.value=x.shop;l.append(move)
  move.onchange=()=>pressBuy(()=>sendBuy('place',{id:x.id,food:!!x.food,shop:move.value}),x.name+' moved.')
  const finds=buy.data.shops.filter(s=>s.search&&(!shop||s.id===shop.id)).map(s=>buyLink(s.search.replaceAll('{q}',encodeURIComponent(x.name)),'Find at '+s.name))
  more.push(...finds,l,buyActs(foodButton('Add a price','Add a price: '+x.name,()=>{buy.price={name:x.name,store:shop?.name||''};goBuy('Prices')}),
   ...(x.food&&!x.wanted&&!x.item?[]:[foodButton('Take off','Take off: '+x.name,()=>pressBuy(off,x.food&&x.staple&&!x.have?x.name+' stays, because it is a staple and you do not have it.':x.name+' is off your list.'))])))
  const fold=buyFold('row '+x.id,'Find or change',...more);fold.ontoggle=()=>fold.open?buy.open.add('row '+x.id):buy.open.delete('row '+x.id);fold.querySelector?.('summary')?.setAttribute('aria-label','Find or change: '+x.name)
  r.append(buyActs(foodButton('Got it','Got it: '+x.name,()=>pressBuy(got,x.food?x.name+' is in the kitchen.':x.name+' is off your list.'))),fold)
  return r
 }
 const draw=()=>{
  const d=buy.data,all=[...d.food.map(f=>({...f,food:true})),...d.items];buyOptions(n.shop,buyPick())
  const groups=[...d.shops,{id:'',name:'No shop yet'}].map(s=>[s,all.filter(x=>x.shop===s.id)]).filter(([,rows])=>rows.length)
  list.replaceChildren(...(groups.length?groups.map(([s,rows])=>foodHost(s.name+' ('+rows.length+')',...(s.link?[buyLink(s.link,'Open '+s.name)]:[]),...rows.map(row))):[foodHost('Nothing to buy',el('p',d.shops.length?'What you add here, and what Food says to buy, shows here.':'What you add here, and what Food says to buy, shows here. Add your shops under Shops.'))]))
 }
 return {box,draw}
}

// ─── Prices ─────────────────────────────────────────────────────────────────
function buyPrices(){
 const box=el('div',''),one=priceOne(),paste=pricePaste(),opens=buyActs(one.opener,paste.opener),list=el('div','');box.append(opens,one.box,paste.box,list)
 const draw=()=>{
  const d=buy.data
  const things=d.things.map(t=>{const n=item(t.name,usd((t.best||t.last).cents),...buyLines(t));n.append(buyFold('thing '+t.name,'Every price of '+t.name,...t.rows.map(p=>{const r=item(dayText(p.day)+' · '+p.store,usd(p.cents),p.size);r.append(foodButton('Remove','Remove the price of '+t.name+' on '+p.day+' at '+p.store+', '+usd(p.cents),()=>pressBuy(()=>sendBuy('prices/remove',{id:p.id}),'Removed.')));return r})));return n})
  const foods=buyFold('food prices','Food’s prices ('+d.food_prices.length+')',...d.food_prices.map(f=>item(f.name,usd((f.best||f.last).cents),...buyLines(f))));foods.className='host'
  list.replaceChildren(foodHost('What you paid ('+d.many+')',...(d.many>things.length?[el('p','The newest '+things.length+' are shown.')]:[]),...(things.length?things:[el('p','Nothing yet. A price you type or paste stays here, with its shop and day.')])),...(d.food_prices.length?[foods]:[]))
  if(buy.price){one.fill(buy.price);buy.price=null}
 }
 return {box,draw}
}
function priceOne(){
 const opener=foodButton('Add a price','',()=>open({})),n={};let id='',sent=''
 const f=buyForm('Add a price','Save price',opener,async()=>{
  const name=n.name.value.trim(),store=n.store.value.trim();if(!name){n.name.focus();throw Error('What: type what it is.')}
  const cents=centsOf(n.price,0);if(!cents){n.price.focus();throw Error('Price: enter dollars, such as 2.49.')}
  if(!store){n.store.focus();throw Error('Shop: type where.')}if(!n.day.value){n.day.focus();throw Error('Day: choose the day.')}
  const body={day:n.day.value,store,rows:[{name,cents,size:n.size.value.trim()}]},now=JSON.stringify(body);if(now!==sent){id='p-'+crypto.randomUUID();sent=now}
  await sendBuy('prices',{id,...body});sent='';return 'The price of '+name+' is kept.'
 })
 n.name=buyTyped(f.fields,'What','buy-names',80);n.price=resaleField(f.fields,'Price, $','decimal',9);n.size=resaleField(f.fields,'Size, such as 16 oz (optional)','',20,true);n.store=buyTyped(f.fields,'Shop','buy-stores',40);n.day=resaleField(f.fields,'Day','',10);n.day.type='date';f.end();f.box.append(f.close)
 function open(given){if(given.name!==undefined){n.name.value=given.name;n.store.value=given.store;n.price.value=n.size.value=''}if(!n.day.value)n.day.value=today();f.open(given.name?n.price:n.name)}
 return {opener,box:f.box,fill:open}
}
function pricePaste(){
 const opener=foodButton('Paste a receipt or order','',()=>{n.day.value||=today();f.open(text)}),text=el('textarea',''),read=el('button','Read it'),told=el('p',''),rows=el('div',''),n={};let held=[],id='',sent='',asked=0
 const f=buyForm('Paste a receipt or order confirmation','Save prices',opener,async()=>{
  const store=n.store.value.trim(),keep=held.filter(r=>r.keep.checked)
  if(!keep.length){text.focus();throw Error('Read a text first, and keep at least one row.')}
  const out=keep.map(r=>{const name=r.name.value.trim(),cents=centsOf(r.price,0);if(!name){r.name.focus();throw Error('A kept row has no name.')}if(!cents){r.price.focus();throw Error(name+': enter the price.')}return {name,cents,size:r.size.value.trim()}})
  if(!store){n.store.focus();throw Error('Shop: type where.')}if(!n.day.value){n.day.focus();throw Error('Day: choose the day.')}
  const body={day:n.day.value,store,rows:out},now=JSON.stringify(body);if(now!==sent){id='r-'+crypto.randomUUID();sent=now}
  await sendBuy('prices',{id,...body});sent='';return 'Kept '+many(out.length,'price')+'.'
 })
 const l=el('label','Text of the receipt or confirmation'),how=el('p','The text is not kept. A grocery receipt is better added in Food, which knows its foods.');l.className='wide';text.className='field';text.rows=4;text.maxLength=20000;text.spellcheck=false;text.autocomplete='off';l.append(text);read.type='button';read.className='wide';told.role='status'
 f.fields.before(how);f.fields.append(l,read);n.store=buyTyped(f.fields,'Shop','buy-stores',40);n.day=resaleField(f.fields,'Day','',10);n.day.type='date';f.box.append(told,rows);f.end();f.box.append(f.close)
 f.cleared=()=>{asked++;held=[];rows.replaceChildren();told.textContent=''}
 const line=(x,at)=>{const box=el('div',''),fields=el('div',''),tick=el('label',''),keep=el('input',''),r={box,keep};box.className='bought';fields.className='fields';keep.type='checkbox';keep.checked=x.keep;tick.className='tick wide';tick.append(keep,'Keep row '+at);fields.append(tick)
  r.name=buyTyped(fields,'What, row '+at,'buy-names',80);r.price=resaleField(fields,'Price of one, row '+at,'decimal',9);r.size=resaleField(fields,'Size, row '+at+' (optional)','',20);r.name.value=x.name;r.price.value=inDollars(x.cents);r.size.value=x.size;box.append(fields);return r}
 read.onclick=async()=>{
  if(!text.value.trim()){text.focus();told.textContent='There is no text yet.';return}
  const current=session,mine=++asked;told.textContent='Reading…'
  let r;try{r=await api('shops/read',{text:text.value,today:today()},true,15)}catch(e){if(current===session&&mine===asked)told.textContent=e.message;return}
  if(current!==session||mine!==asked||f.box.hidden)return
  held=r.rows.map((x,i)=>line(x,i+1));rows.replaceChildren(...held.map(x=>x.box));if(r.store)n.store.value=r.store;if(r.day)n.day.value=r.day
  told.textContent=!r.rows.length?'No prices were found in this text. Type them with Add a price.':[many(r.rows.length,'row')+' read. Check each before saving.',r.uneven&&'The names and the prices came in two columns that did not match, so a price may stand at the wrong row.',r.differs?'The rows add up to '+usd(Math.abs(r.differs))+(r.differs>0?' more':' less')+' than the text says.':'',r.left.length&&'Without a price: '+r.left.join(', ')+'.',r.rows.some(x=>!x.keep)&&'Charges such as shipping are not ticked.',r.more&&many(r.more,'more row')+' did not fit.'].filter(Boolean).join(' ')
 }
 return {opener,box:f.box}
}

// ─── Shops ──────────────────────────────────────────────────────────────────
function buyShops(){
 const box=el('div',''),opener=foodButton('Add a shop','',()=>open()),list=el('div',''),n={};let editing=null,id=''
 const f=buyForm('Add a shop','Save shop',opener,async()=>{
  const name=n.name.value.trim();if(!name){n.name.focus();throw Error('Name: type a name first.')}
  await sendBuy('shop',{id,new:!editing,name,kind:n.kind.value,good_for:n.good.value.trim(),link:n.link.value.trim(),search:n.search.value.trim(),notes:n.notes.value.trim(),bank:n.bank.value.trim()});return 'Saved '+name+'.'
 })
 n.name=buyTyped(f.fields,'Name','',60);n.kind=choice(f.fields,'Kind',['online','Online'],['local','Local']);n.good=buyTyped(f.fields,'Good for (optional)','',120);n.link=buyTyped(f.fields,'Link, starting https:// (optional)','',300)
 n.search=buyTyped(f.fields,'Search link: search the shop for zzz and paste the address (optional)','',500);n.notes=buyTyped(f.fields,'Notes, such as the address or hours (optional)','',500);n.bank=buyTyped(f.fields,'Name on bank entries, if it differs (optional)','',60);f.end();f.box.append(f.close)
 function open(s){
  if(!f.box.hidden){f.said.textContent='Save this shop or close it first.';f.box.scrollIntoView?.({block:'nearest'});n.name.focus();return}
  editing=s||null;id=s?s.id:'s-'+crypto.randomUUID();f.box.children[0].textContent=s?'Change '+s.name:'Add a shop';n.kind.value=s?s.kind:'online'
  for(const [k,key] of [['name','name'],['good','good_for'],['link','link'],['search','search'],['notes','notes'],['bank','bank']])n[k].value=s?s[key]:''
  f.open(n.name)
 }
 box.append(opener,f.box,list)
 const draw=()=>{
  const d=buy.data,month=new Date().toLocaleDateString('en-US',{month:'long'})
  list.replaceChildren(...(d.shops.length?d.shops.map(s=>foodHost(s.name,el('p',[s.kind==='local'?'Local':'Online',s.good_for].filter(Boolean).join(' · ')),...(s.notes?[el('p',s.notes)]:[]),
   el('p',s.spent==null?'Spent in '+month+': unknown, because Finance has no entries to read for it.':s.spent.entries?'Spent in '+month+': '+usd(s.spent.cents)+', from '+many(s.spent.entries,'bank entry','bank entries')+' that '+(s.spent.entries===1?'names':'name')+' it.':'No bank entry of '+month+' names it.'),
   ...(s.link?[buyLink(s.link,'Open '+s.name)]:[]),buyActs(foodButton('Change','Change: '+s.name,()=>open(s)),foodButton('Remove','Remove: '+s.name,()=>pressBuy(()=>sendBuy('shop/remove',{id:s.id}),'Removed '+s.name+'.'))))):[foodHost('Your shops',el('p','The online and local shops you like, each with what it is good for.'))]))
 }
 return {box,draw}
}
function buySettings(){
 const box=el('div','');box.append(atlasSettingsLink('Shopping'),foodHost('What the figures mean',el('p','Prices are your own. Cheapest compares the same kind of size over the last year.'),el('p','Spent this month adds up this month’s bank entries that name the shop, without transfers, card payments and hidden entries. Finance’s own figures may differ.'),el('p','Atlas asks no shop, buys nothing and signs in nowhere. A link opens only when you press it.')))
 return {box,draw:()=>{}}
}
function forgetBuy(){buy.asked++;buyBox.replaceChildren();Object.assign(buy,{shown:false,view:'List',data:null,lost:'',views:null,open:new Set(),queue:Promise.resolve(),foodUndo:null,undoing:false,price:null})}
