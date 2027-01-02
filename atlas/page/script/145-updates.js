// UPDATE-01. Atlas on the newest main. The updater on the computer decides what it installs. This page only asks, and shows what it said.
const HOLDS={data:'It would remove stored data. Going back later than right away would lose what was recorded since.',settings:'It gives Atlas or a container more access to the computer, or replaces the settings file.',programs:'It changes programs that run beside Atlas on the computer.'}
const WAITS={agent:'an agent to finish',chat:'a chat answer to finish',bank:'the bank update to finish',jobs:'the job search to finish',auctions:'the auction list to finish',import:'an import to finish',page:'nobody to have used Atlas for five minutes',started:'Atlas to have run for five minutes',game:'the game to end',stopped:'work to be allowed again'}
const RUNNING=['agent','chat','bank','jobs','auctions','import']
const ENDED={updated:'worked','went-back':'went back',failed:'not installed',stuck:'needs a person'}
const REASONS={backup:'The backup did not work, so nothing was changed.',build:'The new version could not be built, so nothing was changed.',trial:'The new version failed its trial on a copy, so nothing was changed.',start:'The version before runs again with its data.',check:'The new version did not work, so the version before runs again with its data.','cut-short':'It was cut short, and the version before runs again with its data.',computer:'Something on the computer was in the way.'}
const TROUBLE={github:'GitHub could not be asked lately, so there may be a newer version.',changed:'Files in Atlas’s folder on the computer were changed by hand. It installs nothing until that is settled.',line:'The installed version is not an earlier version of main. It installs nothing until that is settled.',image:'The code on the computer is newer than the Atlas that runs. It installs nothing until that is settled.'}
const updateBox=el('div','')
const UPDATEGUIDE='docs/ai/HOST.md#13-stay-on-the-newest-main'
// First and Seen: the version when this page was opened, and the one that runs now. Due: a restart may come. Lost: since when Atlas does not answer.
let updateAsked=0,updateFirst='',updateSeen='',updateShown='',updateNext='',updateDue=false,updateLost=0
const allOf=(all,and='and')=>all.length<2?all.join(''):all.slice(0,-1).join(', ')+' '+and+' '+all.at(-1)
function updateView(d){
 const r=d.report,auto=d.auto,out=[]
 const flip=()=>action(auto?'Switch automatic updates off':'Switch automatic updates on',()=>api('updates/auto',{revision:d.revision,auto:!auto},true))
 if(!r)return [el('p','The updater is not set up on the computer yet, so new versions are installed by hand.')]
 if(!d.listening)return [item('Updater','not running','It was last heard '+ago(d.heard_epoch*1000)+'. Until it runs again Atlas stays on '+short(r.installed)+'.'),...(auto?[flip()]:[])]
 const news=r.behind>0,stuck=r.last?.outcome==='stuck',barred=stuck||['changed','line','image'].includes(r.trouble),busy=r.step!=='idle'
 // What was taken back, or failed on the copy, is not tried again by itself.
 const spent=news&&r.last?.commit===r.newest&&(r.last.outcome==='went-back'||r.last.why==='trial')
 out.push(item(news?many(r.behind,'newer change')+' on main':'Up to date',{passed:news?'checks passed':'newest main',running:'checks still run',failed:'checks failed',unknown:'checks not known'}[r.checks],
  busy?r.step==='switching'?'Atlas restarts now. It is away for about half a minute.':'The new version is being prepared: a backup, the build and a trial on a copy. Atlas keeps running.':'',
  news&&r.checks==='failed'?'GitHub’s checks did not pass on the newest version, so it is not installed.':news&&r.checks!=='passed'?'Only a version whose checks passed is installed.':'',r.trouble?TROUBLE[r.trouble]:''))
 if(news&&r.news.length){const list=el('ul','');list.className='news';list.append(...r.news.map(t=>el('li',t)));if(r.behind>r.news.length)list.append(el('li','and '+(r.behind-r.news.length)+' more'));out.push(list)}
 // A yes that a press already carries is no question any more.
 const open=busy?[]:r.holds.filter(h=>!d.pull?.accept?.includes(h))
 if(news&&open.length)out.push(el('h3',r.again&&!d.pull?'Not installed yet: it needs one more yes':'This one waits for your yes'),...(r.again&&!d.pull?[el('p','You asked for an update at '+moment(r.again)+'. Nothing was installed, because it also needs your yes to this:')]:[]),...open.map(h=>el('p',HOLDS[h])))
 else if(news&&r.again&&!d.pull&&!busy)out.push(el('p','You asked for an update at '+moment(r.again)+'. Nothing was installed, because it needed one more yes. There is a newer version since.'))
 const running=d.waits.filter(w=>RUNNING.includes(w))
 if(d.pull&&r.step!=='switching'){
  const first=[...(r.checks==='passed'||!news?[]:['GitHub’s checks to pass']),...running.map(w=>WAITS[w])]
  out.push(el('p','You asked for it at '+moment(d.pull.asked)+'.'+(first.length?' It waits for '+allOf(first)+', for up to an hour.':busy?'':' It starts within a minute.')),action('Take it back',()=>{updateNext='pull from main';return api('updates/cancel',{},true)}))
 }else if(news&&!busy&&!barred&&r.checks!=='failed'){
  const holding=r.holds.length>0
  out.push(action(holding?'Yes, pull from main':'Pull from main',()=>{updateNext='take it back';return api('updates/pull',holding?{commit:r.newest,accept:r.holds}:{},true)}),el('p','A backup and a trial come first, then Atlas is away for about half a minute. A version that fails is undone. It may change stored data, and asks before removing any.'))
 }
 const quiet=d.waits.filter(w=>w!=='page'||!d.pull)
 out.push(item('Automatic updates',auto?'on':'off',auto?'Installs a new version by itself when nobody is using Atlas and nothing runs, at most once an hour.'+(spent?' It tried this version already, so it waits for the next one or for you.':news&&!barred&&!busy&&!d.pull&&!r.holds.length&&r.checks==='passed'&&quiet.length?' Now it waits for '+allOf(quiet.map(w=>WAITS[w]))+'.':''):''),flip(),...(auto?[]:[aboutFold('updates',el('p','New versions are installed only when you ask.'))]))
 if(r.last)out.push(item('Last update',ENDED[r.last.outcome],short(r.last.commit)+' · '+ago(r.last.at),stuck?'It was cut short and could not be undone by itself. The guide says what to do.':r.last.outcome==='updated'?r.last.changed?'It changed stored data'+(r.last.changed.length?', in '+allOf(r.last.changed):'')+'.':'':REASONS[r.last.why]||''))
 if(stuck)out.push(guideLink('Open the guide',UPDATEGUIDE))
 // An update that worked is history. Any other end stays in sight.
 if(r.last?.outcome==='updated')out.push(foldUp('last update','Last update worked'+(r.last.changed?' and changed stored data':'')+' · '+age(r.last.at)+' ago',out.pop()))
 out.push(foldUp('version details','Details',facts([['Installed',short(r.installed)],['Newest on main',short(r.newest)],['Updater last heard',ago(d.heard_epoch*1000)]])))
 return out
}
// For the top of the page.
function tellUpdates(d){
 const r=d.report
 if(!r)return sayTile('version','Not set up','New versions are installed by hand')
 const news=r.behind>0,last=r.last?.outcome,bad=news&&['went-back','failed'].includes(last),on='On '+short(r.installed)
 if(!d.listening)return sayTile('version','unknown','The updater is not running','warn')
 if(last==='stuck'||['changed','line','image'].includes(r.trouble))return sayTile('version','Needs a person','It installs nothing','bad')
 if(r.trouble==='github')return sayTile('version','unknown','GitHub could not be asked','warn')
 if(!news)return sayTile('version','Up to date',on)
 const yes=r.step==='idle'&&r.holds.some(h=>!d.pull?.accept?.includes(h))
 sayTile('version',yes?'Needs your yes':r.behind+' newer',r.checks==='failed'?'Its checks failed':bad?'The last update did not work':on,yes||bad||r.checks==='failed'?'warn':'')
}
// Atlas is away while it restarts with a new version. That must not read as a fault, and a fault must not read as a restart for ever.
function lostUpdates(why){
 updateAsked++;updateLost||=Date.now();if(!updateBox.children.length)return
 const said=!updateDue?why:Date.now()-updateLost<3e5?'Atlas does not answer. It is probably restarting with a new version, which takes a minute or two.':'Atlas has been away for longer than an update takes. On the computer, the updater’s log says what happened, and the guide says what to do.'
 sayTile('version','unknown','Atlas does not answer','warn')
 drawUpdates('lost '+said,()=>[el('p',said),...(said.includes('guide says')?[guideLink('Open the guide',UPDATEGUIDE)]:[])])
}
function forgetUpdates(){sayTile('version');updateAsked++;updateFirst=updateSeen=updateShown=updateNext='';updateDue=false;updateLost=0;updateBox.replaceChildren()}
// Drawn only when something else is to be said, so that a check every half minute leaves the keyboard and the reader alone.
function drawUpdates(key,make){
 if(key===updateShown)return
 const at=document.activeElement,held=updateBox.contains?.(at)&&at.textContent
 updateShown=key;updateBox.replaceChildren(el('h2','Atlas’s own version'),...make())
 // After a press its button is gone. The next one in its place takes the keyboard.
 const next=updateNext&&[...updateBox.querySelectorAll?.('button')||[]].find(b=>b.textContent.toLowerCase().endsWith(updateNext));updateNext=''
 if(next&&(held||at===document.body||!at))next.focus({preventScroll:true});else if(held)refocus(held)
}
async function loadUpdates(){
 const current=session,mine=++updateAsked,old=()=>current!==session||mine!==updateAsked
 if(!overview.identity.scopes.includes('owner')){sayTile('version','Owner only','Not shown to this sign-in');updateShown='';updateBox.replaceChildren();return}
 try{
  const d=await api('updates',undefined,false,10);if(old())return
  const r=d.report;updateLost=0;updateDue=!!r&&(r.step!=='idle'||!!d.pull&&r.checks==='passed')
  if(r){updateFirst||=r.installed;updateSeen=r.installed;drawOld()}
  tellUpdates(d)
  const {observed_at,...said}=d.report||{};drawUpdates(JSON.stringify([d.auto,d.revision,d.pull,d.listening,d.waits,said,new Date(d.listening?Math.floor(d.heard_epoch/300)*3e5:0)]),()=>updateView(d))
 }catch(e){if(!old())lostUpdates('Nothing is known about Atlas’s own version. '+e.message)}
}
