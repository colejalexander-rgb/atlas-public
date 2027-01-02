import tempfile, unittest
import tokens

S = "session_" + "a"*20


class Tokens(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name

    def test_a_reading_is_the_total_so_far(self):
        tokens.add(self.folder, S, ["m-1=1,2,3,4"])
        record = tokens.add(self.folder, S, ["m-1=2,4,6,8", "m-2=1,1,1,1"], total="3,5,7,9")
        self.assertEqual(tokens.used(record)["m-1"], dict(input=2, cache_write=4, cache_read=6, output=8))
        self.assertEqual([r["checked"] for r in record["readings"]], [False, True])

    def test_a_count_that_fell_started_again(self):
        tokens.add(self.folder, S, ["m=10,10,10,10"])
        record = tokens.add(self.folder, S, ["m=1,2,3,4"])
        self.assertEqual(tokens.used(record)["m"], dict(input=11, cache_write=12, cache_read=13, output=14))

    def test_wrong_input_records_nothing(self):
        for models, total in ((["m=1,2,3"], None), (["m=1,2,3,4"], "1,2,3,5"), (["no text here!=1,2,3,4"], None), ([], None)):
            with self.assertRaises(ValueError):
                tokens.add(self.folder, S, models, total)
        with self.assertRaises(ValueError):
            tokens.add(self.folder, "../x", ["m=1,2,3,4"])
        self.assertIsNone(tokens.read(self.folder, S))

    def test_a_pull_request_says_what_is_missing_and_shared(self):
        other = "session_" + "b"*20
        tokens.add(self.folder, S, ["m=1,2,3,4"])
        text = tokens.report(self.folder, {7: {S, other}, 8: {S}}, 7)
        self.assertIn("Anthropic | m | 1 | 1 | 2 | 3 | 4", text)
        self.assertIn("1 of 2 sessions known", text)
        self.assertIn("also worked on #8", text)
        self.assertIn("unknown", tokens.report(self.folder, {}, 9))
        self.assertIn("1 of 2 merged", tokens.report(self.folder, {7: {S, other}, 8: {S}}))


if __name__ == "__main__":
    unittest.main()
