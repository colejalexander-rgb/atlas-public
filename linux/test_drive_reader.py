"""The drive reader: made-up smartctl output and kernel lines, never a real drive."""
import io, json, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import drive_reader

def attribute(number,value): return dict(id=number,raw=dict(value=value))
MADE_UP = json.dumps(dict(serial_number="MADE-UP-123",model_name="Made Up Drive",smart_status=dict(passed=True),temperature=dict(current=31),
    ata_smart_attributes=dict(table=[attribute(5,0),attribute(187,0),attribute(188,1),attribute(199,4),attribute(9,1000)])))
KERNEL = "sd 0:0:0:0: [sda] uas_eh_abort_handler 0\nI/O error, dev sda, sector 5\nusb 9-9: reset high-speed USB device number 3 using xhci_hcd\nI/O error, dev sdb, sector 5\nscsi host0: uas\nEXT4-fs (sda2): mounted filesystem\n"

class Reading(unittest.TestCase):
    def test_only_numbers_are_taken(self):
        self.assertEqual(drive_reader.smart(MADE_UP),dict(healthy=True,temp_c=31,reallocated=0,uncorrectable=0,timeouts=1,transfer_errors=4))
    def test_what_is_missing_stays_missing(self):
        for text in (None,"","not json","{}"): self.assertEqual(drive_reader.smart(text),{})
    def test_trouble_lines_are_counted_and_ordinary_ones_are_not(self):
        self.assertEqual((drive_reader.dropouts(KERNEL,["sda\\d*"]),drive_reader.dropouts(None,["sda"])),(2,None))
    def test_the_disk_under_a_volume_is_found(self):
        said = {"findmnt":"/dev/mapper/ubuntu--vg-root\n","lsblk":"dm-0 lvm\nsda3 part\nsda disk\n","smartctl":MADE_UP,"journalctl":KERNEL+"EXT4-fs error (device dm-0): made up\n"}
        with patch.object(drive_reader,"run",lambda *c:said[c[0]]):
            self.assertEqual(drive_reader.system_drive(),("/dev/sda",["dm-0"]))
            found = drive_reader.read(*drive_reader.system_drive())
        self.assertEqual((found["temp_c"],found["dropouts"]),(31,3))
    def test_the_units_may_open_a_volume(self):
        self.assertIn("\nDeviceAllow=block-device-mapper r\n",drive_reader.SERVICE)
    def test_a_failure_says_which_part_failed(self):
        def main(said):
            with tempfile.TemporaryDirectory() as d,patch.object(drive_reader,"run",lambda *c:said.get(c[0])),patch.object(sys,"argv",["x","--out",d+"/o"]),patch("sys.stderr",io.StringIO()) as err:
                try: drive_reader.main()
                except SystemExit as e: return str(e.code),err.getvalue(),Path(d,"o").exists()
                return "",err.getvalue(),Path(d,"o").exists()
        disk = {"findmnt":"/dev/sda2\n","lsblk":"sda2 part\nsda disk\n"}
        self.assertIn("was not found",main({"findmnt":"/dev/sda2\n"})[0])
        self.assertEqual(main(disk)[::2],("1",False)); self.assertIn("smartctl gave no figures",main(disk)[1])
        code,said,written = main(dict(disk,journalctl=KERNEL))
        self.assertEqual((code,written),("",True)); self.assertIn("smartctl gave no figures",said)
    def test_the_file_has_no_name_or_serial_number(self):
        said = {"findmnt":"/dev/sda2\n","lsblk":"sda2 part\nsda disk\n","smartctl":MADE_UP,"journalctl":KERNEL}
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)/"drive.json"
            with patch.object(drive_reader,"run",lambda *c:said[c[0]]),patch.object(sys,"argv",["x","--out",str(out)]): drive_reader.main()
            text = out.read_text()
            self.assertEqual((json.loads(text)["dropouts"],json.loads(text)["temp_c"],out.stat().st_mode&0o777),(2,31,0o644))
        self.assertFalse(any(x in text for x in ("MADE-UP","Made Up","/dev/")))
    def test_units_are_only_written(self):
        with tempfile.TemporaryDirectory() as d:
            with patch.object(sys,"argv",["x","--units",d]): drive_reader.main()
            service = (Path(d)/"atlas-drive-reader.service").read_text()
            self.assertIn("DevicePolicy=closed",service); self.assertIn("PrivateNetwork=yes",service)

if __name__=="__main__": unittest.main()
