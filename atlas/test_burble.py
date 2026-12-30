"""BURBLE-02, SKY-1 to SKY-3: the owner's Burble settings stay private and come over whole. Every value here is made up."""
import contextlib, io, json, os, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import httpx
from api_case import OWNER, ApiCase, lasting
import app, burble_import, recovery

HOME = (12.3456,-34.5678)     # in the ocean
EXPORT = dict(version=1,columns="2",boards=[dict(dzId=900001,name="Example North"),dict(dzId=900004,name="Example Unplaced")],
    weather=dict(homeLat=HOME[0],homeLon=HOME[1],maxDistanceMi=175,preferences=dict(minimumCeilingFt=6500,maximumWindKt=17,maximumPrecipChance=25,minimumVisibilitySm=6),
        hiddenDzIds=[900003],dzOverrides={"900002":dict(lat=11.2233,lon=-31.4455,label="Example field",icaoId=None)},weights=dict(wind=3)))
PLACES = [dict(name="Example North",dzId=900001,lat=12.5,lon=-34.5,state="Example",geoConfidence="manual"),dict(name="Example Field ",dzId=900002),
          dict(name="Example Wrong",dzId=900003,lat=12.1,lon=-34.1,geoConfidence="low"),dict(name="Example Unplaced",dzId=900004)]
PRIVATE = ("12.34","34.56","11.22","31.44","Example","9000","6500","175")
def changed(base,path,value):
    new = json.loads(json.dumps(base)); at = new
    for k in path[:-1]: at = at[k]
    at[path[-1]] = value
    return new

class Private(ApiCase):
    def setUp(self):
        super().setUp()
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.folder = Path(d.name)
    def write(self,export=EXPORT,places=PLACES):
        (self.folder/"s.json").write_text(json.dumps(export),encoding="utf-8")
        (self.folder/"p.json").write_text(json.dumps(places),encoding="utf-8-sig")      # the older file begins with a mark
        return self.folder/"s.json",self.folder/"p.json"
    def bring(self,export=EXPORT,places=PLACES,**more): return burble_import.bring(burble_import.read(*self.write(export,places)),self.http,OWNER,**more)
    def change(self,revision,s,code=200):
        r = self.post("owner","burble/settings",revision=revision,settings=json.dumps(s)); self.assertEqual(code,r.status_code,r.text)
        return r.json()

