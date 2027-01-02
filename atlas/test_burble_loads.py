"""BURBLE-06: load boards are read only while switched on and asked for, at most once a minute, and nothing of them is kept. Every drop zone and person is made up and no network is used."""
import base64, json, os, threading, unittest
from unittest.mock import patch
import httpx
from api_case import ApiCase
import burble_loads as b, core, recovery

DZ,OTHER = 900001,900002
CONFIG = dict(jm_max_columns="6",jm_display_building_time="0",dzm_jm_condense_teams=0,secret="not kept")
def page(dz=DZ,**config): return f"<script>var js_vars = {{ dz_id : {dz}, config : \"{base64.b64encode(json.dumps(dict(CONFIG,**config)).encode()).decode()}\" }}</script>".encode()
def load(**more): return dict(dict(id="1",name="Otter 12",status="On Call",time_left="14",expected_take_off=1_800_000_900,max_slots="22",reserve_slots=2,slots=dict(public_slots=17),
    groups=[[dict(name="Made Up Person",jump="Sport",team_id=0,email="not@kept.example")]]),**more)
def loads(*some): return json.dumps(dict(success=True,loads=[*some,[],[]])).encode()

class Body(httpx.AsyncByteStream):
    def __init__(self,data): self.data = data
    async def __aiter__(self): yield self.data
def answer(code=200,data=b"",headers=()): return httpx.Response(code,headers=list(headers),stream=Body(data))

