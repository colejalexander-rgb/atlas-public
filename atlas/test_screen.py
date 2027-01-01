"""What shared notes refuse and what they must let through (roadmap F1). Every credential here is made up."""
import json, random, re, time, unittest
from pathlib import Path
import app, features, screen

T = "Zq3vLx8-Kp0TnR5_yWb7JdG2sHc9MfQ4uXe1AoN6iVk"   # 43 characters, the shape of secrets.token_urlsafe(32)
DOC = "1"+T
HERE = Path(__file__).resolve().parent
class Screen(unittest.TestCase):
    def refused(self,*texts):
        for text in texts:
            with self.subTest(text): self.assertTrue(screen.secret(text))
    def kept(self,*texts):
        for text in texts:
            with self.subTest(text): self.assertFalse(screen.secret(text))
    def test_a_token_is_refused_however_it_is_written(self):
        self.refused(T,f"use {T} today",f"ATLAS_OWNER_TOKEN {T}",f"ATLAS_OWNER_TOKEN is {T}",f"`ATLAS_OWNER_TOKEN`: {T}",f"`ATLAS_OWNER_TOKEN`: `{T}`",
            f"**Token:** {T}",f"**Token**: {T}",f"| token | {T} |",f"|token|{T}|",f'"token": "{T}"',f"https://example.org/x|{T}|",f"[link](https://example.org/x){T}")
    def test_names_are_read_whatever_their_style(self):
        for name in ("ownerToken","accessToken","clientSecret","passphrase","passwords","WINPASS","SMTP_PASS","dbPassword","OWNERTOKEN","X-Auth-Token","TOKEN_PRODUCTION","AWS_SECRET_ACCESS_KEY","api key","apiKey","recovery key","token2"):
            self.refused(*(f"{name}{sep}hunter22xyz" for sep in (": ","="," = ",":"," => ")))
    def test_labelled_values(self):
        self.refused("PIHOLE_WEB_PASSWORD='my pass phrase'",'WINPASS="my pass phrase"',"passphrase: correct horse battery staple","the password is hunter22!","The password is now hunter22",
            "password is 12345678","password was P@ssword","| password | hunter22x |","**Password** is `hunter22x`","token: 123456","password:\nhunter22x","token "+"0a1b2c3d"*8,"see https://example.org/x?token=abcdef12")
    def test_keys_that_name_their_service(self):
        """Joined here, so that no scanner takes this file for a leak."""
        run = "Ab3dEf6hIj9kLm2nOp5qRs8tUv1wXy4zAb3dEf6hIj9kLm2nOp5qRs8t"
        self.refused(*(a+b for a,b in (("sk_li"+"ve_",run[:24]),("rk_te"+"st_",run[:24]),("whs"+"ec_",run[:32]),("glp"+"at-",run[:20]),("h"+"f_",run[:34]),("np"+"m_",run[:36]),("GOC"+"SPX-",run[:28]),
            ("dop"+"_v1_","0a1b2c3d"*8),("ASI"+"A","ABCDEFGH23456789"),("AGE-SECRET"+"-KEY-1","Q3"*29),("12345678:"+"AA",run[:33]),
            ("https://hooks.slack.com/services/T0AAAAAAA/B0AAAAAAA/",run[:24]),("https://discord.com/api/webhooks/123456789012345678/",run),
            ("postgres://atlas:","hunter22xyz@db/atlas"),("https://cole:","hunter22xyz@example.org/x"),("Authorization: Basic ","Y29sZTpodW50ZXIyMg=="))))
        self.kept("http://127.0.0.1:8876/v1/health","ssh cole@box:/home/cole","open https://example.org:8443/a and mail a@example.org","basic authorization is off","shelf_life and self_test_results","Authorization: basic checks pass")
    def test_ordinary_notes_pass(self):
        self.kept("token_count=1234567","Token_usage: 120000","secret_scan: passed all","password is changed!","The password is **changed**.","fresh_tokens: 1200000","output_tokens=1,200,000","Tokens: 120k/month","tokens: unknown","fresh_tokens=1200,cached_tokens=300,output_tokens=50","read -p 'Password: ' P && unset P",
            "Secrets: none are stored","passwords: rotated 2027-01-04","password_manager: Bitwarden","token_type: bearer","The token is 43-character text","The token is SHA-256 hashed","The token is read-only","| token | stored in the manager |",
            "| Token | Password |\n| --- | --- |","| token | docs/ai/specs/JOB-02.md |","| token | JOB-0002 |","first_pass: complete","bypass: disabled","PASS: 26 tests","BYPASS=disabled","Status pass: verify.py","Token handling is tested","PWD=/home/user1/atlas")
    def test_long_names_that_are_not_secrets_pass(self):
        self.kept("7a3bafe"+"0c"*17,"0a1b2c3d"*8,("0a1b2c3d"*8).upper(),"sha256:"+"0a1b2c3d"*8,"commit 7a3bafe"+"0c"*17,
            f"https://docs.google.com/document/d/{DOC}/edit",f"[Handoff](https://drive.google.com/file/d/{DOC}/view)",f"https://drive.google.com/open?id={DOC}",f"docs.google.com/document/d/{DOC}/edit",
            f"Evidence: PR 11 and https://docs.google.com/document/d/{DOC}/edit?usp=sharing. Next: read it","https://github.com/colejalexander-rgb/Atlas/commit/"+"0c"*20,
            "Claude-Handoff-07-Network-Page-And-Wide-Layout-2026-12-28.md","Atlas_Project_Brief_Revision_12_Final_Draft_For_Cole_2026.docx","Report-123e4567-e89b-42d3-a456-426614174000-Final.json",
            "TestThatTheOwnerCanReadEveryHistoryEntryInAtlas2026","claude/Project-Thread-38fvr6-And-Some-Further-Long-Words")
    def test_nearly_every_made_up_token_is_seen(self):
        r = random.Random(7); letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
        missed = sum(not screen.secret("".join(r.choices(letters,k=43))) for _ in range(5000))
        self.assertLess(missed,50)
    def test_the_documents_here_pass(self):
        """Command lines that set a token have the shape on purpose. Everything else written here must be storable."""
        meant = re.compile(r"_TOKEN ?=")
        for file in [p for p in HERE.parent.rglob("*.md") if not {"node_modules",".venv",".git"}&set(p.parts)]:
            for n,line in enumerate(file.read_text(encoding="utf8").splitlines(),1):
                if screen.secret(line): self.assertRegex(line,meant,f"{file.name}:{n}")
    def test_hostile_text_is_read_quickly(self):
        for piece in ("token","token=","token='","token=\u201c","token ","token is ","token|","api key ","eyJ","eyJaaaaaaaa.","a","A1a","-","_","*","`"," ","\n","https://","http://x","bearer ","-----BEGIN ","-----BEGIN PRIVATE KEY","token is now ","sk-","'",":","://","://a:","authorization: ","whsec_"):
            for text in (piece*(60000//len(piece)),"token"+piece*(60000//len(piece)),"token"+piece*(60000//len(piece))+"!"):
                start = time.process_time(); screen.secret(text); self.assertLess(time.process_time()-start,2,repr(piece))

KEY = "ghp_"+"a1"*18
class Cover(unittest.TestCase):
    """Code and output that an agent hands in: only the lines with a secret go."""
    def gone(self,*lines):
        for line in lines:
            with self.subTest(line): self.assertEqual(screen.cover(f"a\n{line}\nb"),(f"a\n{screen.HIDDEN}\nb",{1}))
    def test_lines_with_a_secret_go(self):
        self.gone(KEY,"password = 'hunter22x'","export DB_PASS=hunter22x",'{"token": "abcdef123456"}',"api_key: abcdef123456","API_TOKEN=abcdef123456\r","https://cole:hunter22xyz@example.org/x",
            'password: str = "hunter22x"','const token: string = "abcdef123456"','password=b"hunter22x"',"password = 'S3cret.pass99'","password = 'S3cret$pass99'","<password>hunter22x</password>","mysql --password hunter22x",'{"command":["x","--password","hunter22x"]}',"DB_PASSWORD=MySecret2024","API_TOKEN=mkey8f3a2b1c9d0e7f","DB_PASSWORD=correctHorseBattery92","password => hunter22x",json.dumps(["deploy","--token","hunter22x"]),
            "API_KEY=SG."+"a1"*10+"."+"b2"*10,"VAULT_TOKEN=hvs."+"a1"*12,"postgres://atlas:hunter22x@localhost/db")
    def test_colours_invisible_characters_and_escapes_do_not_help(self):
        said = json.dumps({"text":f"cat x\n{KEY}\tok"}); named = json.dumps({"text":"cat x\npassword=hunter22x\nok"})
        self.gone(f"\x1b[32m{KEY}\x1b[0m","\x1b[01;31m\x1b[Kghp_\x1b[m\x1b[K"+"a1"*18,f"\x1b[?25l{KEY}","gh\u200bp_"+"a1"*18,"pass\u200bword = 'hunter22x'","password\0=hunter22x",said,named,json.dumps(said),json.dumps(named),json.dumps(json.dumps({"token":"abcdef123456"})),json.dumps("\x1b[32m"+KEY))
        for text in ("gh\u200bp_"+"a1"*18,f"\x1b[32m{KEY}",json.dumps("x\n"+KEY)): self.assertTrue(screen.hidden(text))
        self.assertFalse(screen.hidden("The test passed. 3 files changed"))
    def test_ordinary_code_and_output_stay(self):
        text = "\n".join(("token = secrets.token_urlsafe(32)","password=form.get('p1')","token = tokens[1]","key = f'{name}1'","API_KEY=$KEY_2","tokens: 120000","token=sha256(x1).hexdigest()",'"integrity": "sha512-'+T+T+'=="',"index "+"0a1b"*10+".."+"1c2d"*10,"def password2hash(password): pass","The token is kept in the store","assert secret != other",
            "password: Uint8Array","cancelToken: defaultToConfig2","password = password1","assert token == expected_token_2","secretName: app-tls-2","postgres://user:password@localhost:5432/db","API_KEY=your-api-key-here-1","PASSWORD=changeme1","if '-----BEGIN PRIVATE KEY-----' in text:","    raise ConfigurationError","# -----BEGIN PRIVATE KEY----- is refused","# see docs/security/keyhandling"))
        self.assertEqual(screen.cover(text),(text,set()))
    def test_a_private_key_goes_whole_however_it_is_shown(self):
        for kind in ("RSA PRIVATE KEY","PRIVATE KEY","PGP PRIVATE KEY BLOCK"):
            begin,end,body = f"-----BEGIN {kind}-----",f"-----END {kind}-----",["Proc-Type: 4,ENCRYPTED","",*["MIIE3bcd+/"*6]*3,"QUJD="]
            for show in ("{}","{}\r","    12\t{}","web  | {}","# {}","\x1b[32m+{}\x1b[m","'{}\\n' +","{} \\"):
                key = [show.format(x) for x in (begin,*body,end)]
                with self.subTest((kind,show)): self.assertEqual(screen.cover("\n".join(["x","y y",*key,"z z"]))[1],set(range(2,2+len(key))))
            for key in ([begin,*body],[*body,end]):
                with self.subTest(key):
                    left = screen.cover("\n".join(["+x = {","+"+"\n+".join(key),"+x = }"]),diff=True)[0]
                    self.assertEqual(left.split("\n"),["+x = {","+"+screen.HIDDEN,*["+"+screen.MORE]*(len(key)-1),"+x = }"])
            self.gone(json.dumps({"text":"\n".join((begin,*body,end))}),"\u200b".join(("-----BE","GIN "+kind+"-----"+"\\n"+"MIIE3bcd+/"*6)))
    def test_only_a_line_that_was_there_or_goes_does_not_count_as_added(self):
        def adds(*lines): text = "\n".join(lines); return screen.adds(text,screen.cover(text,diff=True)[1])
        head = "diff --git a/x b/x","--- a/x","+++ b/x","@@ -1,2 +1,2 @@"
        for line in ("-"+KEY," "+KEY,"@@ -9 +9 @@ "+KEY,"+ok"): self.assertFalse(adds(*head,line,"+x"),line)
        for lines in ((*head,"+"+KEY),(f"diff --git a/{KEY} b/{KEY}","new file mode 100644"),(*head,"-a","diff --git a/a b/b","rename from a",f"rename to {KEY}"),(f"Binary files /dev/null and b/{KEY} differ",),
            ("diff --cc x","@@@ -1 -1 +1 @@@"," +"+KEY),(KEY,),("> "+KEY,),(" "+KEY,),(*head,"\x1b[32m+"+KEY)): self.assertTrue(adds(*lines),lines)
    def test_a_key_that_is_taken_away_adds_none(self):
        body = "".join(f"-{'aB3dE5gH'*8}\n" for _ in range(5)); gone = "diff --git a/k b/k\n--- a/k\n+++ /dev/null\n@@ -1,6 +0,0 @@\n------BEGIN PRIVATE KEY-----\n"+body
        for text in (gone,gone.strip(),gone+"------END PRIVATE KEY-----\n"): left,went = screen.cover(text,diff=True); self.assertNotIn("aB3dE5gH",left); self.assertFalse(screen.adds(text,went))
        new = gone.replace("\n-","\n+"); self.assertTrue(screen.adds(new,screen.cover(new,diff=True)[1]))
    def test_a_long_change_made_to_be_slow_is_searched_in_seconds(self):
        # As long as a worker waits for the search. GitHub's computers can take more than twice the 3.5 seconds of a usual one.
        begin,end = "+-----BEGIN PRIVATE KEY-----\n","+-----END PRIVATE KEY-----\n"
        for piece in (begin+end,end+begin,begin,end,begin+"+\n"*118+end,begin*60+end*60,begin+"+QUJDQUJDQUJDQUJD\n"):
            text = piece*((2<<20)//len(piece)); start = time.process_time(); screen.keys(text.split("\n")); self.assertLess(time.process_time()-start,20,piece[:60])
        text = (begin*100+"+"+"a "*(1<<20)+"\n"+end*100); start = time.process_time(); screen.keys(text.split("\n")); self.assertLess(time.process_time()-start,20,"one long line")
    def test_covering_twice_changes_nothing(self):
        once = screen.cover("+password = 'hunter22x'\n+ok",diff=True)[0]; self.assertEqual(screen.cover(once,diff=True),(once,set()))
    def test_hostile_text_is_covered_quickly(self):
        for piece in ("token","token=","token='","token ","-","_","a","A1a"," ","\n","\x1b[","\x1b[0m","://a:","-----BEGIN ","-----BEGIN PRIVATE KEY-----","-----BEGIN PRIVATE KEY-----\n","-----END PRIVATE KEY-----\n","a\n","password: a1b2c3d4e\n","-----BEGIN PRIVATE KEY-----\n"+"QUJD"*5+"\n","\\","\\n","--token ","token:a","token>","PRIVATE "):
            for text in (piece*(65536//len(piece)),"-----BEGIN PRIVATE KEY-----\n"+piece*(65000//len(piece))+"!"):
                start = time.process_time(); screen.cover(text,diff=True); self.assertLess(time.process_time()-start,2,repr(piece))

class PrivateLinks(unittest.TestCase):
    def test_google_addresses_are_refused(self):
        for at in ("colab.research.google.com/drive/ID","spreadsheets.google.com/ccc/ID","script.google.com/d/ID/edit","sites.google.com/d/ID/edit","mail.google.com/mail/u/0","keep.google.com/u/0","photos.google.com/share/ID",
                   "lookerstudio.google.com/reporting/ID","storage.cloud.google.com/b/x","forms.gle/ID","goo.gl/ID","photos.app.goo.gl/ID","g.co/ID","www.google.com/amp/s/docs.google.com/document/d/ID","google.com/x","www.google.co.uk/amp/s/docs.google.com/x",
                   "www.google.de/x","docs-google-com.translate.goog/document/d/ID","www.googleapis.com/drive/v3/files/ID","Script.Google.com.:443/d/ID"):
            with self.subTest(at): self.assertFalse(features.evidence("https://"+at))
    def test_other_addresses_still_count(self):
        for at in ("github.com/colejalexander-rgb/Atlas/pull/21","notgoogle.com/x","google.com.example.org/x","mygoo.gl/x","google.example.org/x","docs.python.org/3/library/re.html","raw.githubusercontent.com/a/b/main/x.md"):
            with self.subTest(at): self.assertTrue(features.evidence("https://"+at))

if __name__=="__main__": unittest.main()