class Settings(Private):
    def test_only_the_owner(self):
        self.scoped("agent","read","task","memory","home","worker","report")
        for path in ("burble","burble/weather?day=2026-12-28"): self.get("agent",path,403)
        self.refused(403,"agent","burble/settings",revision=1,settings="{}"); self.refused(403,"agent","burble/import",settings="{}",places="[]")
        self.assertEqual(401,self.http.get("/v1/burble").status_code)
    def test_they_start_empty_last_and_refuse_an_old_view(self):
        first = self.get("owner","burble")
        self.assertEqual((1,None,None,[],[],False),(first["revision"],first["settings"]["homeLat"],first["settings"]["homeLon"],first["settings"]["boards"],first["places"],first["fetching"]))
        new = dict(first["settings"],homeLat=HOME[0],homeLon=HOME[1],columns=3)
        self.assertEqual(dict(revision=2),self.change(1,new))
        self.assertEqual(new,self.get("owner","burble")["settings"])
        self.assertIn("Refresh first",self.change(1,dict(new,columns=1),409)["detail"])
        self.assertEqual(new,self.get("owner","burble")["settings"])
    def test_a_repeated_request_changes_once(self):
        body = dict(revision=1,settings=json.dumps(dict(homeLat=1,homeLon=2)))
        self.assertEqual(*(self.post("owner","burble/settings","same",**body).json() for _ in range(2)))
        self.assertEqual(2,self.get("owner","burble")["revision"])
        self.assertEqual(409,self.post("owner","burble/settings","same",**dict(body,settings="{}")).status_code)
    def test_a_bad_value_is_refused_by_the_name_of_its_field(self):
        self.bring(); good = self.get("owner","burble")["settings"]
        wrong = [(("homeLat",),91.2345,"homeLat"),(("homeLat",),None,"both numbers"),(("homeLat",),0,"is 0"),(("homeLon",),0,"is 0"),(("homeLon",),-0.0,"is 0"),(("hiddenDzIds",),[2**53],"at most 9,007,199,254,740,991"),(("dzOverrides",),{str(2**53):dict(lat=1,lon=1)},"dzOverrides, entry"),(("boards",),[dict(dzId=n,name="x") for n in range(1,502)],"boards has to be at most this long: 500"),(("homeLat",),"12.3456","homeLat"),(("homeLat",),True,"homeLat"),(("maxDistanceMi",),24,"maxDistanceMi has to be at least 25"),(("maxDistanceMi",),1001,"maxDistanceMi has to be at most 1,000"),
            (("columns",),4,"columns"),(("hiddenDzIds",),[900003,900003],"twice"),(("hiddenDzIds",),[0],"hiddenDzIds, entry 1"),(("boards",),EXPORT["boards"]*2,"twice"),(("boards",0,"name"),"","boards, entry 1, name"),
            (("dzOverrides","900002","lat"),-90.5,"dzOverrides, entry, lat"),(("dzOverrides",),{"0900002":dict(lat=1,lon=1)},"dzOverrides, entry"),(("Secret 12.3456",),1,"entry")]
        for name,low,high in (("minimumCeilingFt",3000,14000),("maximumWindKt",8,27),("maximumPrecipChance",5,95),("minimumVisibilitySm",4,10)):
            wrong += [(("preferences",name),v,"preferences, "+name) for v in (low-1,high+1,None)]
            for v in (low,high): self.change(self.get("owner","burble")["revision"],changed(good,("preferences",name),v))
        revision = self.get("owner","burble")["revision"]
        for path,value,words in wrong:
            said = self.change(revision,changed(good,path,value),422)["detail"]
            self.assertIn(words,said); self.assertFalse([w for w in PRIVATE if w in said],said)
        for text in ("","{","[]",'{"homeLat":NaN,"homeLon":1}','{"homeLat":0,"homeLon":0}'): self.assertEqual(422,self.post("owner","burble/settings",revision=revision,settings=text).status_code,text)
        self.assertEqual(revision,self.get("owner","burble")["revision"])
    def test_the_largest_drop_zone_number_is_kept(self):
        most = 2**53-1; self.change(1,dict(hiddenDzIds=[most],dzOverrides={str(most):dict(lat=1,lon=1)}))
        self.assertEqual(([most],[str(most)]),((s := self.get("owner","burble")["settings"])["hiddenDzIds"],list(s["dzOverrides"])))
    def test_nothing_private_reaches_the_records(self):
        self.bring(); s = self.get("owner","burble")["settings"]
        self.change(2,dict(s,maxDistanceMi=176)); self.change(2,s,409); self.change(3,changed(s,("homeLat",),912.3456),422); self.get("owner","audit")
        kept = lasting(json.dumps([self.sql("SELECT * FROM audit"),self.sql("SELECT * FROM request_log")]))
        self.assertIn("burble:import",kept); self.assertFalse([w for w in PRIVATE if w in kept])
    def test_a_recovery_copy_keeps_them(self):
        self.bring(); before = self.sql("SELECT * FROM burble_settings"),self.sql("SELECT * FROM burble_places")
        recovery.check(self.path,self.path+".copy"); self.path += ".copy"
        self.assertEqual(before,(self.sql("SELECT * FROM burble_settings"),self.sql("SELECT * FROM burble_places")))