class Loads(ApiCase):
    def setUp(self):
        super().setUp(); self.asked,self.clock = [],1_800_000_000.0
        self.page,self.data = lambda dz:answer(data=page(dz),headers=[("set-cookie",f"burblesoft=s{dz}; path=/")]),lambda r:answer(data=loads(load()))
        def reply(r):
            self.asked.append(r)
            if r.method=="POST": return self.data(r)
            if r.url.host=="dzm.burblesoft.com": return answer(302,headers=[("location",f"https://us-displays.burblesoft.com:443/jmp?dz_id={r.url.params['dz_id']}")])
            return self.page(int(r.url.params["dz_id"]))
        for p in (patch.object(b,"TRANSPORT",httpx.MockTransport(reply)),patch.object(core,"now",lambda:self.clock)): p.start(); self.addCleanup(p.stop)
        def clean(): b._boards.clear(); b._refused[0] = False; b.file().unlink(missing_ok=True)
        clean(); self.addCleanup(clean)
        s = self.get("owner","burble"); self.ok("owner","burble/settings",revision=s["revision"],settings=json.dumps(dict(s["settings"],boards=[dict(dzId=DZ,name="Example Calm"),dict(dzId=OTHER,name="Example Rain")])))
    def switch(self,on=True): return self.ok("owner","burble/loads/switch",on=on)
    def read(self,dz=DZ,code=200):
        self.n = getattr(self,"n",0)+1; r = self.post("owner","burble/loads",f"r{self.n}",dz=dz); self.assertEqual(code,r.status_code,r.text); return r.json()
    def later(self,seconds=61): self.clock += seconds
    def gets(self): return [r for r in self.asked if r.method=="GET"]
    def posts(self): return [r for r in self.asked if r.method=="POST"]

    def test_off_asks_nothing_and_only_the_owner_may(self):
        self.assertFalse(self.get("owner","burble")["load_boards"]); self.read(code=409)
        self.scoped("agent","read","task","memory","home","worker","report")
        for path,body in (("burble/loads",dict(dz=DZ)),("burble/loads/switch",dict(on=True)),("burble/loads/again",{})):
            self.refused(403,"agent",path,**body); self.assertEqual(401,self.http.post("/v1/"+path,json=dict(body,request_id="x")).status_code)
        self.assertEqual([],self.asked); self.assertFalse(b.on())
        self.switch(); self.assertTrue(self.get("owner","burble")["load_boards"]); self.assertEqual([],self.asked); self.read(5,404); self.assertEqual([],self.asked)
    def test_one_reading(self):
        self.switch(); got = self.read()
        self.assertEqual(dict(state="ok",age=0,wait=60,loads=[dict(name="Otter 12",status="On Call",minutes=14,open=3,people=[["Made Up Person","Sport"]])]),got)
        self.assertEqual(["GET","GET","POST"],[r.method for r in self.asked]); self.assertEqual({"dzm.burblesoft.com","us-displays.burblesoft.com"},{r.url.host for r in self.asked})
        post, = self.posts(); self.assertEqual(f"burblesoft=s{DZ}",post.headers["cookie"]); self.assertIn(f"dz_id={DZ}".encode(),post.content); self.assertIn(b"action=getLoads",post.content)
    def test_once_a_minute_for_each_board_with_one_session(self):
        self.switch(); self.read(); self.later(20); again = self.read(); self.assertEqual((20,40,3),(again["age"],again["wait"],len(self.asked)))
        self.later(41); self.read(); self.assertEqual((2,2),(len(self.gets()),len(self.posts())))
        self.read(OTHER); self.assertEqual(f"burblesoft=s{OTHER}",self.posts()[-1].headers["cookie"])
    def test_names_go_after_a_minute_and_a_reading_after_half_an_hour(self):
        self.switch(); self.read(); self.data = lambda r:answer(500)
        self.later(); got = self.read(); self.assertEqual(("failed",61,[]),(got["state"],got["age"],got["loads"][0]["people"])); self.assertNotIn("Made Up",json.dumps([x.loads for x in b._boards.values()]))
        self.later(1800); got = self.read(); self.assertEqual((None,None),(got["age"],got["loads"]))
    def test_nothing_of_a_board_is_stored(self):
        self.switch(); self.read()
        kept = json.dumps([self.sql("SELECT * FROM audit"),self.sql("SELECT * FROM request_log")]); self.assertNotIn("Otter",kept); self.assertNotIn("Made Up",kept); self.assertNotIn(str(DZ),json.dumps(self.sql("SELECT * FROM audit WHERE action='burble:loads'")))
    def test_after_failures_it_waits_2_then_5_then_10_minutes(self):
        self.switch(); self.data = lambda r:answer(500)
        for wait in (120,300,600,600):
            n = len(self.posts()); self.assertEqual(wait,self.read()["wait"]); self.later(wait-1); self.read(); self.assertEqual(n+1,len(self.posts())); self.later(1)
        self.data = lambda r:answer(data=loads(load())); self.assertEqual(("ok",60),(lambda g:(g["state"],g["wait"]))(self.read()))
    def test_a_refusal_stops_every_board_until_a_press(self):
        for code in (403,429):
            b._boards.clear(); b._refused[0] = False; self.switch(); self.data = lambda r:answer(code); self.assertEqual("refused",self.read()["state"])
            n = len(self.asked); self.later(3600); self.assertEqual("refused",self.read()["state"]); self.assertEqual("refused",self.read(OTHER)["state"]); self.assertEqual(n,len(self.asked))
            self.ok("owner","burble/loads/again"); self.data = lambda r:answer(data=loads(load())); self.assertEqual("ok",self.read()["state"])
    def test_a_press_after_a_refusal_keeps_the_minute(self):
        self.switch(); self.data = lambda r:answer(403); self.read(); n = len(self.asked); self.ok("owner","burble/loads/again"); self.later(30); self.read(); self.assertEqual(n,len(self.asked))
    def test_a_forgotten_session_is_made_again_once(self):
        self.switch(); self.read(); no = lambda r:answer(data=b'{"success":false,"msg":"No dropzone information!"}')
        said = iter([no]); self.data = lambda r:next(said,lambda r:answer(data=loads()))(r); self.later(); got = self.read()
        self.assertEqual(("ok",[],4),(got["state"],got["loads"],len(self.gets())))
        self.data = no; self.later(); got = self.read(); self.assertEqual(("none",None,6),(got["state"],got["loads"],len(self.gets())))
    def test_no_public_board_is_not_an_empty_one(self):
        self.switch(); self.page = lambda dz:answer(data=b"<html>Please sign in</html>"); got = self.read(); self.assertEqual(("none",None),(got["state"],got["loads"])); self.assertEqual([],self.posts())
    def test_what_atlas_no_longer_understands_is_said(self):
        self.switch()
        for n,bad in enumerate((b"<html>",b"[]",b"{}",b'{"success":true,"loads":{}}',loads(dict(id="1")),loads(load(name=5)),loads(load(groups=[["x"]])),b"x"*(b.LARGEST+1))):
            b._boards.clear(); b._refused[0] = False; self.data = lambda r,bad=bad:answer(data=bad); got = self.read(); self.assertEqual(("unreadable",None),(got["state"],got["loads"]),n)
    def test_only_the_two_hosts(self):
        self.switch()
        for n,where in enumerate(("https://example.org/jmp","http://us-displays.burblesoft.com/jmp","https://us-displays.burblesoft.com.example.org/","https://us-displays.burblesoft.com:8443/","https://x@example.org/")):
            b._boards.clear(); b._refused[0] = False; self.asked.clear(); self.page = lambda dz,w=where:answer(302,headers=[("location",w)]); self.assertEqual("unreadable",self.read()["state"],where); self.assertEqual(2,len(self.asked),where)
    def test_cannot_reach_it_and_too_slow(self):
        self.switch()
        def cut(r): raise httpx.ConnectError("no")
        self.data = cut; self.assertEqual("failed",self.read()["state"]); b._boards.clear()
        async def never(*a): await __import__("asyncio").sleep(60)
        with patch.object(b,"ask",never),patch.object(b,"LONGEST",.05): self.assertEqual("failed",self.read()["state"])
    def test_how_the_board_shows_things_is_followed(self):
        team = dict(jump="4-way",team_id=7,team_name="Made Up Team")
        self.switch(); self.page = lambda dz:answer(data=page(dz,dzm_jm_condense_teams=1))
        self.data = lambda r:answer(data=loads(load(status="Building",groups=[[dict(team,name="One"),dict(team,name="Two")]]),load(id="2",status="Departed",max_slots=None),{},load(id="3",expected_take_off=None,time_left=5)))
        one,two,three = self.read()["loads"]; self.assertEqual((None,[["Made Up Team",""]]),(one["minutes"],one["people"])); self.assertEqual((None,None),(two["minutes"],two["open"])); self.assertIsNone(three["minutes"])
    def test_switching_off_forgets_but_keeps_the_waits(self):
        self.switch(); self.read(); self.assertTrue(b.on()); self.switch(False); self.assertEqual((None,None),(b._boards[DZ].loads,b._boards[DZ].cookies)); self.read(code=409)
        self.switch(); n = len(self.asked); got = self.read(); self.assertEqual((n,"waiting",None,60),(len(self.asked),got["state"],got["loads"],got["wait"]))
        self.later(); self.data = lambda r:answer(500); self.read(); self.switch(False); self.switch(); self.assertEqual("failed",self.read()["state"])
        self.later(121); self.data = lambda r:answer(403); self.read(); self.switch(False); self.switch(); self.later(3600); n = len(self.asked); self.assertEqual("refused",self.read()["state"]); self.assertEqual(n,len(self.asked))
    def test_a_restored_atlas_starts_with_it_off(self):
        self.switch(); self.sql("INSERT INTO audit(at,actor,action,result) VALUES('2027-01-02T00:00:00','recovery','recover','{}')")
        self.assertFalse(b.on()); self.read(code=409); self.switch(); self.assertTrue(b.on())
        copy = self.path+".restored"; recovery.check(self.path,copy); os.replace(copy,self.path); self.assertTrue(b.file().exists()); self.assertFalse(b.on())
    def test_switched_off_during_a_reading_it_asks_no_more_and_keeps_nothing(self):
        self.switch(); inside,go,got = threading.Event(),threading.Event(),[]
        def slow(dz): inside.set(); go.wait(10); return answer(data=page(dz))
        self.page = slow; first = threading.Thread(target=lambda:got.append(b.read(DZ))); first.start(); self.addCleanup(go.set); self.assertTrue(inside.wait(10))
        second = threading.Thread(target=lambda:got.append(b.read(OTHER))); second.start(); self.switch(False); n = len(self.asked); go.set(); first.join(10); second.join(10)
        self.assertEqual((n,[],[None,None]),(len(self.asked),self.posts(),[x["loads"] for x in got]))
    def test_an_unfamiliar_load_is_not_an_empty_board(self):
        self.switch()
        for bad in ([0],[None],[dict(name="Otter",status="Call")],[{"new":1}]):
            b._boards.clear(); self.data = lambda r,bad=bad:answer(data=loads(*bad)); self.assertEqual("unreadable",self.read()["state"],bad)
        for n,page_ in enumerate((lambda dz:answer(302,headers=[("location","https://[bad")]),lambda dz:answer(data=f'dz_id : {dz}, config : "{base64.b64encode(b"["*100_000).decode()}"'.encode()))):
            b._boards.clear(); self.page = page_; self.assertEqual("unreadable",self.read()["state"],n)
    def test_the_page_of_a_board_is_read_again_after_an_hour(self):
        self.switch(); self.read(); self.later(3601); self.read(); self.assertEqual((4,2),(len(self.gets()),len(self.posts())))
    def test_the_database_is_free_and_pages_share_one_reading(self):
        self.switch(); inside,go = threading.Event(),threading.Event()
        def slow(r): inside.set(); go.wait(10); return answer(data=loads(load()))
        self.data = slow; first,second = [threading.Thread(target=self.read) for _ in range(2)]; first.start(); self.addCleanup(go.set); self.assertTrue(inside.wait(10)); second.start()
        s = self.get("owner","burble"); self.ok("owner","burble/settings",revision=s["revision"],settings=json.dumps(s["settings"])); go.set(); first.join(10); second.join(10); self.assertEqual(1,len(self.posts()))

if __name__=="__main__": unittest.main()
