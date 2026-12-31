// What gets answers (JOB-19). job_results.py adds it up. Every bar is also said in words.
const outcome={}
const RESULTWAYS={source:'By where the job came from',resume:'By the resume you sent',soon:'By how soon you applied',family:'By the kind of work'}
const RESULTLIMITS=['pay','too_senior','location','experience']
function openResults(){const from=jobs.view;turnJobs('results');if(from!=='results')outcome.from=from;loadResults();jobFocus()}
function resultBox(){if(!outcome.box){outcome.box=el('div','');outcome.box.className='jobresults';outcome.box.append(resultBack(),jobTitle('What gets answers'),el('p','Adding it up…'))}return outcome.box}
const resultBack=()=>jobButton('Back',()=>{turnJobs(outcome.from||'applied');jobFocus()},'results back')
async function loadResults(){
 const current=session,mine=outcome.asked=(outcome.asked||0)+1,box=resultBox(),began=new Date();began.setHours(0,0,0,0);const utc=d=>encodeURIComponent(d.toISOString().slice(0,19)+'+00:00'),weeks=[6,13,20,27].map(n=>'&week='+utc(new Date(began.getFullYear(),began.getMonth(),began.getDate()-n))).join('');let d,lost=''
 try{d=await api('job-search/results?day='+today()+'&since='+utc(began)+weeks,undefined,false,15)}catch(e){lost=e.message}
 if(current!==session||mine!==outcome.asked)return
 if(!lost)outcome.data=d
 const held=box.contains(document.activeElement)&&document.activeElement.key,again=lost?[el('p',(outcome.data?'Not updated. ':'This could not be read. ')+lost),jobButton('Try again',loadResults,'again')]:[]
 box.replaceChildren(resultBack(),...(outcome.data?[jobTitle(resultHead(outcome.data)),...again,...resultParts(outcome.data)]:[jobTitle('What gets answers'),...again]))
 if(held)([...box.querySelectorAll('button,h3')].find(n=>n.key===held)||box.querySelector('.jobtitle')).focus({preventScroll:true})
}
const resultName=(key,name)=>key==='resume'?(name?resumeName(name):'Not noted'):key==='family'?(name?resumeName(name):'Not known'):name
function resultHead(d){
 if(!d.sent)return 'Nothing to add up yet'
 const w=d.ways.find(w=>w.best!=null);return w?resultName(w.key,w.best)+': answered most':d.answered+' of '+many(d.sent,'application')+(d.sent===1&&d.answered===1?' was':' were')+' answered'
}
function resultParts(d){
 if(!d.sent)return [el('p','After you apply, this shows which applications were answered: by where the job came from, the resume you sent, how soon you applied and the kind of work.'),...resultLearn(d)]
 const said=[(d.ways.some(w=>w.best!=null)?d.answered+' of '+many(d.sent,'application')+' were answered. ':'')+(d.interviews?many(d.interviews,'application')+' reached an interview. ':'')+(d.answered?'A no counts as an answer too. ':'')+(d.early?(d.early===1?'1 is':d.early+' are')+' less than two weeks old, so an answer can still come. ':'')+(d.takes!=null?'From when you marked them, an answer usually took '+(d.takes<1?'less than a day':many(d.takes,'day'))+'.':'')].filter(t=>t.trim()),two=el('div','')
 two.className='resulttwo';two.append(...d.ways.filter(w=>w.lines.length).map(resultWay),resultWeeks(d),...resultLearn(d))
 return [...said.map(t=>el('p',t.trim())),...(d.few?[el('p','That is few, so read these as hints. From 15 applications on they say more.')]:[]),two]
}
function resultWay(w){
 const list=el('ul','');list.className='resultlist'
 for(const [name,sent,answered,talks] of w.lines){const l=el('li',''),bar=el('i','');bar.style.width=100*answered/sent+'%';const track=el('span','');track.className='resultbar';track.setAttribute('aria-hidden','true');track.append(bar);l.append(el('b',resultName(w.key,name)),el('span',answered+' of '+sent+' answered'+(talks?', '+many(talks,'interview'):'')),track);list.append(l)}
 return jobCard(RESULTWAYS[w.key],list)
}
function resultWeeks(d){
 const most=Math.max(1,...d.weeks),list=el('ul','');list.className='resultlist'
 d.weeks.forEach((n,i)=>{const l=el('li',''),bar=el('i',''),track=el('span','');bar.style.width=100*n/most+'%';track.className='resultbar';track.setAttribute('aria-hidden','true');track.append(bar);l.append(el('b',['The last 7 days','The 7 days before','Two weeks before','Three weeks before'][i]),el('span',n+' sent'),track);list.append(l)})
 return jobCard('How many you sent',list)
}
function resultLearn(d){
 const out=[]
 if(d.refused.length){const u=el('ul','');u.append(...d.refused.map(([k,n])=>el('li',REFUSED[k]+': '+many(n,'job'))));out.push(jobCard('Why you said no',el('p','Your reasons of the last 90 days, without closed jobs and “Something else”.'),u,...(d.refused.some(([k])=>RESULTLIMITS.includes(k))?[el('p','With tighter limits such jobs are no longer picked for you.'),jobRowOf(jobButton('Change your limits',openLimits,'limits'))]:[])))}
 if(d.skills.length){const u=el('ul','');u.append(...d.skills.map(([w,n])=>el('li',w+': '+many(n,'job'))));out.push(jobCard('What good jobs ask for',el('p','Of '+many(d.compared,'good match','good matches')+' found in the last 90 days, these ask for something your resumes do not say. If you have it, add it to your resume.'),u))}
 return out
}
function forgetResults(){const asked=(outcome.asked||0)+1;outcome.box?.replaceChildren();for(const k in outcome)delete outcome[k];outcome.asked=asked}