class Importing(Private):
    def state(self): here = self.get("owner","burble"); return here["revision"],here["places_revision"]
    def test_whole_and_once(self):
        files = self.write(); before = [f.read_bytes() for f in files]
        self.assertEqual(dict(settings="imported",places="imported"),self.bring())
        here = self.get("owner","burble"); w = EXPORT["weather"]
        self.assertEqual({**{k:v for k,v in w.items() if k!="weights"},"boards":EXPORT["boards"],"columns":2},here["settings"])
        self.assertEqual([{**p,"name":p["name"].strip()} for p in PLACES],here["places"])
        self.assertEqual(dict(settings="same",places="same"),self.bring()); self.assertEqual((2,2),self.state())
        self.assertEqual((before,["p.json","s.json"]),([f.read_bytes() for f in files],sorted(os.listdir(self.folder))))
    def test_what_changed_in_atlas_stays(self):
        self.bring(); s = self.get("owner","burble")["settings"]; self.change(2,dict(s,maxDistanceMi=300))
        self.assertEqual(dict(settings="kept",places="same"),self.bring()); self.assertEqual(300,self.get("owner","burble")["settings"]["maxDistanceMi"])
        self.assertEqual(dict(settings="imported",places="same"),self.bring(replace=True)); self.assertEqual(175,self.get("owner","burble")["settings"]["maxDistanceMi"])
    def test_the_list_alone_leaves_the_settings(self):
        def alone(places=PLACES,**more): return burble_import.bring(burble_import.read(None,self.write(places=places)[1]),self.http,OWNER,**more)
        fresh = self.get("owner","burble")["settings"]
        self.assertEqual(dict(places="imported"),alone()); here = self.get("owner","burble")
        self.assertEqual((fresh,len(PLACES),(1,2)),(here["settings"],len(here["places"]),self.state())); self.assertIsNone(here["settings"]["homeLat"])
        self.assertEqual(dict(places="same"),alone())
        self.assertEqual(dict(settings="imported",places="same"),self.bring())       # an export can still follow
        self.change(2,dict(self.get("owner","burble")["settings"],maxDistanceMi=300)); typed = self.get("owner","burble")["settings"]
        self.assertEqual(dict(places="kept"),alone(PLACES[:2])); self.assertEqual(dict(places="imported"),alone(PLACES[:2],replace=True))
        self.assertEqual((typed,2,(3,3)),(self.get("owner","burble")["settings"],len(self.get("owner","burble")["places"]),self.state()))
    def test_a_setting_typed_during_the_list_import_is_not_lost(self):
        class Busy:
            def get(me,*a,**k): return self.http.get(*a,**k)
            def post(me,*a,**k): self.change(1,dict(self.get("owner","burble")["settings"],maxDistanceMi=300)); return self.http.post(*a,**k)
        with self.assertRaisesRegex(burble_import.Problem,"at the same moment"): burble_import.bring(burble_import.read(None,self.write()[1]),Busy(),OWNER)
        self.assertEqual(300,self.get("owner","burble")["settings"]["maxDistanceMi"])
    def test_one_bad_value_stops_all_of_it(self):
        cases = [(changed(EXPORT,p,v),PLACES) for p,v in ((("weather","homeLat"),0),(("weather","homeLat"),None),(("weather","homeLat"),"1"),(("weather","maxDistanceMi"),True),(("weather","homeLat"),0),(("weather","homeLon"),0),(("weather","preferences","maximumWindKt"),40),
            (("weather","dzOverrides","900002"),5),(("weather","dzOverrides","900002","extra"),5),(("weather","hiddenDzIds"),"900003"),(("boards",0,"dzId"),0),(("boards",1,"dzId"),900001),(("columns",),"4"),(("columns",),2),(("version",),2))]
        cases += [(EXPORT,changed(PLACES,p,v)) for p,v in (((1,"dzId"),900001),((1,"dzId"),"900002"),((0,"lat"),91),((0,"lat"),None),((0,"extra"),1),((3,"name"),""),((3,"name"),None))]+[(EXPORT,[]),(EXPORT,{})]
        for export,places in cases:
            with self.assertRaises(burble_import.Problem,msg=str((export,places))) as stop: self.bring(export,places)
            self.assertFalse([w for w in PRIVATE if w in str(stop.exception)],stop.exception)
            self.assertEqual((1,1),self.state())
    def test_what_the_older_page_can_hold_is_taken(self):
        for miles,taken in ((25,25),(1000,1000),(0,250),(24.9,250),(2000,250)):
            export = changed(EXPORT,("weather","maxDistanceMi"),miles); export["boards"] = [dict(dzId=n,name="x") for n in range(1,501)]
            export["weather"]["dzOverrides"]["900002"]["label"] = "x"*130
            self.assertIn(self.bring(export,replace=True)["settings"],("imported","same")); self.assertEqual(taken,self.get("owner","burble")["settings"]["maxDistanceMi"])
            out = io.StringIO(); s,p = map(str,self.write(export))
            with contextlib.redirect_stdout(out): burble_import.main(["--settings",s,"--places",p])
            self.assertEqual(taken!=miles,"so 250 is taken" in out.getvalue()); self.assertNotIn("2000",out.getvalue())
        with self.assertRaisesRegex(burble_import.Problem,"at most this long: 400"): self.bring(places=[dict(name="x",dzId=n) for n in range(1,402)])
    def test_a_file_that_is_not_finished_is_refused(self):
        s,p = self.write()
        for data in (b"",s.read_bytes()[:-5],b"\xff\xfe",b'{"version":NaN}',b"["*100000):
            s.write_bytes(data)
            with self.assertRaisesRegex(burble_import.Problem,"empty, damaged"): burble_import.read(s,p)
        with self.assertRaisesRegex(burble_import.Problem,"no file with the drop zones"): burble_import.read(self.write()[0],self.folder/"none")
        with patch.object(Path,"read_bytes",side_effect=[b"a",b"b"]),self.assertRaisesRegex(burble_import.Problem,"being changed"): burble_import.read(s,p)
    def test_only_a_safe_address_and_only_atlas(self):
        for url,ok in {"https://atlas.example":1,"http://localhost:8080":1,"http://127.0.0.1:1":1,"http://atlas.example":0,"http://localhost.example":0,"localhost:80":0,"http://localhost:x":0,"":0}.items(): self.assertEqual(bool(ok),burble_import.safe(url),url)
        class Other:
            def post(me,*a,**k): return httpx.Response(200,text=me.text)
        other = Other(); given = burble_import.read(*self.write())
        for other.text in ("<html>",'{"ok":true}',"[]"):
            with self.assertRaisesRegex(burble_import.Problem,"does not answer like Atlas"): burble_import.bring(given,other,"x")
    def test_a_difference_is_found(self):
        class Wrong:
            def post(me,*a,**k): return self.http.post(*a,**k)
            def get(me,*a,**k): here = self.http.get(*a,**k).json(); here["places"].pop(); return httpx.Response(200,json=here)
        with self.assertRaisesRegex(burble_import.Problem,"not hold the same places"): burble_import.bring(burble_import.read(*self.write()),Wrong(),OWNER)
    def test_the_command_prints_counts_only(self):
        out = io.StringIO(); s,p = map(str,self.write()); run = ["--settings",s,"--places",p]
        class Client:
            def __init__(me,**kw): pass
            def __enter__(me): return self.http
            def __exit__(me,*a): pass
        with contextlib.redirect_stdout(out),contextlib.redirect_stderr(out):
            self.assertEqual(0,burble_import.main(run)); self.assertEqual((1,1),self.state())
            with patch.object(burble_import.httpx,"Client",Client):
                self.assertEqual(0,burble_import.main([*run,"--url","http://localhost"]))
                self.change(2,dict(self.get("owner","burble")["settings"],columns=1)); self.assertEqual(0,burble_import.main([*run,"--url","http://localhost"]))
            self.assertEqual(1,burble_import.main([*run,"--url","http://atlas.example"]))
            with patch.dict(os.environ,{"ATLAS_OWNER_TOKEN":""}): self.assertEqual(1,burble_import.main([*run,"--url","http://localhost"]))
        few = io.StringIO()
        with contextlib.redirect_stdout(few),patch.object(burble_import.httpx,"Client",Client):
            for more in ([],["--url","http://localhost"]): self.assertEqual(0,burble_import.main(["--places",p,*more]))
        self.assertIn("a list of 4 drop zones. The settings in Atlas stay",few.getvalue()); self.assertIn("The places were already there",few.getvalue())
        self.assertNotIn("The settings were",few.getvalue()); self.assertFalse([w for w in PRIVATE if w in few.getvalue()])
        for words in ("2 boards, 1 hidden, 1 corrected positions and a list of 4 drop zones","settings were imported and match","settings DIFFER","has to start with https"): self.assertIn(words,out.getvalue())
        self.assertFalse([w for w in PRIVATE if w in out.getvalue()])

if __name__=="__main__": unittest.main()
