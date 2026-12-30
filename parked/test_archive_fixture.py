import unittest
from pathlib import Path
from archive_fixture import inspect_bytes
fixture = Path(__file__).with_name("synthetic_archive.csv").read_bytes()

class ArchiveTests(unittest.TestCase):
    def test_counts(self):
        r=inspect_bytes(fixture)
        self.assertEqual((r["rows"],r["invalid_rows"],r["missing_measurements"]),(3,1,11))
    def test_deterministic(self):
        self.assertEqual(inspect_bytes(fixture), inspect_bytes(fixture))
    def test_original_unchanged(self):
        inspect_bytes(fixture)
        self.assertEqual(Path(__file__).with_name("synthetic_archive.csv").read_bytes(),fixture)
    def test_schema(self):
        with self.assertRaises(ValueError):
            inspect_bytes(fixture.replace(b"schema_version",b"version",1))
    def test_order(self):
        with self.assertRaises(ValueError):
            inspect_bytes(fixture.replace(b"1,2,2000",b"1,0,2000",1))
    def test_truncation(self):
        with self.assertRaises(ValueError):
            inspect_bytes(fixture.rsplit(b",",1)[0])
    def test_invalid_not_zero(self):
        with self.assertRaises(ValueError):
            inspect_bytes(fixture.replace(b"1,1,1000,,,,",b"1,1,1000,,0,,",1))

if __name__ == "__main__":
    unittest.main()
