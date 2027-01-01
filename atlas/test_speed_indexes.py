"""SPEED-01: what is asked once for every row must not read a whole table each time, or years of records make it take minutes."""
import unittest
from api_case import ApiCase

class Indexes(ApiCase):
    def test_what_is_asked_for_every_row_is_looked_up(self):
        self.get("owner","overview")
        for index,question in (
                ("messages_of_chat","SELECT count(*) FROM chat_messages WHERE chat='a'"),
                ("job_changes_of_job","SELECT * FROM job_changes WHERE job_id='a'"),
                ("attempts_of_agent","SELECT provider,count(*) FROM attempts WHERE agent='a' GROUP BY provider"),
                ("attempts_of_provider","SELECT max(recorded_at) FROM attempts WHERE provider='a' AND simulated=0"),
                ("checks_of_task","SELECT * FROM task_checks WHERE task='a' AND number=1"),
                ("owner_runs_of","SELECT * FROM owner_runs WHERE agent='a' AND kind='day'"),
                ("owner_runs_by_provider","SELECT max(began) FROM owner_runs WHERE provider='a' AND real=1")):
            plan = " ".join(str(r[-1]) for r in self.sql("EXPLAIN QUERY PLAN "+question))
            self.assertIn(index,plan,question)
