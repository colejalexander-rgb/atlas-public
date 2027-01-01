"""What Atlas does when its disk is full. The full disk is pretended."""
import sqlite3, unittest
from contextlib import closing
from unittest.mock import patch
import core, passkeys, storage
from api_case import ApiCase

class FullDisk(ApiCase):
    def test_a_start_with_nothing_to_end_writes_nothing_for_passkeys(self):
        self.get("owner","overview")
        with closing(sqlite3.connect(self.path)) as c:
            said = []; c.set_trace_callback(said.append); passkeys.tables(c)
        self.assertFalse([s for s in said if s.startswith("DELETE")])
    def test_a_save_says_that_the_disk_is_full(self):
        self.get("owner","overview")
        full = sqlite3.OperationalError("database or disk is full"); full.sqlite_errorcode = sqlite3.SQLITE_FULL
        with patch.object(core,"add_task",side_effect=full): r = self.post("owner","tasks",id="a",title="synthetic")
        self.assertEqual((507,True),(r.status_code,"disk is full" in r.json()["detail"]))

if __name__=="__main__": unittest.main()
