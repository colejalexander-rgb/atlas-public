"""LOCAL-01, the desktop's helper, with made-up answers from Windows and from Atlas."""
import json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import model_host as m

def engines(**used):
    names = ",".join(f'"\\\\PC\\GPU Engine(pid_{p[1:]}_luid_0_engtype_3D)\\Utilization Percentage"' for p in used)
    return f'"(PDH-CSV 4.0)",{names}\n"01/01/2027 10:00:00.000",'+",".join(f'"{v}"' for v in used.values())+"\nExiting, please wait...\n"

class Server:
    pid = 42
    def __init__(self): self.code = None
    def poll(self): return self.code
    def terminate(self): self.code = 0
    def wait(self,seconds=None): return self.code

class Case(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.folder = Path(d.name)
        self.now,self.game,self.wanted,self.started,self.told = 1000.0,False,True,[],[]
        s = dict(atlas="https://atlas.example",host="100.100.0.0",port=8878,name="model")
        def start(): self.started.append(Server()); return self.started[-1]
        for name,fake in (("steam_game",lambda:self.game),("full_screen",lambda:False),("engines",lambda:engines(p7=1.0)),("answers",lambda s:True),
                          ("tell",lambda s,t,state:(self.told.append(state),self.wanted)[1])):
            p = patch.object(m,name,fake); p.start(); self.addCleanup(p.stop)
        self.host = m.Host(s,self.folder,"made-up",start=start,clock=lambda:self.now)
    def look(self,after=m.LOOK): self.now += after; return self.host.look()

class Runs(Case):
    def test_starts_only_once_atlas_wants_it_and_stops_when_it_does_not(self):
        self.assertEqual((self.look(),self.started),("off",[]))      # nothing is known before the first answer
        self.assertEqual((self.look(),self.look(),len(self.started)),("ready","ready",1))
        self.wanted = False; self.look(); self.assertEqual((self.look(),self.started[0].code),("off",0))
    def test_a_game_takes_the_card_at_once_and_the_model_waits(self):
        self.look(); self.look()
        self.game = True; self.assertEqual((self.look(),self.started[0].code),("game",0))
        self.game = False; self.assertEqual(self.look(),"game")
        self.assertEqual((self.look(m.QUIET),len(self.started)),("ready",2))
    def test_not_knowing_counts_as_a_game(self):
        self.look(); self.look()
        with patch.object(m,"steam_game",lambda:None),patch.object(m,"engines",side_effect=OSError): self.assertEqual(self.look(),"game")
    def test_a_silent_atlas_stops_the_model(self):
        self.look(); self.look(); self.wanted = None
        self.assertEqual(self.look(),"ready"); self.assertEqual((self.look(m.LOST+1),self.started[0].code),("off",0))
    def test_a_server_that_ends_by_itself_is_told_and_started_later(self):
        self.look(); self.look(); self.started[0].code = 1
        self.assertEqual((self.look(),len(self.started)),("trouble",1))
        self.assertEqual((self.look(m.AGAIN),len(self.started)),("ready",2))

class Signs(unittest.TestCase):
    def test_other_programs_are_counted_and_the_server_is_not(self):
        text = engines(p42=95.0,p7=30.0,p8=25.0)
        self.assertEqual((m.graphics(text,42),m.graphics(text,None),m.graphics("",None)),(55.0,150.0,None))
    def test_a_busy_card_counts_on_the_second_look(self):
        with patch.object(m,"steam_game",lambda:False),patch.object(m,"full_screen",lambda:False),patch.object(m,"engines",lambda:engines(p7=80.0)):
            g = m.Games(); self.assertEqual((g.seen(None),g.seen(None)),(False,True))
    def test_unreadable_counters_are_not_no_game(self):
        with patch.object(m,"steam_game",lambda:False),patch.object(m,"full_screen",lambda:False),patch.object(m,"engines",lambda:""):
            g = m.Games(); self.assertEqual((g.seen(None),g.seen(None)),(False,None))

class Settings(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.folder = Path(d.name)
        for name in ("server","model.gguf"): (self.folder/name).write_text("made up")
        self.good = dict(atlas="https://atlas.example",host="100.100.0.0",name="model",server=str(self.folder/"server"),model=str(self.folder/"model.gguf"))
    def said(self,**change):
        (self.folder/"config.json").write_text(json.dumps(dict(self.good,**change)))
        return m.settings(self.folder)
    def test_listens_only_on_a_tailscale_address_with_a_key(self):
        self.assertEqual(m.command(self.said(table=str(self.folder/"model.gguf")),self.folder)[3],"--ple")
        c = m.command(self.said(),self.folder)
        self.assertEqual((c[c.index("--host")+1],c[c.index("--api-key-file")+1]),("100.100.0.0",str(self.folder/"key")))
        for change in (dict(host="0.0.0.0"),dict(host="203.0.113.5"),dict(host="desktop"),dict(atlas="http://atlas.example"),dict(port="8878"),dict(model="none")):
            with self.subTest(change=change), self.assertRaises(m.Unready): self.said(**change)
    def test_the_rule_shuts_the_port_to_all_but_one(self):
        rule = m.firewall("203.0.113.9",8878)
        self.assertIn('"0.0.0.0-203.0.113.8","203.0.113.10-255.255.255.255"',rule); self.assertIn("-Action Block",rule)

if __name__=="__main__": unittest.main()
