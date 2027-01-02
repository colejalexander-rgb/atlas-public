"""The service that keeps the processor in light sleep. Nothing here starts it or opens the kernel's file."""
import configparser, shlex, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
UNIT = Path(__file__).resolve().parent/"atlas-light-sleep.service"

class LightSleep(unittest.TestCase):
    def setUp(self):
        self.unit = configparser.RawConfigParser(strict=True); self.unit.optionxform = str; self.unit.read(UNIT,"utf8")
    @unittest.skipIf(sys.platform=="win32","Linux host tool")
    def test_it_asks_for_two_microseconds_and_holds_the_file_open(self):
        """The same line with a made-up file and a program that looks at what is open instead of sleeping."""
        with tempfile.TemporaryDirectory() as d:
            f = Path(d)/"latency"; shell,flag,line = shlex.split(self.unit["Service"]["ExecStart"])
            self.assertIn("/dev/cpu_dma_latency",line); self.assertTrue(line.endswith("exec sleep infinity"))
            line = line.replace("test -c /dev/cpu_dma_latency && ","").replace("/dev/cpu_dma_latency",str(f)).replace("sleep infinity","readlink /proc/self/fd/3")
            done = subprocess.run([shell,flag,line],capture_output=True,text=True,timeout=20)
            self.assertEqual((str(f.resolve()),"2\n"),(done.stdout.strip(),f.read_text()),done.stderr)
    def test_it_reaches_that_one_device_only(self):
        s = self.unit["Service"]
        self.assertEqual(("closed","/dev/cpu_dma_latency w","","yes"),(s["DevicePolicy"],s["DeviceAllow"],s["CapabilityBoundingSet"],s["NoNewPrivileges"]))
    def test_it_comes_back_and_stays_closed_in(self):
        s = self.unit["Service"]
        self.assertEqual(("always","multi-user.target"),(s["Restart"],self.unit["Install"]["WantedBy"]))
        self.assertEqual(("yes","none","/proc/sys /sys","strict"),(s["PrivateNetwork"],s["RestrictAddressFamilies"],s["ReadOnlyPaths"],s["ProtectSystem"]))
    @unittest.skipUnless(shutil.which("systemd-analyze"),"systemd is not installed")
    def test_systemd_reads_the_file(self):
        done = subprocess.run(["systemd-analyze","verify",str(UNIT)],capture_output=True,text=True,timeout=60)
        self.assertNotIn(UNIT.name+":",done.stderr)

if __name__=="__main__": unittest.main()
