"""Tests that look for private values must not be fooled by chance, and must still find a real one."""
import json, unittest
from api_case import lasting

class Lasting(unittest.TestCase):
    def test_a_value_made_by_chance_is_not_searched(self):
        for by_chance in ("11111750-1500-4000-8000-000000000175","0"*29+"175","sha256:"+"0"*60+"1500","2026-12-30T17:12:12.501750+00:00"):
            for text in (json.dumps([by_chance]),json.dumps(json.dumps(dict(request_id=by_chance))),str([(1,by_chance)]).lower()):
                self.assertFalse([v for v in ("175","1500","12.50") if v in lasting(text)],text)
    def test_a_real_value_is_still_found(self):
        for value in ("175","1500","12.50","61000","Example Bank","2026-12-30","1500000000000000"):
            for text in (json.dumps(dict(kept=value)),json.dumps(json.dumps(dict(kept=value))),f"places: {value}",f"sha256:{'0'*64} {value}"):
                self.assertIn(value,lasting(text))
