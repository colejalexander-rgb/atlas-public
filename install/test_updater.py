"""The updater with a real Git history, and made-up answers in place of Docker, GitHub and Atlas. test_updater_docker.py does a real update."""
import ast, io, json, os, shutil, sqlite3, subprocess, sys, tempfile, unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
here = Path(__file__).resolve().parent
sys.path.insert(0,str(here))
import desktop_backup, updater as u

def git(folder,*args): return subprocess.run(["git","-C",str(folder),"-c","user.name=x","-c","user.email=x@example.com",*args],check=True,capture_output=True,text=True).stdout.strip()
class FakeAtlas:
    """Containers, image and volume as words. bad: the step that does not work."""
    read = "made-up digest"
    def __init__(self,code): self.code,self.bad,self.did,self.live,self.data,self.saved,self.changes = code,set(),[],code.head(),"old data",None,[]
    def tag(self,name): return "atlas-atlas:"+name
    def step(self,name):
        self.did.append(name)
        if name in self.bad: raise RuntimeError(name+" does not work")
    def label(self,name): return self.images.get(name)
    def ident(self,name):
        if name not in self.images: raise RuntimeError("no such image")
        return self.images[name]
    def same(self,read): return "same" not in self.bad and read==self.read
    def build(self,sha): self.step("build"); self.images["next"] = sha; return self.compose_found
    def settings(self):
        if "settings" in self.bad: raise RuntimeError("Docker is busy")
        return {}
    def trial(self,copy,given): self.step("trial"); return dict(shape=False,tables=self.changes,removed=self.removes)
    def compose(self,*args): self.step(args[0])
    def volume_run(self,script,name):
        self.step("freeze" if script is u.FREEZE else "thaw")
        if script is u.FREEZE: self.saved = self.data
        else: self.data = self.saved
        return '{"gig_shifts": 1}'
    def up(self):
        self.live = self.images["latest"]; assert self.live!=self.first or self.data=="old data", "the old version would open what the new one wrote"
        self.step("up")
        if self.live!=self.first and self.data=="old data": self.data = "new data"
    def works(self,sha,before): self.step("works"); return "it does not answer" if "check" in self.bad or self.live!=sha else None
    def answers(self,tries=6): return True
    def runs(self,image): return False

