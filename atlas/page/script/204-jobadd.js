// A job the owner adds, by its link or by typing it (JOB-16). job_add.py checks and keeps it. What is typed stays until it is saved or the owner signs out.
const adding={}
const ADDFIELDS=[['title','Title','input',300],['company','Employer','input',200],['location','Place, if it says one','input',300],['mode','Where it is done','select'],['pay','Pay, as it is written','input',200],['text','What the posting says','textarea',100000]]
function openAdd(){const from=jobs.view;turnJobs('add');if(from!=='add')adding.from=from;jobFocus()}
function addBox(){
 if(adding.box)return adding.box
 const box=adding.box=el('div',''),f=adding.fields={},field=(k,name,kind,most)=>{const l=el('label',name),n=el(kind,'');n.className='field';if(most)n.maxLength=most;n.autocomplete='off';n.key='add '+k;if(kind==='textarea')n.rows=8;if(kind==='select')n.append(...[['','It does not say'],['onsite','On site'],['hybrid','Partly at home'],['remote','Remote']].map(([v,t])=>{const o=el('option',t);o.value=v;return o}));l.append(n);f[k]=n;return l}
 const link=field('url','Link to the job','input',1000),read=jobButton('Read the link',readLink,'read'),save=jobButton('Save this job',saveAdd,'save job');f.url.type='url';f.url.inputMode='url';f.url.placeholder='https://';f.url.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();readLink()}}
 save.className='solid';adding.said=el('p','');adding.told=el('p','');adding.said.role=adding.told.role='status';box.className='jobapply jobadd'
 box.append(jobButton('Back',()=>{turnJobs(adding.from||'today');jobFocus()},'add back'),jobTitle('Add a job'),
  applyPart('1. Its link',link,el('p','Atlas can read jobs at Greenhouse, Lever and Ashby. For any other site, type or paste what the job says below.'),adding.told,jobRowOf(read)),
  applyPart('2. What it says',...ADDFIELDS.map(a=>field(...a)),el('p','A title and an employer are enough. With the text Atlas can also rate the job and compare your resumes.')),adding.said,jobRowOf(save,jobButton('Empty the form',()=>{if(adding.busy)return;for(const n of Object.values(f))n.value='';adding.filled=null;addSay('');f.url.focus()},'empty')))
 return box
}
// What became of the link stands beside its button, and of a save beside the other.
function addSay(t,link){if(!adding.said)return;adding.said.textContent=link?'':t;adding.told.textContent=link?t:''}
function addBusy(on){adding.busy=on;for(const n of Object.values(adding.fields))n.readOnly=on;adding.fields.mode.disabled=on}
async function readLink(){
 const f=adding.fields,current=session,url=f.url.value.trim();if(adding.busy)return
 if(!url){addSay('Put the link in first.',true);f.url.focus();return}
 addBusy(true);addSay('Reading the link…',true);let d=null,failed=''
 try{d=await api('job-search/add/read',{link:url},true)}catch(e){failed=e.message}
 if(current!==session)return
 addBusy(false)
 // What the link before this one filled in goes, whatever comes of this one. What the owner typed is not written over.
 const kept=[],names=[],said=d?.job||{};for(const [k,name] of ADDFIELDS){const n=f[k];if(n.value.trim()&&n.value!==adding.filled?.[k]){kept.push(k);if(said[k]&&said[k]!==n.value.trim())names.push(name.split(',')[0].toLowerCase())}else n.value=said[k]||''}
 adding.filled=Object.fromEntries(ADDFIELDS.map(([k])=>[k,said[k]&&!kept.includes(k)?f[k].value:null]))
 if(!d?.job){addSay(failed||d.why+'.',true);return}
 addSay('Read. Check it, then save it.'+(names.length?' What you typed stays: '+listOf(names)+'.':''),true)
}
async function saveAdd(){
 const f=adding.fields,current=session;if(adding.busy)return
 for(const [k,name] of [['title','title'],['company','employer']])if(!f[k].value.trim()){addSay('The '+name+' is missing.');f[k].focus();return}
 addBusy(true);addSay('Saving…');let d=null,failed=''
 const job=Object.fromEntries(Object.entries(f).map(([k,n])=>[k,n.value.trim()])),title=job.title
 try{d=await api('job-search/add',{job:JSON.stringify(job)})}catch(e){failed=e.message}
 if(current!==session)return
 addBusy(false);if(!d){addSay(failed);return}
 const from=adding.from;if(d.added){forgetAdd();loadHunt()}
 if(jobs.view!=='add')return
 jobs.view=from||'today'
 if(d.added){await openApply(d.id);applySay('“'+clipped(title)+'” is saved.')}
 else{await showJob(d.id);tellHunt({id:d.id,text:'Atlas holds this job already, so nothing was added. What you typed is still under Add a job.'})}
}
function forgetAdd(){adding.box?.replaceChildren();for(const k in adding)delete adding[k]}
