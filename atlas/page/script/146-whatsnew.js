// NEWS-01. What is new since the owner last looked: once at the top of the page, and every entry under Settings.
// Two boxes: the outer one belongs to Today, the inner one is there only while something is new.
const newsSlot=el('div',''),newsBox=el('div',''),newsPast=el('div','')
newsBox.id='whatsnew';newsBox.className='host';newsBox.hidden=true;newsSlot.append(newsBox)
let newsAsked=false
const newsNotes=e=>{const list=el('ul','');list.className='news';list.append(...e.notes.map(n=>{const li=el('li','');li.append(el('b',n.title),el('span',n.text));return li}));return list}
function drawNews(d){
 const open=d.entries.filter(e=>!e.closed)
 newsPast.replaceChildren(...(d.entries.length?d.entries.flatMap(e=>[el('h4',dayOf(e.at_epoch*1000)),newsNotes(e)]):[el('p','Nothing yet.')]))
 newsBox.hidden=!open.length
 if(!open.length)return newsBox.replaceChildren()
 const got=action('Got it',async()=>{const current=session,after=await api('whats-new/close',{upto:open[0].id},true);if(current===session)drawNews(after)})
 newsBox.replaceChildren(el('h2','What’s new'),...open.map(newsNotes),got)
}
// Asked once for each sign-in. After an update the page offers to load the new version, and that one asks again.
async function loadNews(){
 const current=session
 if(newsAsked||!overview.identity.scopes.includes('owner'))return
 newsAsked=true
 try{const d=await api('whats-new/look',{},true);if(current===session)drawNews(d)}
 catch(e){if(current===session){newsAsked=false;newsPast.replaceChildren(el('p','What is new could not be read. '+e.message))}}
}
function forgetNews(){newsAsked=false;newsBox.hidden=true;newsBox.replaceChildren();newsPast.replaceChildren()}
