"""NET-01. The Pi-hole settings and guide say what the plan says. No Pi-hole is started here."""
import json, os, shutil, subprocess, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEXT = (HERE/"compose.yaml").read_text(encoding="utf8")
GUIDE = (HERE.parent.parent/"docs/ai/setup/PIHOLE.md").read_text(encoding="utf8")
SET = {"PIHOLE_LAN_IP":"192.0.2.10","PIHOLE_WEB_PASSWORD":"sample"}
def config(**env):
    return subprocess.run(["docker","compose","--env-file",os.devnull,"-f",str(HERE/"compose.yaml"),"config","--format","json"],capture_output=True,text=True,
        env={"PATH":os.environ["PATH"],"HOME":"/nonexistent",**env})
def compose(): return shutil.which("docker") and subprocess.run(["docker","compose","version"],capture_output=True).returncode==0

class Settings(unittest.TestCase):
    def test_the_plan_is_in_the_file(self):
        self.assertRegex(TEXT,r"image: pihole/pihole:[\d.]+@sha256:[0-9a-f]{64}\n")
        self.assertIn("FTLCONF_dns_upstreams: 1.1.1.2;1.0.0.2\n",TEXT)
        self.assertIn('FTLCONF_database_maxDBdays: "7"\n',TEXT)
        for bad in ("privileged","cap_add","network_mode","docker.sock"): self.assertNotIn(bad,TEXT)
    def test_the_guide_keeps_the_way_back(self):
        move = GUIDE.split("## 4.")[1].split("## Roll back")[0]
        order = [move.index(x) for x in ("the second to `1.1.1.2`","prove the fallback","Stop Pi-hole","open three sites","the fallback does not work on this router")]
        self.assertEqual(order,sorted(order))
        back = GUIDE.split("## Roll back")[1]
        self.assertLess(back.index("Put the router's DNS settings back"),back.index("compose.yaml down"))

@unittest.skipUnless(compose(),"Docker Compose is not installed, so the syntax is unverified")
class Syntax(unittest.TestCase):
    def test_only_dns_is_open_to_the_house(self):
        done = config(**SET); self.assertEqual(done.returncode,0,done.stderr)
        ports = {(p["host_ip"],p["published"],p["protocol"]) for p in json.loads(done.stdout)["services"]["pihole"]["ports"]}
        self.assertEqual(ports,{("192.0.2.10","53","tcp"),("192.0.2.10","53","udp"),("127.0.0.1","8053","tcp")})
    def test_it_will_not_start_half_configured(self):
        for missing in SET: self.assertNotEqual(config(**{k:v for k,v in SET.items() if k!=missing}).returncode,0,missing)

if __name__=="__main__": unittest.main()
