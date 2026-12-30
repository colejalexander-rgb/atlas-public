"""ARCHITECTURE.md finding 7. Every table is classified in recovery.py, and the ones it resets really are reset."""
import re, sqlite3, unittest
from pathlib import Path
from api_case import ApiCase
import app, handoff, recovery

HERE = Path(__file__).parent
FAR = 4e9   # long after any clock these tests use
# One live row for each table that recovery resets. Each would still give a permission, a lease or a current reading.
LIVE = dict(
    identities="INSERT INTO identities VALUES('phone','x','read,task',0)",
    tasks="INSERT INTO tasks(id,title,status) VALUES('t','Sample','running')",
    attempts="INSERT INTO attempts(task,number,provider,outcome,evidence) VALUES('t',1,'script','running','x')",
    worker_leases=f"INSERT INTO worker_leases VALUES('l','t','w','job-followup',1,{FAR},'active',1,1)",
    device_state="UPDATE device_state SET state='running',observed=1",
    power_signals="INSERT INTO power_signals VALUES('plug','on',1)",
    power_ops=f"INSERT INTO power_ops(action,actor,status,started,deadline) VALUES('start','owner','active',1,{FAR})",
    receivers="INSERT INTO receivers(name,actor,at,ok,simulated) VALUES('r','w',1,1,1)",
    resolvers="INSERT INTO resolvers(name,actor,at,simulated,answering,api_ok,blocking) VALUES('r','w',1,1,1,1,'enabled')",
    dns_control=f"UPDATE dns_control SET paused_until={FAR}",
    approvals=f"INSERT INTO approvals VALUES('a','phone','restart','desktop',1,'approved',1,{FAR})",
    providers="UPDATE providers SET enabled=1 WHERE name='claude'",
    crew="INSERT INTO crew VALUES('a',1,'A','x','staff','claude',NULL,10,1,NULL)",
    planned=f"INSERT INTO planned VALUES('box',{FAR})",
    planned_log=f"INSERT INTO planned_log VALUES('box',1,{FAR},'owner')",
    readings="INSERT INTO readings VALUES('box','w','r',1,'{}')",
    service_latest=f"INSERT INTO service_latest VALUES('web','w','r','{{}}',{FAR},'running',1,0,NULL)",
    change_latest=f"INSERT INTO change_latest VALUES('a/b','w','r','x',{FAR},NULL,{FAR},'{{}}',0)",
    passkeys="INSERT INTO passkeys VALUES('p','Phone','k',0,1,NULL,0)",
    passkey_code=f"INSERT INTO passkey_code VALUES(1,'x',{FAR},0)",
    passkey_sessions=f"INSERT INTO passkey_sessions VALUES('x','p',{FAR})")
NAMES = "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"

class Classified(ApiCase):
    def setUp(self):
        super().setUp()
        with app.db() as c: handoff.ready(c,1)   # the inbox is made only when a note is first staged
    def dump(self,path):
        c = sqlite3.connect(path)
        try: return {t:c.execute(f'SELECT * FROM "{t}" ORDER BY rowid').fetchall() for t, in c.execute(NAMES).fetchall()}
        finally: c.close()

    def test_every_table_is_reset_or_kept_for_a_stated_reason(self):
        tables = set(self.dump(self.path))
        # A table made on demand, like the inbox, is found in the source.
        for p in HERE.glob("*.py"):
            if not p.name.startswith("test_"): tables |= set(re.findall(r"CREATE TABLE (?:IF NOT EXISTS )?(\w+) ?\(",p.read_text(encoding="utf-8")))
        both = {**recovery.RESET,**recovery.KEEP}
        self.assertEqual(set(),tables-set(both),"Say in atlas/recovery.py whether a restored copy resets or keeps this table")
        self.assertEqual(set(),set(both)-tables,"Classified in atlas/recovery.py, but no such table exists")
        self.assertEqual(set(),set(recovery.RESET)&set(recovery.KEEP))
        self.assertEqual([],[t for t,why in both.items() if len(why.split())<3 or "\n" in why],"Give a one-line reason")

    def test_a_live_row_does_not_survive_in_any_reset_table(self):
        self.assertEqual(set(LIVE),set(recovery.RESET),"Give each reset table a live row here")
        for sql in LIVE.values(): self.sql(sql)
        self.sql("INSERT INTO dns_days VALUES('r',20000,1,2,1,200,30,7)")   # NET-4: kept, so there must be one to lose
        recovery.check(self.path,self.path+".copy")
        before,after = self.dump(self.path),self.dump(self.path+".copy")
        for t in recovery.RESET: self.assertNotEqual(before[t],after[t],t)
        for t in set(recovery.KEEP)-{"audit"}: self.assertEqual(before[t],after[t],t)
        self.assertEqual(before["audit"],after["audit"][:-1])

    def test_a_provider_is_off_in_a_restored_copy(self):
        self.ok("owner","providers/claude/switch",revision=1,enabled=True)
        self.sql("UPDATE providers SET paused='quota',detail='Used up' WHERE name='claude'")
        recovery.check(self.path,self.path+".copy")
        self.path += ".copy"
        self.assertEqual(self.sql("SELECT name,revision,enabled,paused FROM providers ORDER BY name"),[("claude",3,0,"quota"),("codex",1,0,None)])

if __name__=="__main__": unittest.main()
