"""Labeled synthetic audio: a known header must come back exactly, through noise and a lost copy."""
import random, tempfile, unittest
from pathlib import Path
from unittest import mock
from sdr import decode, encode, parse, read_wav, vote, write_wav

HEADER = "ZCZC-WXR-TOR-039001-039003+0045-3621915-KABC/NWS-"
OTHER = "ZCZC-WXR-SVR-039003+0045-3621916-KABC/NWS-"
RATE = 22050

class Same(unittest.TestCase):
    def test_known_sample_through_a_file(self):
        with tempfile.TemporaryDirectory() as d:
            write_wav(Path(d)/"a.wav",encode([HEADER,"NNNN"],RATE,.3),RATE)
            self.assertEqual(decode(*read_wav(Path(d)/"a.wav")),[dict(message=HEADER,copies=3),dict(message="NNNN",copies=3)])
    def test_noise_and_a_damaged_copy_are_outvoted(self):
        audio = encode([HEADER],RATE,.3)
        rng = random.Random(7)
        audio = [x+rng.gauss(0,.15) for x in audio]
        length = (len(audio)-4*int(RATE*.3))//3
        second = int(RATE*.3)*2+length
        middle = second+length//2
        audio[middle:middle+900] = [0.0]*900
        [m] = decode(audio,RATE)
        self.assertEqual(m["message"],HEADER)
    def test_two_alerts_close_together_stay_apart(self):
        other = "ZCZC-WXR-SVR-039003+0045-3621916-KABC/NWS-"
        heard = decode(encode([HEADER.replace("-039003",""),other],RATE,.3),RATE)
        self.assertEqual(heard,[dict(message=HEADER.replace("-039003",""),copies=3),dict(message=other,copies=3)])
    def hear(self,*texts):
        """Decode these copies, two seconds apart."""
        with mock.patch("sdr.bursts",return_value=[(i*RATE*2,t) for i,t in enumerate(texts)]): return decode([],RATE)
    def test_one_badly_damaged_copy_is_outvoted_wherever_it_falls(self):
        bad = HEADER.replace("039001-039003","911001-911003")
        self.assertGreater(sum(a!=b for a,b in zip(HEADER,bad)),5); parse(bad)
        for copies in ((bad,HEADER,HEADER),(HEADER,bad,HEADER),(HEADER,HEADER,bad)):
            self.assertEqual(self.hear(*copies),[dict(message=HEADER,copies=3)])
            self.assertEqual(self.hear(*copies,*[OTHER]*3),[dict(message=HEADER,copies=3),dict(message=OTHER,copies=3)])
    def test_two_broadcasts_never_blend_when_copies_are_lost(self):
        near = HEADER.replace("TOR","TOA")
        for other in (OTHER,near):
            for a,b in ((3,3),(2,3),(3,2),(2,2),(1,3),(3,1)):
                self.assertEqual(self.hear(*[HEADER]*a,*[other]*b),[dict(message=HEADER,copies=a),dict(message=other,copies=b)],(other,a,b))
    def test_two_copies_that_differ_are_unclear_not_guessed(self):
        self.assertEqual(self.hear(HEADER,HEADER.replace("TOR","TOA")),[dict(message=HEADER.replace("TOR","TO?"),copies=2,unclear=True)])
        # Too different to be one message: both are shown and neither is trusted.
        self.assertEqual(self.hear(HEADER,OTHER),[dict(message=HEADER,copies=1,unclear=True),dict(message=OTHER,copies=1,unclear=True)])
        self.assertEqual(self.hear(HEADER),[dict(message=HEADER,copies=1)])
    def test_an_outvoted_copy_does_not_break_a_tie(self):
        a,b,far = HEADER,HEADER.replace("TOR","TOA"),HEADER.replace("TOR","TOA").replace("039001-039003","911001-911003")
        self.assertEqual(self.hear(a,b,far),[dict(message=HEADER.replace("TOR","TO?"),copies=3,unclear=True)])
    def test_a_cut_off_copy_does_not_shorten_a_whole_one(self):
        cut = HEADER[:30]
        for copies in ((cut,HEADER),(HEADER,cut),(cut,HEADER[:20],HEADER),(cut,cut,HEADER)):
            self.assertEqual(self.hear(*copies),[dict(message=HEADER,copies=len(copies))])
        self.assertEqual(self.hear(HEADER,HEADER,HEADER[:8],*[OTHER]*3),[dict(message=HEADER,copies=3),dict(message=OTHER,copies=3)])
        self.assertEqual(self.hear(cut),[dict(message=cut,copies=1,unclear=True)])
    def test_a_cut_off_copy_still_votes_on_what_it_has(self):
        wrong = HEADER.replace("TOR","TOA")
        for copies in ((HEADER[:30],HEADER[:30],wrong),(wrong,HEADER[:20],HEADER[:40])):
            self.assertEqual(self.hear(*copies),[dict(message=HEADER,copies=3)])
        self.assertEqual(self.hear(HEADER[:30],wrong),[dict(message=HEADER.replace("TOR","TO?"),copies=2,unclear=True)])
    def test_a_tie_beside_a_cut_off_copy_is_not_two_clear_alerts(self):
        a,b,cut = HEADER,HEADER.replace("TOR","TOA"),HEADER[:8]
        for copies in ((a,cut,b),(cut,a,b),(a,b,cut)):
            for after in ((),(OTHER,)*3):
                heard = self.hear(*copies,*after)
                self.assertTrue(all(m.get("unclear") for m in heard if m["message"]!=OTHER),heard)
                self.assertEqual(OTHER in [m["message"] for m in heard if not m.get("unclear")],bool(after))
    def test_a_tie_is_not_guessed(self):
        self.assertEqual([vote(c) for c in ("AAB","AB","A")],["A","?","A"])
    def test_silence_and_noise_decode_to_nothing(self):
        rng = random.Random(3)
        self.assertEqual(decode([0.0]*RATE,RATE),[])
        self.assertEqual(decode([rng.gauss(0,.3) for _ in range(RATE)],RATE),[])
    def test_fields(self):
        f = parse(HEADER)
        self.assertEqual((f["event"],f["areas"],f["minutes"],f["sender"]),("TOR",["039001","039003"],45,"KABC/NWS"))
        for bad in ("NNNN",HEADER[:-1],HEADER.replace("3621915","3672599"),HEADER.replace("WXR","XXX")):
            with self.assertRaises(ValueError): parse(bad)

if __name__=="__main__": unittest.main()
