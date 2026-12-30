"""The desktop's power rules: only current readings allow anything, one at a time, and nothing escalates."""
import sqlite3, unittest
from api_case import ApiCase
import power, recovery

class Power(ApiCase):
    def setUp(self):
        super().setUp()
        self.scoped("phone","read","home")
    def revision(self): return self.get("owner","overview")["device"]["revision"]
    def act(self,action,who="owner",**more): return self.ok(who,"home",action=action,revision=self.revision(),**more)
    def no(self,code,action,who="owner",**more): return self.refused(code,who,"home",action=action,revision=self.revision(),**more)
    def see(self,*readings):
        for r in readings: self.act(r)
    def device(self): return self.get("owner","overview")["device"]
    def power(self): return self.device()["power"]

    def test_nothing_known_allows_nothing(self):
        for action in ("start","restart","shutdown","sleep","off-wait-on"): self.no(409,action)
        self.no(422,"emergency-cycle")
        self.no(409,"emergency-cycle",confirm="data-loss")
        self.assertEqual(self.power()["history"],[])
        self.assertTrue(all(self.power()["refused"].values()))

    def test_running_windows_allows_the_graceful_actions_one_at_a_time(self):
        self.see("observe-running")
        self.assertEqual(self.act("shutdown")["state"],"stopping")
        self.assertIn("in progress",self.no(409,"restart"))
        self.assertEqual(self.power()["active"]["action"],"shutdown")
        self.see("observe-off")
        self.assertEqual((self.power()["active"],self.power()["history"][0]["status"]),(None,"done"))

    def test_sleep_is_confirmed_only_by_a_sleep_reading(self):
        self.see("observe-running"); self.act("sleep")
        self.see("observe-off")
        self.assertEqual(self.power()["active"]["action"],"sleep")
        self.see("observe-asleep")
        self.assertEqual(self.power()["history"][0]["status"],"done")

    def test_plug_off_switches_on_and_the_plug_must_be_read_again(self):
        self.see("plug-off")
        self.assertEqual(self.act("start")["state"],"starting")
        plug = self.power()["signals"]["plug"]
        self.assertEqual((plug["value"],plug["fitted"]),("unknown",True))
        self.clock += 301
        self.assertEqual(self.power()["history"][0]["status"],"timed_out")
        self.see("observe-off")
        self.assertIn("plug reading is not current",self.no(409,"start"))

    def test_off_wait_on_needs_a_confirmed_shutdown_and_a_plug_read_on(self):
        self.see("plug-on","observe-running")
        self.assertIn("shutdown confirmed",self.no(409,"off-wait-on"))
        self.see("observe-off")
        self.assertIn("off, wait, on",self.no(409,"start"))
        self.act("off-wait-on")
        self.see("observe-running")
        self.assertEqual(self.power()["history"][0]["status"],"done")

    def test_lost_network_never_changes_power(self):
        self.see("plug-on","observe-off","network-down")
        for action in ("start","off-wait-on"): self.assertIn("network",self.no(409,action))
        self.see("network-up","observe-frozen","network-down")
        self.assertIn("network",self.no(409,"emergency-cycle",confirm="data-loss"))

    def test_old_readings_block_and_say_so(self):
        self.see("plug-off","network-up","observe-running")
        self.clock += 121
        d = self.device()
        self.assertEqual((d["state"],d["stale"]),("unknown",True))
        for name in ("network","plug"):
            self.assertEqual((d["power"]["signals"][name]["value"],d["power"]["signals"][name]["stale"]),("unknown",True))
        self.no(409,"restart"); self.no(409,"start")

    def test_emergency_needs_a_freeze_the_owner_and_a_confirmation(self):
        self.see("plug-on","observe-running")
        self.assertIn("freeze",self.no(409,"emergency-cycle",confirm="data-loss"))
        self.see("observe-frozen")
        self.no(403,"emergency-cycle","phone",confirm="data-loss")
        self.assertIn("unsaved work",self.no(422,"emergency-cycle"))
        self.act("emergency-cycle",confirm="data-loss")
        self.assertIn("in progress",self.no(409,"emergency-cycle",confirm="data-loss"))

    def test_a_freeze_ends_the_waiting_action_as_failed(self):
        self.see("plug-on","observe-running"); self.act("restart")
        self.see("observe-frozen")
        self.assertEqual(self.power()["history"][0]["status"],"failed")

    def test_timeout_never_retries_or_escalates(self):
        self.see("observe-running"); self.act("restart")
        self.clock += 301
        h = self.power()["history"]
        self.assertEqual([(x["action"],x["status"]) for x in h],[("restart","timed_out")])
        self.clock += 3600
        self.assertEqual(len(self.power()["history"]),1)
        self.see("observe-running"); self.act("restart")   # the late one no longer holds the slot

    def test_a_double_tap_acts_once(self):
        self.see("observe-running")
        body = dict(action="restart",revision=self.revision())
        first = self.post("owner","home",rid="tap",**body).json()
        self.assertEqual(self.post("owner","home",rid="tap",**body).json(),first)
        self.refused(409,"owner","home",**body)   # a second tap with its own ID is out of date
        self.assertEqual(len(self.power()["history"]),1)

    def test_only_the_owner_shuts_down_or_reads(self):
        self.see("observe-running")
        for action in ("shutdown","sleep","off-wait-on","restart","give-up","plug-off","network-down","observe-off"):
            self.no(403,action,"phone")

    def test_owner_can_stop_waiting_and_the_stop_switch_ends_it(self):
        self.no(409,"give-up")
        self.see("observe-running"); self.act("sleep"); self.act("give-up")
        self.assertEqual(self.power()["history"][0]["status"],"abandoned")
        self.see("observe-running"); self.act("restart")
        self.ok("owner","controls/stop")
        self.assertEqual(self.power()["history"][0]["status"],"stopped")

    def test_a_restored_copy_forgets_readings_and_pending_actions(self):
        self.see("plug-off","network-up"); self.act("start")
        recovery.check(self.path,self.path+".copy")
        c = sqlite3.connect(self.path+".copy")
        try:
            self.assertEqual(c.execute("SELECT DISTINCT value,observed FROM power_signals").fetchall(),[("unknown",None)])
            self.assertEqual(c.execute("SELECT status FROM power_ops").fetchall(),[("interrupted",)])
        finally: c.close()

    def test_every_action_has_a_limit_and_a_confirming_reading(self):
        for action,(seconds,confirms,shown) in power.ACTIONS.items():
            self.assertTrue(0<seconds<=900 and "observe-"+confirms in ("observe-running","observe-off","observe-asleep"),action)

if __name__=="__main__": unittest.main()