class Case(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.d = Path(d.name)
        self.main,self.here,self.home = self.d/"main",self.d/"here",self.d/"home"; self.main.mkdir(); self.home.mkdir()
        git(self.main,"init","-q","-b","main"); self.first = self.commit("atlas/app.py","one")
        subprocess.run(["git","clone","-q","--no-hardlinks",str(self.main),str(self.here)],check=True); (self.home/"token").write_text("t"*40); os.chmod(self.home/"token",0o600)
        self.marked = []
        self.time,self.answer,self.told,self.checks,self.asked = 1e9,dict(pull=None,free=True,may=False),[],"passed",0
        self.code = u.Code(self.here); self.code.project = lambda:"made/up"
        self.atlas = FakeAtlas(self.code); self.atlas.removes = []; self.atlas.compose_found = None; self.atlas.first = self.first; self.atlas.images = dict(latest=self.first)
        def docker(*args,**kw):
            if args[0]=="tag": self.atlas.images[args[2].split(":")[1]] = self.atlas.images.get(args[1].split(":")[-1],args[1])
            elif args[:2]==("image","rm"): self.atlas.did.append("rm "+args[2])
        def checked(project,sha): self.asked += 1; return self.checks
        def tell(turn,*args): body = turn.report(*args); json.dumps(body); self.told.append(body); return self.answer
        for target,name,new in ((u,"docker",docker),(u,"checked",checked),(u.Turn,"tell",tell),(u,"now",lambda:self.time),(desktop_backup,"run",lambda f:self.atlas.step("backup")),
                (desktop_backup,"newest",lambda f:"copy"),(desktop_backup,"fresh",lambda f,h:True),(desktop_backup,"mark",lambda f:self.marked.append(self.atlas.live))):
            p = patch.object(target,name,new); p.start(); self.addCleanup(p.stop)
    def commit(self,name,text,title="Made up"):
        p = self.main/name; p.parent.mkdir(parents=True,exist_ok=True); self.n = getattr(self,"n",0)+1; p.write_text(f"{text} {self.n}"); git(self.main,"add","-A"); git(self.main,"commit","-q","-m",title); return git(self.main,"rev-parse","HEAD")
    def turn(self,later=60,**answer):
        self.time += later; self.answer = {**self.answer,**answer}; self.atlas.did.clear()
        t = self.make(); t.run(); return self.told[-1]
    def make(self):
        t = u.Turn(u.options(["--backup",str(self.d/"copies"),"--token-file",str(self.home/"token"),"--root",str(self.here)]),self.code); t.atlas = self.atlas; return t
    def press(self,commit=None,accept=()): return dict(asked=self.time,commit=commit,accept=list(accept))
    def runs(self): return self.code.head(),self.atlas.live,self.atlas.data
SWITCH = ["build","trial","stop","freeze","up","works"]

class Updater(Case):
    def test_nothing_happens_until_somebody_allows_it(self):
        new = self.commit("atlas/app.py","two","Merge pull request #7 from a/b\n\nTidy the page"); said = self.turn(700)
        self.assertEqual((self.first,new,1,["Tidy the page"],"passed",[]),tuple(said[k] for k in ("installed","newest","behind","news","checks","holds"))); self.assertEqual([],self.atlas.did)
        said = self.turn(may=True); self.assertEqual((new,new,"new data"),self.runs()); self.assertEqual(["backup",*SWITCH],self.atlas.did)
        self.assertEqual(("updated",new),(said["last"]["outcome"],said["last"]["commit"])); self.assertFalse((self.home/"under-way.json").exists())
        self.assertEqual(self.first,self.atlas.images["before"]); self.assertEqual([self.first],self.marked,"the copy from before it is kept")
    def test_a_try_that_changes_nothing_marks_no_copy(self):
        self.commit("a","1"); real = self.code.git
        def stuck(*args):
            if args[0]=="merge": raise RuntimeError("in the way")
            return real(*args)
        with patch.object(self.code,"git",stuck):
            for _ in range(3): self.turn(4000,may=True)
        self.assertEqual((self.first,[]),(self.runs()[0],self.marked))
    def test_the_oldest_image_goes_after_the_next_good_update(self):
        self.commit("a","1"); self.turn(700,may=True); self.commit("a","2"); self.turn(4000); self.assertIn("rm "+self.first,self.atlas.did)
    def test_only_a_version_that_passed_is_taken(self):
        self.commit("a","1")
        for state in ("failed","running","unknown"):
            self.checks = state; self.turn(700,may=True,pull=self.press()); self.assertEqual(self.first,self.runs()[0],state); self.assertEqual([],self.atlas.did)
        self.checks = "passed"; self.turn(700,pull=None); self.assertNotEqual(self.first,self.runs()[0])
    def test_github_is_asked_every_ten_minutes_and_once_for_a_press(self):
        self.commit("a","1"); self.checks = "running"; self.turn(700)
        for _ in range(9): self.turn()
        self.assertEqual(1,self.asked); self.turn(); self.assertEqual(2,self.asked)
        press = self.press()
        for _ in range(5): self.turn(pull=press)
        self.assertEqual(3,self.asked)
    def test_a_local_change_or_another_line_is_left_alone(self):
        self.commit("a","1"); (self.here/"atlas/app.py").write_text("mine"); said = self.turn(700,may=True,pull=self.press())
        self.assertEqual(("changed",self.first,[]),(said["trouble"],self.runs()[0],self.atlas.did)); self.assertEqual("mine",(self.here/"atlas/app.py").read_text())
        git(self.here,"commit","-aqm","Mine"); self.assertEqual("line",self.turn()["trouble"]); self.assertEqual([],self.atlas.did)
    def test_what_needs_a_yes_waits_for_one_that_names_it(self):
        self.commit("atlas/.env","x"); new = self.commit("install/desktop_backup.py","x"); said = self.turn(700,may=True)
        self.assertEqual(["settings","programs"],said["holds"]); self.assertEqual([],self.atlas.did)
        press = self.press(); self.assertEqual(press["asked"],self.turn(pull=press)["answered"]); self.assertEqual([],self.atlas.did)
        self.turn(pull=self.press(self.first,["settings","programs"])); self.assertEqual([],self.atlas.did,"accepted for another commit")
        self.turn(pull=self.press(new,["settings"])); self.assertEqual([],self.atlas.did)
        self.turn(pull=self.press(new,["settings","programs"])); self.assertEqual(new,self.runs()[0])
    def test_new_settings_and_data_changes_arrive_by_themselves(self):
        self.commit("atlas/compose.installed.yaml","x"); self.commit("verify.py","x"); new = self.commit("atlas/requirements.txt","x"); self.atlas.changes = ["gig_shifts","odd name"]
        said = self.turn(700,may=True); self.assertEqual((new,"updated",["gig_shifts"],[]),(self.runs()[0],said["last"]["outcome"],said["last"].get("changed"),said["holds"]))
        self.assertEqual(["gig_shifts"],self.turn(pull=None)["last"]["changed"],"it stays until the next update")
        self.atlas.changes = []; self.commit("a","2"); self.assertNotIn("changed",self.turn(4000,may=True)["last"],"an older Atlas knows no such word")
    def test_settings_that_reach_further_wait_for_a_yes(self):
        new = self.commit("atlas/compose.yaml","x"); self.atlas.compose_found = ["atlas.volumes"],{}; said = self.turn(700,may=True)
        self.assertEqual((["settings"],self.first),(said["holds"],self.runs()[0])); self.assertNotIn("stop",self.atlas.did)
        self.turn(pull=self.press()); self.assertEqual((self.first,[]),(self.runs()[0],self.atlas.did))
        self.turn(pull=self.press(new,["settings"])); self.assertEqual(new,self.runs()[0])
    def test_settings_from_outside_the_checkout_are_never_loaded_or_installed(self):
        new = self.commit("atlas/compose.yaml","x")
        def build(sha): self.atlas.did.append("build"); raise u.Outside()
        self.atlas.build = build; said = self.turn(700,may=True)
        self.assertEqual((["settings"],self.first,["backup","build"]),(said["holds"],self.runs()[0],self.atlas.did))
        self.turn(4000,pull=None); self.assertEqual([],self.atlas.did)
        press = self.press(new,["settings"]); said = self.turn(pull=press)
        self.assertEqual((["settings"],self.first,press["asked"]),(said["holds"],self.runs()[0],said["answered"])); self.assertNotIn("stop",self.atlas.did)
    def test_only_the_settings_that_were_compared_are_started(self):
        new = self.commit("a","1"); self.atlas.bad = {"same"}; said = self.turn(700,may=True)
        self.assertEqual(("failed","build",self.first),(said["last"]["outcome"],said["last"]["why"],self.runs()[0])); self.assertNotIn("stop",self.atlas.did)
        self.assertFalse((self.home/"under-way.json").exists()); self.assertEqual("",git(self.here,"status","--porcelain"))
        self.atlas.bad = set(); self.turn(4000,may=True); self.assertIn("build",self.atlas.did,"prepared anew"); self.assertEqual(new,self.runs()[0])
    def test_only_harmless_keys_of_atlas_arrive_by_themselves(self):
        old = dict(name="atlas",volumes=dict(state={}),services=dict(atlas=dict(environment=dict(A="1"),volumes=["state"]),deliver=dict(environment={})))
        def new(atlas={},**more): return dict(old,services=dict(old["services"],atlas=dict(old["services"]["atlas"],**atlas)),**more)
        self.assertEqual([],u.wider(old,new(dict(environment=dict(A="secret"),mem_limit="1g",healthcheck={}))))
        for key,value in (("volumes",["/:/host"]),("privileged",True),("ports",["1:1"]),("network_mode","host"),("cap_add",["SYS_ADMIN"]),("command",["sh"]),("devices",["x"])):
            self.assertEqual(["atlas."+key],u.wider(old,new({key:value})),key)
        self.assertEqual(["volumes"],u.wider(old,new(volumes=dict(state={},drive={}))))
        changed = new(); changed["services"]["deliver"] = dict(environment=dict(secret="x")); changed["services"]["more"] = {}
        self.assertEqual(["deliver.environment","service more"],u.wider(old,changed))
    def test_a_version_that_removes_stored_data_waits_for_a_yes_and_is_not_built_twice(self):
        new = self.commit("a","1"); self.atlas.changes = self.atlas.removes = ["gig_shifts"]; said = self.turn(700,may=True)
        self.assertEqual((["data"],self.first),(said["holds"],self.runs()[0])); self.assertEqual(["backup","build","trial"],self.atlas.did)
        self.assertIsNone(self.turn(4000,pull=None)["last"]); self.assertEqual([],self.atlas.did)
        for press in (self.press(),self.press(self.first,["data"])):
            self.turn(pull=press); self.assertEqual((self.first,[]),(self.runs()[0],self.atlas.did))
        said = self.turn(pull=self.press(new,["data"])); self.assertEqual((new,["gig_shifts"]),(self.runs()[0],said["last"].get("changed"))); self.assertNotIn("build",self.atlas.did)
    def test_a_press_that_only_the_trial_can_answer_stops_before_the_switch(self):
        self.commit("a","1"); self.atlas.removes = ["gig_shifts"]; press = self.press(); said = self.turn(700,pull=press)
        self.assertEqual((["data"],self.first,press["asked"]),(said["holds"],self.runs()[0],said["answered"])); self.assertNotIn("stop",self.atlas.did)
    def test_a_trial_that_does_not_say_what_it_removed_is_taken_to_have_removed_something(self):
        self.commit("a","1"); self.atlas.trial = lambda copy,given:dict(shape=True,tables=[]); said = self.turn(700,may=True); self.assertEqual((["data"],self.first),(said["holds"],self.runs()[0]))
    def test_an_update_that_was_cut_short_still_says_what_it_changed(self):
        new = self.commit("a","1"); self.atlas.changes = ["gig_shifts"]; press = self.press()
        with patch.object(self.atlas,"works",side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt): self.turn(700,pull=press)
        said = self.turn(); self.assertEqual((new,"updated",["gig_shifts"]),(self.runs()[0],said["last"]["outcome"],said["last"]["changed"]))
    def test_a_program_still_waits_when_the_press_did_not_name_it(self):
        self.commit("install/x.py","x"); said = self.turn(700,pull=self.press()); self.assertEqual((["programs"],[]),(said["holds"],self.atlas.did))
    def test_a_press_does_not_save_a_version_that_fails_its_trial_or_goes_back(self):
        self.commit("a","1"); self.atlas.changes = ["gig_shifts"]; self.atlas.bad = {"trial"}; said = self.turn(700,pull=self.press()); self.assertEqual(("failed","trial",None),tuple(said["last"].get(k) for k in ("outcome","why","changed"))); self.assertEqual((self.first,self.first,"old data"),self.runs())
        self.atlas.bad = {"check"}; self.commit("a","2"); said = self.turn(4000,pull=self.press()); self.assertEqual(("went-back",None),(said["last"]["outcome"],said["last"].get("changed"))); self.assertEqual((self.first,self.first,"old data"),self.runs())
    def test_a_page_opened_meanwhile_or_a_press_taken_back_stops_it(self):
        self.commit("a","1"); real = self.atlas.trial
        def opened(*args): self.answer = dict(self.answer,may=False,pull=None); return real(*args)
        self.atlas.trial = opened; self.turn(700,may=True); self.assertEqual(self.first,self.runs()[0]); self.assertNotIn("stop",self.atlas.did)
        with patch.object(u.Turn,"ready",lambda t:setattr(self,"answer",dict(self.answer,pull=None)) or True): self.turn(pull=self.press())
        self.assertNotIn("stop",self.atlas.did)
        self.turn(pull=self.press(),free=False); self.assertEqual(self.first,self.runs()[0]); self.assertIsNone(self.told[-1]["answered"],"it waits for the work to end")
    def test_settings_that_cannot_be_read_do_not_condemn_the_version(self):
        new = self.commit("a","1"); self.atlas.bad = {"settings"}; said = self.turn(700,may=True)
        self.assertEqual(("failed","computer",self.first),(said["last"]["outcome"],said["last"]["why"],self.runs()[0])); self.assertNotIn("build",self.atlas.did)
        self.atlas.bad = set(); self.turn(4000,may=True); self.assertEqual(new,self.runs()[0])
    def test_a_failure_before_the_switch_leaves_atlas_alone(self):
        self.commit("a","1"); at = 700
        for step in ("backup","build","trial"):
            self.atlas.bad = {step}; said = self.turn(at,may=True); at = 4000
            self.assertEqual(("failed",step),(said["last"]["outcome"],said["last"]["why"])); self.assertEqual((self.first,self.first,"old data"),self.runs()); self.assertNotIn("stop",self.atlas.did)
            self.turn(); self.assertEqual([],self.atlas.did,"not again within the hour")
        self.turn(4000); self.assertEqual([],self.atlas.did,"a version that fails its trial is not tried again by itself")
        self.atlas.bad = set(); self.turn(pull=self.press()); self.assertNotEqual(self.first,self.runs()[0])
    def test_a_version_that_does_not_work_is_taken_back(self):
        for step,why in (("freeze","start"),("up","check"),("works","check"),("check","check")):
            with self.subTest(step):
                new = self.commit("a",step); self.atlas.bad = {step}; real = self.atlas.up
                def up():      # the old version starts, whatever is wrong with the new one
                    if self.atlas.images["latest"]==self.first: self.atlas.bad = set()
                    real()
                self.atlas.up = up; said = self.turn(4000,may=True); self.atlas.up = real
                self.assertEqual((self.first,self.first,"old data"),self.runs()); self.assertEqual(("went-back",new,why),tuple(said["last"][k] for k in ("outcome","commit","why")))
                self.assertFalse((self.home/"under-way.json").exists()); self.assertEqual("",git(self.here,"status","--porcelain"))
                self.turn(4000); self.assertEqual([],self.atlas.did,"never again by itself")
    def cut(self,at):
        """The computer goes off at this step."""
        self.commit("a","1"); real = self.atlas.step
        def step(name):
            real(name)
            if name==at: raise KeyboardInterrupt
        self.atlas.step = step
        with self.assertRaises(KeyboardInterrupt): self.turn(700,may=True)
        self.atlas.step = real; self.assertTrue((self.home/"under-way.json").exists())
    def test_cut_short_and_good_is_finished(self):
        self.cut("works"); said = self.turn(9*3600,may=False); self.assertEqual("updated",said["last"]["outcome"]); self.assertEqual("new data",self.runs()[2]); self.assertFalse((self.home/"under-way.json").exists())
    def test_cut_short_before_the_new_one_ran_goes_back(self):
        for at in ("stop","freeze"):
            with self.subTest(at): self.cut(at); said = self.turn(9*3600,may=False); self.assertEqual(("went-back","cut-short"),(said["last"]["outcome"],said["last"]["why"])); self.assertEqual((self.first,self.first,"old data"),self.runs()); self.state_gone()
    def state_gone(self): (self.home/"state.json").unlink()
    def test_cut_short_and_bad_goes_back_only_while_the_copy_is_fresh(self):
        self.cut("works"); self.atlas.bad = {"check"}; self.turn(600,may=False); self.assertEqual((self.first,self.first,"old data"),self.runs())
        self.state_gone(); self.atlas.bad = set(); self.cut("works"); self.atlas.bad = {"check"}; self.atlas.data = "a day of work"; said = self.turn(9*3600,may=False)
        self.assertEqual(("stuck","a day of work"),(said["last"]["outcome"],self.runs()[2]))
        self.turn(may=True,pull=self.press()); self.assertEqual([],self.atlas.did,"a person has to look first")
    def test_a_check_that_ends_too_late_leaves_the_data_to_a_person(self):
        real = self.atlas.works
        def slow(sha,before): self.time += u.FRESH; self.atlas.data = "a day of work"; return real(sha,before)
        self.commit("a","1"); self.atlas.works,self.atlas.bad = slow,{"check"}; said = self.turn(700,may=True)
        self.assertEqual(("stuck","a day of work"),(said["last"]["outcome"],self.runs()[2])); self.assertNotIn("thaw",self.atlas.did); self.assertTrue((self.home/"under-way.json").exists())
    def test_going_back_is_tried_a_few_times(self):
        self.commit("a","1"); self.atlas.bad = {"check","thaw"}
        with self.assertRaises(RuntimeError): self.turn(700,may=True)
        for _ in range(u.TRIES-1):
            with self.assertRaises(RuntimeError): self.turn(180)
        self.turn(60); self.assertEqual([],self.atlas.did,"not every minute")
        self.assertEqual("stuck",self.turn(180)["last"]["outcome"])
        self.assertEqual(["up"],self.atlas.did,"some version has to carry the news")
        self.atlas.bad = set(); t = self.make(); t.by_hand(); self.assertEqual((self.first,self.first,"old data"),self.runs()); self.assertFalse((self.home/"under-way.json").exists())
    def test_once_a_person_has_settled_it_nothing_keeps_saying_stuck(self):
        self.commit("a","1"); self.atlas.bad = {"check","thaw"}
        with self.assertRaises(RuntimeError): self.turn(700,may=True)
        self.assertEqual("stuck",self.turn(4000)["last"]["outcome"]); self.assertEqual("stuck",self.turn()["last"]["outcome"])
        self.atlas.bad = set(); (self.home/"under-way.json").unlink(); self.assertIsNone(self.turn()["last"])
    def test_cut_short_while_the_old_one_is_named_again(self):
        """Somebody starts Atlas by hand before the next turn. The old version must not get what the new one wrote."""
        self.commit("a","1"); self.atlas.bad = {"check"}; tag,cut = u.docker,[1]
        def docker(*args,**kw):
            if args[0]=="tag" and args[1]==self.first and args[2].endswith(":latest") and cut: cut.pop(); raise RuntimeError("cut short")
            return tag(*args,**kw)
        with patch.object(u,"docker",docker):
            with self.assertRaises(RuntimeError): self.turn(700,may=True)
            self.atlas.up(); self.assertEqual("new data",self.atlas.data); self.assertEqual("went-back",self.turn(180)["last"]["outcome"])
        self.assertEqual((self.first,self.first,"old data"),self.runs())
    def test_going_back_before_the_new_one_ran_is_never_given_up(self):
        self.commit("a","1"); self.atlas.bad = {"freeze","up"}
        with self.assertRaises(RuntimeError): self.turn(700,may=True)
        for _ in range(u.TRIES+5):
            with self.assertRaises(RuntimeError): self.turn(1900)
        self.turn(); self.assertEqual([],self.atlas.did,"not every minute")
        self.atlas.bad = set(); self.assertEqual("went-back",self.turn(1900)["last"]["outcome"])
    def test_a_press_is_used_once_even_when_its_turn_is_cut_short(self):
        self.commit("a","1"); self.turn(700); self.atlas.bad = {"check","thaw"}; press = self.press()
        with self.assertRaises(RuntimeError): self.turn(pull=press)
        self.atlas.bad = {"check"}; self.atlas.up = lambda:self.atlas.step("up") or setattr(self.atlas,"live",self.atlas.images["latest"])
        said = self.turn(); self.assertEqual(1,self.atlas.did.count("up")); self.assertEqual(("went-back",press["asked"]),(said["last"]["outcome"],said["answered"]))
    def test_git_that_stumbles_costs_no_outage(self):
        new = self.commit("a","1"); (self.here/".git/index.lock").touch(); self.code.changed = lambda:False; said = self.turn(700,may=True)
        self.assertEqual(("failed","computer"),(said["last"]["outcome"],said["last"]["why"])); self.assertNotIn("stop",self.atlas.did); self.assertFalse((self.home/"under-way.json").exists())
        self.assertTrue((self.here/".git/index.lock").exists(),"it may belong to a Git that works right now"); (self.here/".git/index.lock").unlink()
        del self.code.changed; self.turn(4000); self.assertEqual(new,self.runs()[0])
    def test_power_lost_while_git_writes_is_put_right(self):
        self.commit("a","1"); real = self.code.git
        def cut(*args,**kw):
            if args[0]=="merge": (self.here/"a").write_text("half"); (self.here/"atlas/app.py").write_text("half"); (self.here/".git/index.lock").touch(); os.utime(self.here/".git/index.lock",(1e9,1e9)); raise KeyboardInterrupt
            return real(*args,**kw)
        self.code.git = cut
        with self.assertRaises(KeyboardInterrupt): self.turn(700,may=True)
        self.code.git = real; said = self.turn(may=False); self.assertEqual(("went-back",None),(said["last"]["outcome"],said["trouble"])); self.assertNotIn("stop",self.atlas.did)
        self.assertEqual("",git(self.here,"status","--porcelain")); self.turn(4000,pull=self.press()); self.assertNotEqual(self.first,self.runs()[0])
    def test_a_lock_left_by_a_power_cut_does_not_stop_later_updates(self):
        new = self.commit("a","1"); lock = self.here/".git/index.lock"; lock.touch(); os.utime(lock,(1e9,1e9))
        self.turn(700,may=True); self.assertEqual(new,self.runs()[0]); self.assertFalse(lock.exists())
    def test_half_a_file_with_an_accent_is_put_aside_too(self):
        new = self.commit("café.txt","1"); git(self.here,"fetch","-q","origin","main"); (self.here/"café.txt").write_text("half")
        self.assertTrue(self.code.restore(self.first,new,[])); self.assertEqual("",git(self.here,"status","--porcelain"))
    def test_files_that_git_does_not_know_stay_where_they_are(self):
        self.commit("a","1"); (self.here/"atlas/compose.mine.yaml").write_text("mine"); self.atlas.bad = {"check"}; said = self.turn(700,may=True)
        self.assertEqual("went-back",said["last"]["outcome"]); self.assertEqual("mine",(self.here/"atlas/compose.mine.yaml").read_text()); self.assertEqual("",git(self.here,"stash","list"))
    def test_a_version_before_that_already_runs_is_not_stopped_again(self):
        self.commit("a","1"); self.atlas.bad = {"freeze","up"}
        with self.assertRaises(RuntimeError): self.turn(700,may=True)
        self.atlas.runs = lambda image:True; self.assertEqual("went-back",self.turn(700)["last"]["outcome"]); self.assertEqual([],self.atlas.did)
    def test_a_press_waits_for_what_runs_before_anything_is_built(self):
        self.commit("a","1"); self.turn(700,pull=self.press(),free=False); self.assertEqual([],self.atlas.did); self.assertIsNone(self.told[-1]["answered"])
    def test_a_lost_table_and_a_half_empty_one_are_noticed(self):
        a = u.Atlas(self.code,"made-up","http://127.0.0.1:1"); a.compose = lambda *x,**k:"id"; a.answers = lambda:True
        with patch.object(u,"docker",lambda *x,**k:"sha"):
            for left,said in ((dict(gig_shifts=500),None),(dict(gig_shifts=200),"gone"),({},"gone")):
                a.look = lambda:dict(whole=True,counts=left,apps=["gig_shifts"]); found = a.works("sha",dict(gig_shifts=500,audit=9)); self.assertTrue(found is None if said is None else said in found)
    def test_the_backup_is_made_before_the_last_question(self):
        self.commit("a","1"); order = self.atlas.did; tell = u.Turn.tell
        def noted(turn,*args): order.append("ask "+(args[0] if args else "idle")); return tell(turn,*args)
        with patch.object(desktop_backup,"fresh",lambda f,h:False), patch.object(u.Turn,"tell",noted): self.turn(700,may=True)
        i = order.index("ask switching"); self.assertEqual(["backup","ask switching","stop","freeze"],order[i-1:i+3])
    def test_code_that_was_updated_by_hand_and_not_built_is_named(self):
        self.commit("a","1"); self.atlas.images["latest"] = "c"*40; said = self.turn(700,may=True); self.assertEqual("image",said["trouble"]); self.assertEqual([],self.atlas.did)
    def test_a_broken_journal_needs_a_person(self):
        (self.home/"under-way.json").write_text("{half"); self.commit("a","1"); self.assertEqual("stuck",self.turn(700,may=True)["last"]["outcome"]); self.assertEqual(["up"],self.atlas.did)

class Volume(unittest.TestCase):
    """What runs beside the stopped database, with a folder in place of the volume."""
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.state = Path(d.name); self.put("old")
    def put(self,text):
        c = sqlite3.connect(self.state/"atlas.db"); c.execute("CREATE TABLE IF NOT EXISTS t(x)"); c.execute("INSERT INTO t VALUES(?)",(text,)); c.commit(); c.close()
    def rows(self,name):
        c = sqlite3.connect(self.state/name)
        try: return [x for x, in c.execute("SELECT x FROM t")]
        finally: c.close()
    def go(self,script,name):
        code = script.replace("/state/",self.state.as_posix()+"/").replace("from settings import database","database=lambda:"+repr((self.state/"atlas.db").as_posix()))
        return subprocess.run([sys.executable,"-c",code,name],check=True,capture_output=True,text=True).stdout
    def test_what_a_failed_version_wrote_is_never_lost(self):
        self.assertEqual({"t":1},json.loads(self.go(u.FREEZE,"1"))); self.put("new"); self.go(u.THAW,"1"); self.go(u.THAW,"1")
        self.assertEqual(["old"],self.rows("atlas.db")); self.assertEqual(["old","new"],self.rows("failed-update-1-1.db")); self.assertEqual(1,len(list(self.state.glob("failed-*"))))
        self.put("newer"); self.go(u.THAW,"1"); self.assertEqual((["old"],["old","newer"]),(self.rows("atlas.db"),self.rows("failed-update-1-2.db")))
    def test_a_copy_that_fails_leaves_no_half_file(self):
        (self.state/"atlas.db").write_bytes(b"SQLite format 3\0"+b"damaged"*600)
        with self.assertRaises(subprocess.CalledProcessError): self.go(u.FREEZE,"1")
        self.assertEqual(["atlas.db"],sorted(p.name for p in self.state.iterdir()))
    def test_the_last_five_are_kept(self):
        for i in range(7): self.go(u.FREEZE,str(i))
        self.assertEqual([f"before-update-{i}.db" for i in range(2,7)],sorted(p.name for p in self.state.glob("before-*")))
        for p in self.state.glob("before-*"): os.utime(p,(4e9,4e9))      # made while the clock was ahead
        self.go(u.FREEZE,"0"); self.assertTrue((self.state/"before-update-0.db").exists())

class Trial(unittest.TestCase):
    def test_it_gets_what_a_start_needs_and_no_secret(self):
        set_up = dict(ATLAS_PASSKEYS="on",ATLAS_TS_HOST="made-up.example.ts.net",ATLAS_PRACTICE="off",ATLAS_OWNER_TOKEN="secret",ATLAS_JOB_FETCH="on")
        for environment,names in ((set_up,["ATLAS_PASSKEYS","ATLAS_TS_HOST","ATLAS_PRACTICE"]),(dict(set_up,ATLAS_PASSKEYS="",ATLAS_TS_HOST=None,ATLAS_PRACTICE=""),[]),(None,[])):
            ran = []
            def command(args,wait=300,env=None,**kw):
                if "config" in args: return json.dumps(dict(services=dict(atlas=dict(environment=environment))))
                ran.append((args,env)); return 'words before\n{"shape": false, "tables": []}'
            with tempfile.NamedTemporaryFile() as f, patch.object(u,"command",command), patch.object(desktop_backup,"docker",lambda:"docker"), patch.dict(os.environ,clear=True):
                self.assertEqual(dict(shape=False,tables=[]),(a := u.Atlas(u.Code(here),"atlas","http://127.0.0.1:1")).trial(f.name,a.settings()))
            (args,env), = ran; self.assertEqual(names,[args[i+1] for i,x in enumerate(args) if x=="-e"]); self.assertLess(args.index("none"),args.index("atlas-atlas:next"))
            self.assertEqual({n:set_up[n] for n in names},{k:v for k,v in env.items() if k.startswith("ATLAS")}); self.assertNotIn("made-up.example.ts.net"," ".join(args))

    def test_a_step_that_reads_the_whole_database_may_take_long(self):
        waits = []
        def command(args,wait=300,**kw): waits.append(wait); return "{}"
        with tempfile.NamedTemporaryFile() as f, patch.object(u,"command",command), patch.object(desktop_backup,"docker",lambda:"docker"):
            a = u.Atlas(u.Code(here),"atlas","http://127.0.0.1:1"); a.trial(f.name,{}); a.volume_run(u.FREEZE,"x"); a.look()
        self.assertEqual([desktop_backup.DATA_WAIT]*3,waits)

def compose_here():
    try: return bool(shutil.which("docker")) and subprocess.run(["docker","compose","version"],capture_output=True,timeout=60).returncode==0
    except (OSError,subprocess.SubprocessError): return False

@unittest.skipUnless(compose_here(),"needs Docker Compose. It asks nothing of Docker's service")
class Settings(unittest.TestCase):
    """The build step with the real Compose. Only the image itself is not built."""
    BASE = 'services:\n  atlas:\n    build: {context: "..", dockerfile: atlas/Dockerfile}\n'
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); d = Path(d.name); self.main,self.here = d/"main",d/"here"; (self.main/"atlas").mkdir(parents=True)
        git(self.main,"init","-q","-b","main"); self.put("compose.yaml",self.BASE); self.put("Dockerfile","FROM scratch\n"); self.commit()
        subprocess.run(["git","clone","-q","--no-hardlinks",str(self.main),str(self.here)],check=True); self.built = []
        real = u.docker
        def docker(*args,**kw): return self.built.append(args) if args[0]=="build" else real(*args,**kw)
        p = patch.object(u,"docker",docker); p.start(); self.addCleanup(p.stop)
        self.code = u.Code(self.here); self.atlas = u.Atlas(self.code,"made-up","http://127.0.0.1:1")
    def put(self,name,text): (self.main/"atlas"/name).write_text(text,encoding="utf-8")
    def commit(self): git(self.main,"add","-A"); git(self.main,"commit","-q","-m","Made up"); return git(self.main,"rev-parse","HEAD")
    def build(self):
        sha = self.commit(); self.code.fetch(); return self.atlas.build(sha)
    def test_what_was_compared_is_what_the_checkout_reads_once_it_holds_the_version(self):
        self.put("compose.yaml",self.BASE+'    labels: {made.up: x}\n'); self.assertEqual([],self.build()[0])
        self.assertFalse(self.atlas.same(self.atlas.read)); git(self.here,"merge","-q","--ff-only","origin/main"); self.assertTrue(self.atlas.same(self.atlas.read))
    def test_nothing_from_outside_the_checkout_is_brought_in(self):
        there = "https://example.invalid/made-up.git#main"
        for name,text in (("compose.yaml",f'include: ["{there}"]\n'+self.BASE),("compose.yaml",'include: ["oci://example.invalid/made-up:1"]\n'+self.BASE),
                ("compose.yaml",self.BASE+f'  more:\n    extends: {{file: "{there}", service: more}}\n'),("compose.yaml",f'services:\n  atlas:\n    build: "{there}"\n'),
                ("compose.yaml",self.BASE+'  more:\n    build: {context: "..", additional_contexts: {x: "docker-image://made-up"}}\n'),
                ("docker-compose.later.yml",f'include: ["{there}"]\n'),
                ("compose.later.yaml",f'include: ["{there}"]\nservices:\n  later:\n    image: ${{MADE_UP:?no}}\n'),
                ("compose.later.yaml",f'include: ["{there}"]\n')):      # a file that this computer does not use yet
            with self.subTest(text):
                self.put("compose.yaml",self.BASE); self.put(name,text)
                with self.assertRaises(u.Outside): self.build()
                (self.main/"atlas"/name).unlink()
        self.assertEqual([],self.built)
    def test_the_files_of_atlas_itself_pass(self):
        for f in (here.parent/"atlas").glob("compose*.yaml"): shutil.copy(f,self.main/"atlas"/f.name)
        (self.here/"atlas/.env").write_text("ATLAS_OWNER_TOKEN=made-up\n"); self.build(); self.assertTrue(self.built)

