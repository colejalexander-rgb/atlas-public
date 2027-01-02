"""SERV-06, UNITS-1 to UNITS-5 and FLOW-1 to FLOW-5: what each service uses, from made-up running totals."""
import unittest
from datetime import datetime, timezone
from unittest.mock import patch
from api_case import ApiCase
import hostuse

MINE,OTHER = "a"*64,"b"*64
def unit(name,cpu,memory,**more): return dict(name=name,cpu_us=cpu,memory=memory,**more)
def use(at,busy,*units,cores=4,memory=3_000_000_000): return dict(at=at,cores=cores,busy_us=busy,memory_used=memory,units=list(units))
DOCKER = lambda cpu:unit("docker.service",cpu,100_000_000)
ATLAS = lambda cpu,id=MINE:unit(f"docker-{id}.scope",cpu,200_000_000,program="uvicorn")

class HostUse(ApiCase):
    def setUp(self):
        super().setUp()
        self.scoped("box","report"); self.scoped("reader","read")
        p = patch.object(hostuse,"own",lambda:MINE); p.start(); self.addCleanup(p.stop)
    def send(self,usage,seconds=60,who="box",code=200,**payload):
        self.clock += seconds
        now = datetime.fromtimestamp(self.clock,timezone.utc).isoformat()
        r = dict(id="box",kind="host",mode="active",last_attempt="success",last_attempt_at=now,last_success_at=now,max_age_minutes=5,
                 payload=dict(condition="up",**payload,**({"usage":usage} if usage else {})))
        self.assertEqual(self.post(who,"status/report",reading=r).status_code,code)
    def shown(self):
        c, = self.get("owner","status/units")["computers"]
        return c
    def row(self,unit): return next(r for r in self.shown()["rows"] if r["unit"]==unit)
    def points(self,unit,range="24h"): return [p for p in self.get("owner",f"status/units/history?source=box&unit={unit}&range={range}")["points"] if p["memory"] is not None]

    def test_shares_come_from_two_readings_and_rows_add_up_to_the_computer(self):
        self.send(use(1000,10_000_000,DOCKER(1_000_000),ATLAS(2_000_000)))
        first = self.shown()
        self.assertEqual([None,None],[r["cpu"] for r in first["rows"]],"one total says nothing about now")
        self.assertEqual({None},{first["rest"]["cpu"],first["total"]["cpu"]})
        self.assertEqual(2_700_000_000,first["rest"]["memory"])
        # In a minute on 4 cores, 240 s can be used. The computer used 48 s, Docker 12 s and Atlas 24 s.
        self.send(use(1060,58_000_000,DOCKER(13_000_000),ATLAS(26_000_000)))
        self.assertEqual(5,self.row("docker.service")["cpu"]); self.assertEqual(10,self.row("atlas")["cpu"])
        c = self.shown()
        self.assertEqual((20,5),(c["total"]["cpu"],c["rest"]["cpu"]))
        for figure in ("cpu","memory"): self.assertAlmostEqual(c["total"][figure],sum(r[figure] for r in c["rows"])+c["rest"][figure])
        self.assertEqual(["Docker","Atlas, with all its apps"],[r["name"] for r in c["rows"]])
        self.assertEqual([dict(cpu=5.0,memory=100.0)],[{k:p[k] for k in ("cpu","memory")} for p in self.points("docker.service")])

    def test_a_restart_a_new_unit_and_an_unread_total(self):
        self.send(use(1000,0,DOCKER(500_000_000),unit("quiet.service",None,1)))
        self.send(use(1060,0,DOCKER(12_000_000),unit("quiet.service",9_000_000,1),unit("new.service",24_000_000,1)))
        self.assertEqual(5,self.row("docker.service")["cpu"],"a lower total started over")
        self.assertEqual(10,self.row("new.service")["cpu"],"a new unit used all of it since the last reading")
        self.assertIsNone(self.row("quiet.service")["cpu"],"not read before, so unknown and not zero")

    def test_a_unit_that_started_again_is_counted_from_nothing(self):
        run = lambda n,cpu:dict(DOCKER(cpu),run=n)
        self.send(use(1000,0,run(1,5_000_000)))
        self.send(use(1060,0,run(2,29_000_000)))      # more than before, and still all of it since the start
        self.assertAlmostEqual(100*29/240,self.row("docker.service")["cpu"])
        self.send(use(1061,0,run(2,30_000_000)),seconds=200)
        self.assertIsNone(self.row("docker.service")["cpu"],"the computer counted far less time than went by")

    def test_names_that_come_and_go_cannot_fill_the_database(self):
        with patch.object(hostuse,"MOST",2):
            self.send(use(1000,0,DOCKER(0),unit("a.service",0,1)))
            self.send(use(1060,0,DOCKER(0),unit("b.service",0,7)))
        self.assertEqual({"docker.service","a.service","rest"},{n for n, in self.sql("SELECT unit FROM metric_units")})
        self.assertEqual(7,self.row("b.service")["memory"],"still in the table")
        with patch.object(hostuse,"MOST",2): self.send(use(1120,0,unit("b.service",0,7)),seconds=86400)
        self.assertEqual(1,len(self.points("b.service","7d")),"a new day has room again")

    def test_a_gap_stays_a_gap(self):
        self.send(use(1000,0,DOCKER(0)))
        self.send(use(5000,90_000_000,DOCKER(60_000_000)),seconds=4000)
        self.assertIsNone(self.row("docker.service")["cpu"]); self.assertIsNone(self.shown()["total"]["cpu"])
        every = self.get("owner","status/units/history?source=box&unit=docker.service&range=12h")["points"]
        self.assertEqual((144,2,0),(len(every),sum(p["memory"] is not None for p in every),sum(p["cpu"] is not None for p in every)))

    def test_containers_are_counted_by_what_they_run_and_atlas_keeps_its_history_through_an_update(self):
        worker = lambda id,cpu:unit(f"docker-{id}.scope",cpu,50,program="python3")
        self.send(use(1000,0,ATLAS(0),worker(OTHER,0),worker("c"*64,0)))
        self.assertEqual((2,"Other container running python3"),(self.row("container:python3")["count"],self.row("container:python3")["name"]))
        with patch.object(hostuse,"own",lambda:"d"*64):
            self.send(use(1060,0,ATLAS(6_000_000,"d"*64)))
            self.assertEqual(2.5,self.row("atlas")["cpu"])
        self.assertEqual(1,len(self.points("atlas")),"both readings are in the same five minutes")

    def test_old_stale_and_restored_readings_show_no_rows(self):
        self.send(use(1000,0,DOCKER(0)))
        self.send(None)
        self.assertEqual("unsent",self.shown()["state"]); self.assertNotIn("rows",self.shown())
        self.send(use(1200,0,DOCKER(0)))
        self.clock += 600
        self.assertEqual("stale",self.shown()["state"])
        self.assertEqual(1,len(self.points("docker.service","7d")),"history stays")

    def test_only_the_owner_sees_it(self):
        self.send(use(1000,0,DOCKER(0)))
        for who in ("reader","box"):
            self.get(who,"status/units",403)
            self.get(who,"status/units/history?source=box&unit=docker.service",403)
        self.assertNotIn("docker.service",str(self.get("reader","status")))
        self.assertNotIn("docker.service",str(self.get("reader","overview")))

    def test_repeats_and_bad_names_change_nothing(self):
        self.send(use(1000,0,DOCKER(0)))
        self.send(use(1060,0,unit("a b.service",0,0)),code=422)
        self.send(use(1060,0,DOCKER(0),cores=0),code=422)
        self.assertEqual(1,len(self.points("docker.service")))

    def test_history_is_bounded_and_goes_with_the_computer(self):
        self.send(use(1000,0,DOCKER(0)))
        self.send(use(9000,0,DOCKER(0)),seconds=500*86400)
        self.assertEqual([(300,2),(3600,2),(86400,2)],self.sql("SELECT step,count(*) FROM metric_units GROUP BY step"),"docker and everything else, once each")
        self.ok("owner","status/box/remove")
        self.assertEqual([(0,)],self.sql("SELECT count(*) FROM metric_units")); self.assertEqual([],self.get("owner","status/units")["computers"])

    def flows(self,at,disk,net,*units): return dict(use(at,0,*units),disk_total=disk,net_total=net)

    def test_disk_and_network_are_bytes_a_second_and_add_up(self):
        one = lambda disk,net:(unit("docker.service",0,1,disk=disk),unit(f"docker-{MINE}.scope",0,1,disk=disk,net=net,program="uvicorn"))
        self.send(self.flows(1000,1_000_000,500_000,*one(0,0)))
        self.assertEqual({None},{self.shown()["total"][k] for k in ("disk","net")},"one total says nothing about now")
        self.send(self.flows(1060,1_600_000,1_100_000,*one(60_000,240_000)))
        c = self.shown()
        self.assertEqual((10_000,10_000),(c["total"]["disk"],c["total"]["net"]))
        self.assertEqual((1000,None),(self.row("docker.service")["disk"],self.row("docker.service")["net"]),"a service shares the computer's network")
        self.assertEqual((1000,4000),(self.row("atlas")["disk"],self.row("atlas")["net"]))
        for figure in ("disk","net"): self.assertAlmostEqual(c["total"][figure],sum(r[figure] or 0 for r in c["rows"])+c["rest"][figure])
        self.assertEqual([dict(disk=1000,net=None)],[{k:p[k] for k in ("disk","net")} for p in self.points("docker.service")])
        self.assertEqual([4000],[p["net"] for p in self.points("atlas")])

    def test_a_figure_not_counted_is_unknown(self):
        plain = unit("plain.service",0,1)                       # the computer does not count its disk
        self.send(self.flows(1000,500,500,plain,unit("lower.service",0,1,disk=9000)))
        self.send(self.flows(1060,60_500,500,plain,unit("lower.service",0,1,disk=100),unit("new.service",0,1,disk=6000)))
        self.assertEqual([None,None,100],[self.row(n+".service")["disk"] for n in ("plain","lower","new")])
        self.assertEqual(900,self.shown()["rest"]["disk"],"what is unknown is counted under Everything else")
        self.send(use(1120,0,plain,unit("lower.service",0,1)))    # an old copy of the program
        c = self.shown()
        for row in (*c["rows"],c["rest"],c["total"]): self.assertEqual((None,None),(row["disk"],row["net"]))
        self.send(self.flows(1180,90_000,900,plain,unit("lower.service",0,1,disk=100)))
        self.assertEqual((None,None),(self.row("lower.service")["disk"],self.shown()["total"]["disk"]),"nothing to take it from")

    def test_containers_above_the_cards_leave_everything_else_unknown(self):
        box = lambda net:unit(f"docker-{MINE}.scope",0,1,net=net)
        self.send(self.flows(1000,0,0,box(0)))
        self.send(self.flows(1060,0,60_000,box(600_000)))
        c = self.shown()
        self.assertEqual((10_000,1000,None,0),(self.row("atlas")["net"],c["total"]["net"],c["rest"]["net"],c["rest"]["disk"]))
        self.send(self.flows(1120,0,720_000,box(1_220_000+61_000)))      # a little above, as readings a moment apart are
        self.assertEqual(0,self.shown()["rest"]["net"])
        self.send(self.flows(1180,0,780_000,box(1_281_000+120_000)))      # twice a quiet computer's
        self.assertIsNone(self.shown()["rest"]["net"])

    def test_disks_above_the_computer_and_a_unit_after_a_full_reading(self):
        two = lambda n:(unit("a.service",0,1,disk=n),unit("b.service",0,1,disk=n))
        self.send(self.flows(1000,0,0,*two(0)))
        self.send(self.flows(1060,60_000,0,*two(60_000)))
        self.assertIsNone(self.shown()["rest"]["disk"],"never a zero that does not add up")
        with patch.object(hostuse,"MOST_SENT",2): self.send(self.flows(1120,120_000,0,*two(60_000),unit("back.service",9_000_000,1,disk=10**9)))
        self.assertEqual((None,None),(self.row("back.service")["disk"],self.row("back.service")["cpu"]))

    def test_disk_and_network_history_is_bounded_and_goes_with_the_computer(self):
        self.send(self.flows(1000,0,0,unit("docker.service",0,1,disk=0)))
        self.send(self.flows(1060,60,60,unit("docker.service",0,1,disk=60)))
        self.assertTrue(self.sql("SELECT 1 FROM metric_unit_flows"))
        self.get("reader","status/units",403)
        self.send(self.flows(9000,0,0,unit("docker.service",0,1,disk=0)),seconds=500*86400)
        self.assertEqual([],self.sql("SELECT 1 FROM metric_unit_flows"),"old history goes")
        self.send(self.flows(9060,60,60,unit("docker.service",0,1,disk=60)))
        self.assertEqual([(300,2),(3600,2),(86400,2)],self.sql("SELECT step,count(*) FROM metric_unit_flows GROUP BY step"),"only the newest")
        self.ok("owner","status/box/remove")
        self.assertEqual([(0,)],self.sql("SELECT count(*) FROM metric_unit_flows"))

class Own(unittest.TestCase):
    def test_the_container_id_comes_from_the_files_docker_mounts(self):
        line = f"1 2 8:1 /var/lib/docker/containers/{MINE}/resolv.conf /etc/resolv.conf rw - ext4 /dev/sda1 rw\n"
        for text,want in ((line,MINE),("1 2 8:1 / / rw - ext4 /dev/sda1 rw\n",None)):
            with patch.object(hostuse,"MOUNTS",type("File",(),{"read_text":lambda self,t=text:t})()): self.assertEqual(want,hostuse.own())

if __name__=="__main__": unittest.main()
