"""Run readiness.sh against made-up machines. Nothing here reads the real hardware."""
import os, re, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent/"readiness.sh"
BASH = shutil.which("bash")
SECRETS = ["SER1AL","aabbccddeeff","aa:bb:cc:dd:ee:ff","coles-box","192.168.7.7","Family photos","UUID-1234"]
SMART_OK = """SMART overall-health self-assessment test result: PASSED
Critical Warning:                   0x00
Percentage Used:                    12%
Power On Hours:                     9,120
Media and Data Integrity Errors:    0
"""

@unittest.skipIf(BASH is None or sys.platform=="win32","needs bash on Linux")
class Readiness(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = Path(d.name)
        self.root,self.bin = self.dir/"root",self.dir/"bin"
        self.bin.mkdir()
        self.machine()

    def put(self,path,text):
        p = self.root/path
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(text+"\n")
    def tool(self,name,output,code=0):
        p = self.bin/name
        (self.dir/f"{name}.out").write_text(output)
        p.write_text(f'#!{BASH}\necho "{name} $*" >> "{self.dir}/calls"\nwhile IFS= read -r l; do echo "$l"; done < "{self.dir}/{name}.out"\nexit {code}\n')
        p.chmod(0o755)
    def machine(self,ram=8010000,flags="fpu lm vmx"):
        self.put("proc/cpuinfo",f"processor\t: 0\nmodel name\t: Example CPU 4200U\nphysical id\t: 0\ncore id\t: 0\nflags\t\t: {flags}\n\nprocessor\t: 1\nmodel name\t: Example CPU 4200U\nphysical id\t: 0\ncore id\t: 1\nflags\t\t: {flags}\n")
        self.put("proc/meminfo",f"MemTotal:  {ram} kB\nMemFree: 1 kB")
        dmi = "sys/class/dmi/id/"
        self.put(dmi+"sys_vendor","Example Corp"); self.put(dmi+"product_name","Book 14")
        self.put(dmi+"product_serial","SER1AL"); self.put("etc/hostname","coles-box")
        disk = "sys/block/nvme0n1/"
        self.put(disk+"size","500118192"); self.put(disk+"removable","0")
        self.put(disk+"queue/rotational","0"); self.put(disk+"device/model","Example SSD 256")
        self.put(disk+"device/serial","SER1AL"); self.put("sys/block/loop0/size","99")
        nic = "sys/class/net/enxaabbccddeeff/"
        self.put(nic+"address","aa:bb:cc:dd:ee:ff"); self.put(nic+"carrier","1"); self.put(nic+"speed","1000"); self.put(nic+"device/uevent","DRIVER=r8152")
        self.put("sys/class/net/wlp2s0/wireless/x","1"); self.put("sys/class/net/wlp2s0/device/uevent","DRIVER=iwlwifi")
        self.put("sys/class/net/lo/address","00:00:00:00:00:00")
        bat = "sys/class/power_supply/BAT0/"
        for k,v in dict(type="Battery",energy_full="30000000",energy_full_design="50000000",cycle_count="412",status="Full",serial_number="SER1AL").items(): self.put(bat+k,v)
        self.put("sys/class/power_supply/AC/type","Mains"); self.put("sys/class/power_supply/AC/online","1")
        self.put("sys/class/thermal/thermal_zone0/temp","47000")
    def go(self,path=None,**env):
        r = subprocess.run([BASH,str(SCRIPT)],env={"PATH":str(path or self.bin),"READINESS_ROOT":str(self.root),**env},cwd=self.dir,capture_output=True,text=True,timeout=30)
        self.assertEqual((r.returncode,r.stderr),(0,""),r.stdout)
        for secret in SECRETS: self.assertNotIn(secret,r.stdout)
        return r.stdout

    def full(self,smart=SMART_OK):
        self.tool("smartctl",smart)
        self.tool("lsblk","ntfs\nvfat\nBitLocker\n")
        self.tool("dmidecode","\tMaximum Capacity: 16 GB\n\tNumber Of Devices: 2\n\tSize: 8 GB\n\tSerial Number: SER1AL\n\tSize: No Module Installed\n\tForm Factor: SODIMM\n")

    def test_good_computer(self):
        self.full(); out = self.go()
        for text in ("Example CPU 4200U","2 cores","64-bit: yes","Memory: 8 GB","Example SSD 256","256 GB","health passed","12% used","cable connected, 1000 Mb/s","60% of its original","Slots: 1 used, 1 empty"):
            self.assertIn(text,out)
        self.assertNotIn("RULED OUT:",out)
        self.assertIn("BitLocker",out)

    def test_works_without_any_tools(self):
        out = self.go(path=self.dir/"empty")
        self.assertIn("health unknown",out)
        self.assertIn("smartmontools",out)
        self.assertIn("Memory: 8 GB",out)
        self.assertNotIn("health passed",out)

    def test_failing_disk_is_ruled_out(self):
        self.full(SMART_OK.replace("PASSED","FAILED!"))
        self.assertRegex(self.go(),r"RULED OUT: .*disk")

    def test_worn_disk_and_media_errors_need_a_look(self):
        self.full(SMART_OK.replace(" 12%"," 93%").replace("Errors:    0","Errors:    7"))
        out = self.go()
        self.assertRegex(out,r"CHECK: .*93% used"); self.assertRegex(out,r"CHECK: .*7 .*errors")

    def test_reallocated_sectors_on_sata(self):
        self.full("SMART overall-health self-assessment test result: PASSED\n  5 Reallocated_Sector_Ct   0x0033   100   100   010    Pre-fail  Always       -       24\n  9 Power_On_Hours          0x0032   095   095   000    Old_age   Always       -       21000\n")
        self.assertRegex(self.go(),r"CHECK: .*24 reallocated")

    def test_smart_permission_failure_is_unknown(self):
        self.tool("smartctl","Smartctl open device: /dev/nvme0n1 failed: Permission denied\n",2)
        out = self.go()
        self.assertIn("health unknown",out); self.assertNotIn("health passed",out)

    def test_memory_limits(self):
        self.machine(ram=3900000); self.assertRegex(self.go(),r"CHECK: 4 GB")
        self.machine(ram=1900000); self.assertRegex(self.go(),r"RULED OUT: .*memory")

    def test_32_bit_is_ruled_out(self):
        self.machine(flags="fpu sse2"); self.assertRegex(self.go(),r"RULED OUT: .*32-bit")

    def test_no_ethernet_and_no_battery(self):
        shutil.rmtree(self.root/"sys/class/net/enxaabbccddeeff"); shutil.rmtree(self.root/"sys/class/power_supply")
        out = self.go()
        self.assertRegex(out,r"CHECK: No Ethernet"); self.assertIn("Battery: none found",out)

    def test_cable_unplugged_and_interface_down(self):
        self.put("sys/class/net/enxaabbccddeeff/carrier","0"); self.assertIn("no cable",self.go())
        (self.root/"sys/class/net/enxaabbccddeeff/carrier").unlink(); self.assertIn("cable state unknown",self.go())

    def test_link_speed(self):
        self.put("sys/class/net/enxaabbccddeeff/speed","100"); self.assertRegex(self.go(),r"CHECK: Ethernet linked at only 100")
        self.put("sys/class/net/enxaabbccddeeff/speed","-1"); out = self.go()
        self.assertIn("speed unknown",out); self.assertNotIn("CHECK: Ethernet",out)

    def test_empty_machine_does_not_crash(self):
        shutil.rmtree(self.root); self.root.mkdir()
        self.assertIn("unknown",self.go())

    def test_only_read_commands_are_used(self):
        self.full(); self.go()
        calls = (self.dir/"calls").read_text().splitlines()
        self.assertEqual({c.split()[0] for c in calls},{"smartctl","lsblk","dmidecode"})
        for c in calls:
            self.assertRegex(c,r"^(smartctl -n standby -H -A /dev/[a-z0-9]+|lsblk -nro FSTYPE /dev/[a-z0-9]+|dmidecode -t (16|17|memory))$")
        code = "\n".join(l for l in SCRIPT.read_text().splitlines() if not l.lstrip().startswith("#"))
        self.assertEqual([t for t in re.findall(r"\d?>+\s*\S+",code) if not re.match(r"\d?>\s*(/dev/null|&1)",t)],[])
        self.assertNotRegex(code,r"\b(dd|mkfs|fdisk|parted|wipefs|sgdisk|mount|umount|tee|rm|mv|cp|hdparm|eval|curl|wget|sudo)\b")

    def test_nothing_is_left_behind(self):
        before = sorted(str(p) for p in self.dir.rglob("*"))
        self.go()
        self.assertEqual(sorted(str(p) for p in self.dir.rglob("*")),before)