class Rules(unittest.TestCase):
    def test_every_program_outside_the_container_is_named(self):
        root,seen,todo = here.parent,set(),[p for f in ("install","linux") for p in (here.parent/f).glob("*.py") if not p.name.startswith("test_")]+[here.parent/"atlas"/n for n in ("worker.py","loop.py","box.py","gatekeeper.py")]
        while todo:
            p = todo.pop()
            if p in seen or not p.is_file() or p.name=="app.py": continue      # trial.py loads that inside the image only
            seen.add(p); tree = ast.parse(p.read_text(encoding="utf-8"))
            names = {a.name for n in ast.walk(tree) if isinstance(n,ast.Import) for a in n.names}|{n.module for n in ast.walk(tree) if isinstance(n,ast.ImportFrom) and n.module}
            todo += [root/f/(n.split(".")[0]+".py") for n in names for f in ("atlas","install","linux","tools")]
        missing = [p.relative_to(root).as_posix() for p in seen if not u.program(p.relative_to(root).as_posix())]; self.assertIn(root/"tools/loc.py",seen)
        self.assertEqual([],missing,"Name it in PROGRAMS in install/updater.py")
        self.assertEqual([],u.holds(["atlas/app.py","README.md","install/test_plan.py","atlas/index.html"])); self.assertEqual([],u.holds(["compose.yaml","atlas/compose.yaml","verify.py","atlas/requirements.txt","atlas/requirements-check.txt"])); self.assertEqual(["settings"],u.holds(["atlas/.env"]))
        for name in ("atlas/deliver.py","atlas/deliveries.py"): self.assertEqual(["programs"],u.holds([name]))      # in the container, but with a key that could merge
        self.assertEqual(["programs"],u.holds(["install/first-job/run.py"])); self.assertEqual(["programs"],u.holds(["atlas/box.Dockerfile"]))
    def test_a_file_that_takes_the_place_of_a_program_is_held(self):
        for name in ("atlas/uuid.py","atlas/json/__init__.py","atlas/Json.pyd","ATLAS/loop.py","atlas/recovery/__init__.py","atlas/ctypes/x.pyw","install/ctypes.pyd","install/loc/__init__.py","linux/run.cmd","atlas/reporter.py","atlas/loc.py","atlas/recovery.pyd","atlas/offsite_backup/__init__.py","tools/loc/__init__.py","atlas/__pycache__/recovery.cpython-312.pyc","Install/updater.py","tools/loc.py"): self.assertEqual(["programs"],u.holds([name]),name)
        for name in (".env","atlas/.env","ATLAS/.ENV"): self.assertEqual(["settings"],u.holds([name]),name)
        ours = subprocess.run(["git","ls-files"],cwd=here.parent,capture_output=True,text=True).stdout.split("\n")
        for name in (n for n in ours if n.startswith(("atlas/page/","atlas/smoke_","atlas/test_","atlas/job_","docs/ai/specs/")) or n.endswith(".md") and not n.startswith("atlas/gate/")): self.assertEqual([],u.holds([name]),name)
    def test_what_decides_an_image_or_the_checks_waits_like_a_program(self):
        for name in ("atlas/Dockerfile","atlas/Dockerfile.dockerignore","atlas/box-atlas.Dockerfile",".dockerignore","atlas/.dockerignore",".github/workflows/verify.yml",
                ".github/workflows/more.yml",".github/actions/x/action.yml","atlas/advisors.py","atlas/shapes.py","tools/subprocess.py",
                *(f"atlas/{n}.py" for n in u.UNLISTED),"atlas/_wmi/__init__.py","atlas/_wmi.pyd"): self.assertEqual(["programs"],u.holds([name]),name)
    def test_the_images_install_only_packages_with_the_recorded_content(self):
        root = here.parent/"atlas"; said = (root/"requirements.txt").read_text(encoding="utf-8").replace("\\\n"," ")
        pins = [line for line in said.splitlines() if line and not line.lstrip().startswith("#")]
        self.assertEqual([],[line for line in pins if "--hash=sha256:" not in line])
        for file in root.glob("*Dockerfile"):
            for line in file.read_text(encoding="utf-8").splitlines():
                if "pip install" in line: self.assertIn("--require-hashes",line,file.name)
    def github(self,run=None,**jobs):
        sha = "a"*40; run = dict(dict(id=5,run_number=3,head_sha=sha,event="push",head_branch="main",path=".github/workflows/verify.yml",status="completed",conclusion="success"),**(run or {}))
        found = [dict(name=n,head_sha=sha,status="completed",conclusion=jobs.get(n,"success")) for n in u.JOBS if jobs.get(n,1)]
        with patch.object(u,"ask",lambda path:dict(jobs=found) if "/jobs" in path else dict(workflow_runs=[run])): return u.checked("made/up",sha)
    def test_only_a_run_for_this_very_commit_of_main_counts(self):
        self.assertEqual("passed",self.github())
        for wrong in (dict(event="pull_request"),dict(head_branch="other"),dict(head_sha="b"*40),dict(path=".github/workflows/loc.yml")): self.assertEqual("unknown",self.github(wrong),wrong)
        self.assertEqual("running",self.github(dict(status="in_progress",conclusion=None)))
        for end in ("failure","cancelled","skipped"): self.assertEqual("failed",self.github(dict(conclusion=end)))
        for job in ("skipped","failure",None): self.assertEqual("failed",self.github(docker=job))
    def test_the_address_is_this_computer(self):
        with self.assertRaises(SystemExit), patch("sys.stderr",io.StringIO()): u.options(["--backup","x","--base","https://example.com"])

if __name__=="__main__": unittest.main()
