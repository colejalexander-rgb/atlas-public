// The owner's chat, CHAT-02. It has a place of its own in the page, so a refresh of the rest never touches what is being typed.
const chatBox=$('#chat'),chat={on:false,asked:0},USAGE='https://chatgpt.com/settings/usage',OTHER="ChatGPT's settings, under Usage"
const who=m=>m.provider==='local'?'your PC':'ChatGPT'
const chatWords={stopped:'Stopped',failed:'Not finished',interrupted:'Cut off'}
function clearChat(){if(chat.timer)clearTimeout(chat.timer);chat.asked++;Object.assign(chat,{way:null,list:[],id:null,messages:[],models:[],drafts:{},nodes:new Map(),parts:null,signing:0,address:'',said:'',sure:false,stopped:false,loading:false,sending:false,welcome:false,fresh:0,lost:{},again:0,modelsWhy:'',modelsAsked:false});chatBox.replaceChildren()}
clearChat()
fetch('/v1/health',{cache:'no-store'}).then(r=>r.json()).then(r=>{chat.on=r.live_providers===true;if(chat.on&&overview){offerChat();showControls(overview);showTab(tab)}}).catch(()=>{})
// Only the owner has a chat. On a phone it takes the place of Home in the bottom bar.
function offerChat(){
 const yes=chat.on&&!!overview?.identity.scopes.includes('owner'),at=tabs.indexOf('Chat')
 if(yes&&at<0)tabs.splice(tabs.at(-1)==='Settings'?-1:tabs.length,0,'Chat');if(!yes&&at>=0)tabs.splice(at,1)
}
const outside_link=(text,to)=>{const a=el('a',text);a.href=to;a.target='_blank';a.rel='noopener noreferrer';return a}
function chatButton(text,work,look=''){
 const n=el('button',text);n.type='button';n.className=look
 n.onclick=async()=>{const current=session;n.disabled=true;chatSay('');try{await work()}catch(e){if(current===session){chatSay(e.message);if(e.status===409)loadChat()}}finally{n.disabled=false}}
 return n
}
function chatSay(text){chat.said=text;if(chat.parts)chat.parts.said.textContent=text}
function chatParts(){
 if(chat.parts)return chat.parts
 const p=chat.parts={head:el('div',''),chats:el('details',''),names:el('div',''),log:el('div',''),said:el('p',''),form:el('form',''),text:el('textarea',''),model:el('select',''),send:el('button','Send'),plan:el('p',''),count:el('summary','Chats')}
 const side=el('div',''),row=el('div','')
 p.chats.open=!!beside?.matches;p.chats.className='chats';p.names.className='names';p.log.className='turns';p.log.role='region';p.log.ariaLabel='Conversation'
 p.said.setAttribute('role','status');p.form.className='writer';row.className='row';p.send.className='primary';p.plan.className='plan'
 p.text.className=p.model.className='field';p.text.rows=2;p.text.ariaLabel='Message';p.text.placeholder='Write a message';p.model.ariaLabel='AI and model';p.text.maxLength=40000;p.text.enterKeyHint=beside?.matches?'send':'enter'
 p.text.oninput=()=>{chat.drafts[chat.id||'']=p.text.value}
 // Enter sends where there is a real keyboard. Shift and Enter makes a new line. On a phone Enter is always a new line.
 p.text.onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing&&!e.repeat&&matchMedia('(pointer:fine)').matches){e.preventDefault();p.form.requestSubmit()}}
 p.model.onchange=()=>{try{localStorage.atlasChatModel=p.model.value}catch{};chat.parts.plan.key='';drawWriter()}
 p.form.onsubmit=e=>{e.preventDefault();sendChat()}
 row.append(p.model,p.send);p.form.append(p.text,row,p.plan)
 p.chats.append(p.count,p.names);side.append(p.log,p.said,p.form)
 const both=el('div','');both.className='chat';both.append(p.chats,side)
 chatBox.replaceChildren(el('h2','Chat'),p.head,both)
 return p
}
async function loadChat(){
 if(!chat.on||tab!=='Chat')return
 clearTimeout(chat.timer)
 const current=session,mine=++chat.asked,old=()=>current!==session||mine!==chat.asked||tab!=='Chat',p=chatParts()
 let d,read=null
 try{
  // The state comes last. An answer that is over by then has already paused ChatGPT, if it did.
  if(chat.id)try{read=await api('chat/'+chat.id,undefined,false,10)}catch(e){if(e.status!==404)throw e;if(!old()){chat.id=null;chat.messages=[];p.text.value=chat.drafts['']||''}}
  if(old())return
  d=await api('chat',undefined,false,10)
 }catch(e){if(!old()){chatSay('The chat could not be read. '+e.message);chat.timer=setTimeout(loadChat,5000)}return}
 if(old())return
 const was=chat.way?.state
 chat.way=d.ways.find(w=>w.name==='codex');chat.local=d.ways.find(w=>w.name==='local');chat.claude=d.ways.find(w=>w.name==='claude');chat.list=d.chats;chat.stopped=d.stopped
 chat.loading=false;if(read)chat.messages=read.messages
 if(/^(Lost sight of the answer|The chat could not be read)/.test(chat.said))chatSay('')      // it is read again
 if(chat.way.state!=='signed out'){if(was==='signed out')chat.modelsWhy='';if(was==='signed out'&&chat.signing)chat.welcome=true;chat.signing=0;chat.address=''}
 drawChat()
 follow()
 if(chat.way.state==='ready'&&!chat.models.length&&!chat.modelsWhy)loadModels()
}
// On its own, so that a slow list does not hold up an answer that grows.
async function loadModels(){
 if(chat.modelsAsked)return
 const current=session;chat.modelsAsked=true;chat.modelsWhy=''
 try{const m=await api('chat/models',undefined,false,60);if(current!==session)return;chat.models=m.models;if(!m.models.length)chat.modelsWhy='OpenAI lists no model for this account.'}
 catch(e){if(current!==session)return;chat.modelsWhy='The models could not be read. '+e.message;if(e.status===409)loadChatHead()}
 chat.modelsAsked=false;if(chat.parts&&chat.way)drawWriter()
}
// After a refusal the account may be paused or signed out. Look once, without asking for the models again.
async function loadChatHead(){
 const current=session
 try{const d=await api('chat',undefined,false,10);if(current===session&&chat.parts){chat.way=d.ways.find(w=>w.name==='codex');chat.local=d.ways.find(w=>w.name==='local');drawHead();drawWriter()}}catch{}
}
// While an answer grows it is read often. While a sign-in is open or another chat is answered, now and then. Else nothing is asked.
function follow(){
 clearTimeout(chat.timer)
 if(tab!=='Chat'||document.hidden||!chat.parts)return
 const open=chat.messages.find(m=>m.state==='writing')
 if(open)chat.timer=setTimeout(()=>growChat(open),700)
 else if(chat.again>Date.now())chat.timer=setTimeout(loadChat,1000)
 else if(chat.signing>Date.now()||chat.list.some(c=>c.writing))chat.timer=setTimeout(loadChat,3000)
 // The desktop wakes, sleeps and starts games by itself, so its state is looked at now and then.
 else if(chat.local)chat.timer=setTimeout(loadChat,15000)
}
async function growChat(open){
 const current=session,mine=chat.asked,id=chat.id
 try{
  const d=await api('chat/'+id+'?after='+(open.seq-1),undefined,false,10)
  if(current!==session||mine!==chat.asked||id!==chat.id||tab!=='Chat')return
  chat.messages=[...chat.messages.filter(m=>m.seq<open.seq),...d.messages]
  if(chat.said.startsWith('Lost'))chatSay('')
  if(chat.messages.at(-1)?.state==='writing')drawTurns();else return loadChat()
 }catch(e){if(current!==session||mine!==chat.asked||tab!=='Chat')return;chatSay('Lost sight of the answer. Atlas goes on writing it. Looking again.')}
 follow()
}
function drawChat(){drawHead();drawNames();drawTurns();drawWriter()}
function notice(title,...rest){const n=el('article','');n.className='notice';n.append(el('h3',title),...rest);return n}
function drawHead(){
 const w=chat.way,out=[],key=JSON.stringify([w,chat.stopped,chat.claude,chat.welcome,chat.address,chat.signing>Date.now()])
 if(chat.parts.head.key===key)return
 chat.parts.head.key=key
 const held=chat.parts.head.contains(document.activeElement)&&document.activeElement.textContent
 if(chat.stopped)out.push(notice('All work is stopped',el('p','Nothing is sent until you press Resume work above.')))
 if(w.state==='paused')out.push(notice('ChatGPT is paused',el('p',w.why+'. Agents on ChatGPT wait too. Atlas does not know when the allowance comes back.'),outside_link('Manage usage',USAGE),
  chatButton('Resume ChatGPT',async()=>{await api('providers/codex/resume',{revision:w.revision});chat.modelsWhy='';await loadChat()},'primary')))
 if(w.state==='signed out'){
  const open=other=>async()=>{const d=await api('chat/chatgpt/sign-in',{other},true);chat.address=d.address;chat.signing=Date.now()+600000;drawHead();chatBox.querySelector('.go')?.focus();follow()}
  const go=chat.address&&chat.signing>Date.now()?outside_link('Open the sign-in at OpenAI',chat.address):null
  if(go)go.className='go'
  out.push(notice('Sign in with ChatGPT',el('p','Answers use your ChatGPT plan. Do this in a browser on the computer that runs Atlas, because OpenAI sends you back to that computer. After that the phone can use the chat too.'),
   ...(go?[go,el('p','This page notices when you are done. The link works for ten minutes.')]:[chatButton('Continue with ChatGPT',open(false),'primary'),chatButton('Use another account',open(true))])))
 }
 if(chat.welcome)out.push(notice("You're using your ChatGPT plan",el('p','Answers here use your ChatGPT plan. You can manage usage in your ChatGPT settings.'),chatButton('Got it',async()=>{chat.welcome=false;drawHead()})))
 if(w.account){
  const box=el('details','');box.open=!!chat.accountOpen;box.ontoggle=()=>{chat.accountOpen=box.open}
  box.append(el('summary','ChatGPT account'),el('p',w.account.name+(w.account.since?' · signed in '+new Date(w.account.since*1000).toLocaleString():'')),
   el('p','Signing out ends an answer that is being written.'),
   chatButton('Sign out of ChatGPT',async()=>{const d=await api('chat/chatgpt/sign-out',{},true);chat.models=[];chat.modelsWhy='';chat.welcome=false;await loadChat();chatSay(d.confirmed?'Signed out of ChatGPT.':'Signed out here, but OpenAI did not confirm it. Remove Atlas in '+OTHER+', to be sure.')}))
  out.push(box)
 }
 if(chat.claude)out.push(el('p','Claude is off. '+chat.claude.why+'.'))
 chat.parts.head.replaceChildren(...out)
 if(held)[...chat.parts.head.querySelectorAll('button,summary,a')].find(n=>n.textContent===held)?.focus({preventScroll:true})
}
function drawNames(){
 const p=chat.parts,held=p.names.contains(document.activeElement)&&document.activeElement.chat
 const fresh=el('button','New chat');fresh.type='button';fresh.chat='new';fresh.ariaCurrent=String(!chat.id);fresh.onclick=()=>openChat(null)
 p.count.textContent='Chats · '+chat.list.length
 p.names.replaceChildren(fresh,...chat.list.map(c=>{const n=el('button',''),when=el('small',c.writing?'writing now':new Date(c.updated*1000).toLocaleString());n.type='button';n.chat=c.id;n.ariaCurrent=String(c.id===chat.id);n.append(el('span',c.title),when);n.onclick=()=>openChat(c.id);return n}))
 if(held)[...p.names.children].find(n=>n.chat===held)?.focus({preventScroll:true})
}
async function openChat(id){
 const p=chat.parts;if(!beside?.matches)p.chats.open=false;if(!id)chat.fresh++
 chat.id=id;chat.messages=[];chat.loading=!!id;chat.sure=false;chat.jump=true;p.text.value=chat.drafts[id||'']||'';chatSay('');drawChat();await loadChat()
 if(!id&&!p.text.disabled)p.text.focus()
}
// Shown as plain text. Only blocks of code get a box of their own.
function words_of(text){return text.split(/^```.*$/m).map((t,i)=>{const n=el(i%2?'pre':'p',i%2?t.replace(/^\n|\n$/g,''):t.trim());return n}).filter(n=>n.textContent)}
function drawTurns(){
 const p=chat.parts,last=chat.messages.at(-1),end=document.documentElement,low=innerHeight+scrollY>=end.scrollHeight-120,seen=new Set(),m_chat=chat.id
 const drawn=chat.messages.map(m=>{
  seen.add(m.id)
  const key=[m.text.length,m.state,m.why,m===last].join('|');let n=chat.nodes.get(m.id)
  if(n?.key===key)return n
  // While it grows only its words change. Stop stays the same button, or a press that spans a redraw would be lost.
  if(n?.state==='writing'&&m.state==='writing'){n.key=key;n.words.replaceChildren(...words_of(m.text));n.doing.textContent=m.text?'Writing…':'Waiting for '+who(m)+'…';return n}
  if(n?.state==='writing')chatSay(m.state==='done'?'Answer finished.':m.state==='stopped'?'Answer stopped.':'The answer was not finished.')
  const held=n?.contains(document.activeElement)&&document.activeElement.textContent
  n??=el('article','');n.key=key;n.state=m.state;n.className='said '+m.role;n.words=el('div','');n.words.append(...words_of(m.text))
  const mine=m.role==='user',foot=[],top=el('div',''),line=el('div','')
  if(m.state==='writing')foot.push(n.doing=el('p',m.text?'Writing…':'Waiting for '+who(m)+'…'),chatButton('Stop',async()=>{await api('chat/'+m_chat+'/stop',{},true);chat.again=Date.now()+1500;await loadChat()}))      // the last words are kept a moment later
  else if(!mine&&m.state!=='done')foot.push(el('p',chatWords[m.state]+(m.why?'. '+m.why+(/[.!?]$/.test(m.why)?'':'.'):'')),...(m===last?[chatButton('Try again',retryChat)]:[]))
  top.className='top';top.append(el('small',(mine?'You':m.provider==='codex'?'ChatGPT · '+m.model:m.provider==='local'?'My PC · '+m.model:m.provider+' · '+m.model)+' · '+new Date(m.at*1000).toLocaleString([],{dateStyle:'short',timeStyle:'short'})))
  if(!mine&&m.text&&m.state!=='writing')top.append(chatButton('Copy',async()=>{try{await navigator.clipboard.writeText(m.text)}catch{throw Error('Select the text to copy it.')}chatSay('Copied.')}))
  line.className='foot';line.append(...foot);n.replaceChildren(top,n.words,...(foot.length?[line]:[]))
  if(held)[...n.querySelectorAll('button')].find(b=>b.textContent===held)?.focus({preventScroll:true})
  chat.nodes.set(m.id,n);return n
 })
 for(const id of chat.nodes.keys())if(!seen.has(id))chat.nodes.delete(id)
 const rest=[]
 if(!chat.id)rest.push(el('p',chat.list.length?'A new chat.':'No chat yet.'),el('p','Atlas sends the whole conversation to the AI you pick. The chat has no tools: it cannot open files or start work.'))
 else if(last&&last.state!=='writing')rest.push(...(chat.sure?[el('p','Delete this chat for good? Older backups keep it.'),chatButton('Delete it',async()=>{const id=chat.id;await api('chat/'+id+'/delete',{});delete chat.drafts[id];await openChat(null)},'primary danger'),chatButton('Keep it',async()=>{chat.sure=false;drawTurns();focusChat('Delete chat')})]:[chatButton('Delete chat',async()=>{chat.sure=true;drawTurns();focusChat('Keep it')})]))
 // Nodes that stay are left in place, so selected text and the keyboard stay too.
 const want=[...drawn,...rest];want.forEach((n,i)=>{if(p.log.children[i]!==n)p.log.insertBefore(n,p.log.children[i]||null)});while(p.log.children.length>want.length)p.log.lastChild.remove()
 if(chat.messages.length&&(low||chat.jump)){scrollTo(0,end.scrollHeight);chat.jump=false}
 drawWriter()
}
const focusChat=text=>[...chat.parts.log.querySelectorAll('button')].find(b=>b.textContent===text)?.focus()
// The desktop's model has its own value, so that no name of it can pass for one of ChatGPT's.
const HOME='local:'
const homeOnly=()=>chat.messages.some(m=>m.provider==='local')
function drawWriter(){
 const p=chat.parts,gptOn=chat.way.state!=='off',local=chat.local,own=local?.state==='ready'?HOME+local.model:'',stays=homeOnly()
 const busy=chat.list.some(c=>c.writing)||chat.messages.at(-1)?.state==='writing'
 const key=JSON.stringify([chat.models,chat.claude?.why,gptOn,local?.state,local?.model,stays])
 if(p.model.key!==key){
  let wish='';try{wish=localStorage.atlasChatModel||''}catch{}
  wish=p.model.value||wish
  const groups=[],values=[]
  const group=(label,list)=>{const g=el('optgroup','');g.label=label;g.append(...list);groups.push(g)}
  if(gptOn&&!stays){group('ChatGPT',(chat.models.length?chat.models:[{id:'',name:'No model yet'}]).map(m=>option(m.id,m.name)));values.push(...chat.models.map(m=>m.id))}
  if(local){const o=option(own,own?local.model:'Not available');o.disabled=!own;group('My PC',[o]);if(own)values.push(own)}
  if(!stays){const off=el('option','Off. Waits for Anthropic');off.disabled=true;off.value='';group('Claude',[off])}
  p.model.replaceChildren(...groups);p.model.key=key
  // A wish for My PC is kept while it is away, so that a private message never moves to another AI by itself.
  p.model.value=values.includes(wish)?wish:wish.startsWith(HOME)||stays?own:values[0]||''
 }
 const home=p.model.value.startsWith(HOME)||stays,picked=p.model.value
 const ready=!chat.stopped&&!!picked&&(home?local?.state==='ready':chat.way.state==='ready'&&chat.models.length>0)
 p.model.disabled=!picked&&!chat.models.length&&!own
 p.send.disabled=!ready||busy||!!chat.sending||!!chat.loading
 const note=JSON.stringify([chat.way.state,chat.modelsWhy,home,picked,local?.why,stays]);if(p.plan.key===note)return
 p.plan.key=note
 const say=t=>document.createTextNode(t)
 p.plan.replaceChildren(...(home||!picked&&!gptOn?[say(local?.state==='ready'?'Answered on your PC. The text stays at home.'+(stays?' This chat stays on My PC.':''):(local?.why||'No AI is available')+'.')]:
  [...(chat.modelsWhy&&chat.way.state==='ready'?[say(chat.modelsWhy+' '),chatButton('Read the models again',loadModels)]:[]),
   ...(chat.way.state==='signed out'?[say('Not signed in.')]:[say('Using ChatGPT plan. What is left is unknown. '),outside_link('Manage usage',USAGE),say('.')])]))
}
// Someone can open another chat while a message is on its way. Then its answer changes nothing in the one that is open now.
async function chatTurn(path,body){
 const current=session,p=chat.parts,from=body.chat===undefined?chat.id:body.chat,fresh=chat.fresh,here=()=>chat.id===from&&(from!==null||chat.fresh===fresh),known=chat.list.map(c=>c.id),key=path+' '+from,last=chat.messages.at(-1)?.seq||0;chat.sending=true;drawWriter();chatSay('')
 // Two new chats have no id yet, so chat.fresh tells them apart.
 // Whether a message without an answer arrived is unknown. The same words are then sent as the very same request, which counts once.
 const lost=chat.lost[key],same=lost&&lost.whole.last===last&&lost.whole.text===body.text&&lost.whole.picked===p.model.value
 const picked=p.model.value,home=picked.startsWith(HOME)
 const whole=same?lost.whole:{...body,provider:home?'local':'codex',model:home?picked.slice(HOME.length):picked,last,picked}
 try{
  const {picked:_,...sent}=whole
  const d=await api(path,sent)
  if(current!==session)return null
  delete chat.lost[key]
  const stayed=here()
  if(stayed){chat.id=d.chat;chat.sure=false;chat.jump=true}
  return {here:stayed}
 }catch(e){
  if(current!==session)return null
  // A refusal because the chat went on (409) says nothing about the earlier one, so its note stays.
  if(e.lost||e.status>=500)chat.lost[key]={whole,known:same?lost.known:known};else if(e.status!==409)delete chat.lost[key]
  await loadChat();if(current===session)chatSay(here()?e.message:'In the chat you left, a message was not sent. '+e.message)
  return null
 }finally{if(current===session){chat.sending=false;if(chat.parts&&chat.way)drawWriter()}}
}
async function sendChat(){
 const p=chat.parts,text=p.text.value,from=chat.id||''
 if(p.send.disabled)return
 if(!text.trim())return chatSay('Write something first.')
 chat.drafts[from]=text
 // One whose answer was lost may be in the chat already.
 const lost=chat.lost['chat/send '+chat.id]
 if(lost?.whole.text===text){
  const made=!chat.id&&chat.list.find(c=>!lost.known.includes(c.id)&&c.title===[...text.trim().replace(/\s+/g,' ')].slice(0,60).join(''))
  if(made||chat.messages.some(m=>m.role==='user'&&m.seq>lost.whole.last&&m.text===text.trim())){
   delete chat.lost['chat/send '+chat.id];delete chat.drafts[from];p.text.value='';if(made)await openChat(made.id)
   return chatSay('That message had arrived. It was not sent again.')
  }
 }
 const sent=await chatTurn('chat/send',{chat:chat.id,text});if(!sent)return
 // Only what was sent is cleared. Someone may have typed on.
 if(chat.drafts[from]===text)delete chat.drafts[from]
 if(sent.here){
  if(p.text.value===text)p.text.value=''
  delete chat.drafts[from];chat.drafts[chat.id]=p.text.value
 }else if(!from&&!chat.id&&p.text.value===text)p.text.value=''
 await loadChat()
}
async function retryChat(){if(await chatTurn('chat/'+chat.id+'/retry',{}))await loadChat()}
let hidAt=0
document.addEventListener('visibilitychange',()=>{if(document.hidden)hidAt=Date.now();else if(hidAt&&Date.now()-hidAt>6e4&&overview)hideChanges()})
document.addEventListener('visibilitychange',()=>{if(tab==='Chat'&&overview&&!document.hidden)loadChat()})
