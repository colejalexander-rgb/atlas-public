"""The Google script against a made-up Drive, mailbox and clock. Nothing here has run at Google."""
import shutil, subprocess, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
PRELUDE = r"""
const vm=require('vm'),fs=require('fs'),assert=require('assert');
let now=Date.UTC(2027,0,10,18), files=[], mail=[], store={}, broken=false, triggers=[];
const iter=a=>{let i=0;return{hasNext:()=>i<a.length,next:()=>a[i++]}};
const owner=who=>()=>who?{getEmail:()=>who}:null;
const file=(name,hoursAgo,bytes,trashed,who='owner@example.com')=>{const made=now-hoursAgo*3600000;return{getName:()=>name,getSize:()=>bytes,isTrashed:()=>!!trashed,getOwner:owner(who),getDateCreated:()=>new Date(made),
  getBlob:()=>{throw Error('a file was read')}}};
const pair=(stamp,hoursAgo,bytes)=>[file('atlas-'+stamp+'.db',hoursAgo,bytes),file('atlas-'+stamp+'.json',hoursAgo,200)];
const props={getProperty:k=>k in store?store[k]:null,setProperty:(k,v)=>{store[k]=v},deleteProperty:k=>{delete store[k]},deleteAllProperties:()=>{store={}}};
let shared=[];
const folder=(who,list)=>({getOwner:owner(who),getFiles:()=>iter(list)});
let linux=[];
const world={DriveApp:{getFoldersByName:n=>{if(broken)throw Error('Drive');return iter(n==='AtlasCopies'?[folder('owner@example.com',linux)]:[...shared,folder('owner@example.com',files)])}},
  PropertiesService:{getScriptProperties:()=>props},MailApp:{sendEmail:(to,subject,body)=>mail.push({to,subject,body})},
  Session:{getEffectiveUser:()=>({getEmail:()=>'owner@example.com'})},
  ScriptApp:{getProjectTriggers:()=>triggers.slice(),deleteTrigger:t=>triggers.splice(triggers.indexOf(t),1),
    newTrigger:f=>({timeBased:()=>({everyDays:()=>({atHour:h=>({create:()=>triggers.push([f,h])})})})})},
  Date:class extends Date{static now(){return now}},JSON,Math,Number,String,Object};
vm.createContext(world); vm.runInContext(fs.readFileSync(process.argv[1],'utf8'),world);
const day=n=>{now+=n*86400000};
"""

@unittest.skipUnless(shutil.which("node"),"Node is not installed")
class Watch(unittest.TestCase):
    def js(self,body):
        done = subprocess.run(["node","-e",PRELUDE+body,str(HERE/"drive_watch.gs")],capture_output=True,text=True,timeout=60)
        self.assertEqual(0,done.returncode,done.stderr)
    def test_a_fresh_whole_copy_says_nothing(self):
        self.js("store.heard=String(now); files=pair('20270110-030000',15,1000); world.check(); assert.equal(mail.length,0); assert.equal(store.bytes,'1000')")
    def test_an_old_copy_is_told_once_and_again_after_a_week(self):
        self.js("""files=pair('20270108-030000',49,1000); world.check(); assert.equal(mail.length,1); assert.match(mail[0].body,/49 hours old/);
            assert.equal(mail[0].to,'owner@example.com'); day(1); world.check(); day(5); world.check(); assert.equal(mail.length,1); day(1); world.check(); assert.equal(mail.length,2)""")
    def test_a_new_problem_after_a_good_day_is_told_again(self):
        self.js("""store.heard=String(now); files=pair('20270101-030000',90,1000); world.check(); files=pair('20270110-030000',1,1000); world.check();
            files=pair('20270101-030000',90,1000); world.check(); assert.equal(mail.length,2)""")
    def test_the_newest_copy_counts_from_either_folder(self):
        self.js("""store.heard=String(now); files=pair('20270101-030000',90,1000); linux=pair('20270110-170000',1,1000); world.check(); assert.equal(mail.length,0)""")
    def test_half_a_copy_or_a_deleted_one_does_not_count(self):
        self.js("""files=[pair('20270110-030000',1,1000)[0],file('atlas-20270109-030000.db',1,9,true),file('atlas-20270109-030000.json',1,9,true),file('notes.db',1,5)];
            world.check(); assert.equal(mail.length,1); assert.match(mail[0].body,/no finished Atlas backup/)""")
    def test_what_others_share_does_not_count(self):
        self.js("""const theirs=pair('20270110-170000',1,1000); shared=[folder('stranger@example.com',theirs),folder(null,theirs)];
            files=pair('20270108-030000',49,1000).concat(file('atlas-20270110-160000.db',1,1000,false,'stranger@example.com'),file('atlas-20270110-160000.json',1,200,false,'stranger@example.com'));
            world.check(); assert.equal(mail.length,1); assert.match(mail[0].body,/49 hours old/)""")
    def test_a_quiet_month_ends_with_one_mail_that_it_still_watches(self):
        self.js("""files=pair('20270110-030000',2,1000); world.setUp(); assert.equal(mail.length,1);
            for(let i=1;i<=61;i++){day(1); files=pair('20270110-030000',2,1000); world.check(); if(i==29)assert.equal(mail.length,1); if(i==30)assert.match(mail[1].subject,/still watching/)}
            assert.equal(mail.length,3)""")
    def test_a_much_smaller_copy_is_told_and_does_not_become_the_measure(self):
        self.js("""store.heard=String(now); files=pair('20270109-030000',30,1000); world.check(); files=files.concat(pair('20270110-030000',1,700)); world.check();
            assert.equal(mail.length,1); assert.match(mail[0].body,/700 bytes against 1000/); day(1); world.check(); assert.equal(store.bytes,'1000'); assert.equal(mail.length,1)""")
    def test_a_drive_that_cannot_be_searched_is_told_on_the_second_day(self):
        self.js("broken=true; world.check(); assert.equal(mail.length,0); day(1); world.check(); assert.equal(mail.length,1); day(1); world.check(); assert.equal(mail.length,1)")
    def test_set_up_schedules_once_and_confirms_and_the_trial_sends_one(self):
        self.js("""files=pair('20270110-030000',2,1000); world.setUp(); world.setUp(); assert.deepEqual(triggers,[['check',18]]); assert.equal(mail.length,2);
            assert.match(mail[0].body,/atlas-20270110-030000.db, uploaded 2 hours ago/); const before=JSON.stringify(store); world.trial();
            assert.equal(mail.length,3); assert.match(mail[2].subject,/nothing is wrong/); assert.equal(JSON.stringify(store),before)""")

if __name__=="__main__": unittest.main()
