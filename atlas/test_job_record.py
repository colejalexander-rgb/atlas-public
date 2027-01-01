"""JOB-31: the master record, its versions, the files and what is kept with an application. Every person is made up."""
import base64, io, json, re, shutil, unittest, zlib
from unittest.mock import patch
from docx import Document
import app, job_record, recovery, resume_files
import test_job_search as shared
from api_case import ApiCase
from test_job_day import id, many

PASTED = """Robin Sample
Springfield

WORK EXPERIENCE

Northwind Health    Mar 2024 - Oct 2025
Operations Analyst    Rivertown, WI
• Reconciled 400 claim payments a week
• Wrote the test cases for a new benefits setup and
the notes that went with them
Inventory Clerk | Jan 2023 - Feb 2024
• Counted stock

EDUCATION

Lakeside College    May 2023
Bachelor's Degree, Accounting    Lakeside, WI
• GPA: 3.5/4.0

CERTIFICATIONS & SKILLS
• Certifications: Claims basics (Part 1, Part 2); First aid
• Technologies: Oracle; QuickBooks Desktop
"""
def pdf_text(data):
    """The words of one of Atlas's own PDFs, a line for a line. No PDF reader is among Atlas's packages."""
    out = []
    for stream in re.findall(rb"stream\r?\n(.*?)endstream",data,re.S):
        page = zlib.decompress(base64.a85decode(stream.strip().removesuffix(b"~>"))).decode("latin-1")
        for block in re.findall(r"\bBT\b(.*?)\bET\b",page,re.S):
            for line in block.split("T*"): out.append("".join(re.sub(r"\\([0-7]{3})|\\(.)",lambda m:chr(int(m[1],8)) if m[1] else m[2],x) for x in re.findall(r"\(((?:\\.|[^\\)])*)\) Tj",line)))
    return "\n".join(x for x in out if x).encode("latin-1").decode("cp1252")
class Record(ApiCase):
    begin,send,finish,about,decide,undo = (getattr(shared.Kept,n) for n in ("begin","send","finish","about","decide","undo"))
    def record(self): return self.get("owner","job-search/record")
    def save(self,entries,code=200,revision=None):
        return self.said("job-search/record",code,revision=self.record()["revision"] if revision is None else revision,entries=json.dumps(dict(entries=entries)))
    def said(self,path,code,**body):
        r = self.post("owner",path,**body); self.assertEqual(code,r.status_code,r.text); return r.json()
    def bring(self,text=PASTED,code=200): return self.said("job-search/record/import",code,revision=self.record()["revision"],text=text)
    def version(self,name="General",picked=None,id="",code=200):
        picked = [x["id"] for e in self.record()["entries"] for x in (e,*e["lines"])] if picked is None else picked
        return self.said("job-search/record/versions",code,revision=self.record()["revision"],version=json.dumps(dict(id=id,name=name,picked=picked)))
    def checked(self):
        e = self.record()["entries"]
        for x in e:
            x["checked"] = True
            for l in x["lines"]: l["checked"] = True
        self.save(e); return self.record()["entries"]
    def me(self,name="Robin Sample",contact=("robin@example.com",)): self.ok("owner","job-search/drafts/me",revision=self.get("owner","job-search/drafts/me")["revision"],me=json.dumps(dict(name=name,contact=list(contact))))
    def raw(self,v,job,code):
        r = self.http.post(f"/v1/job-search/record/versions/{v}/files",headers={"Authorization":"Bearer "+self.tokens["owner"]},json=dict(request_id=f"f{self.n}",**({"job":job} if job else {})))
        self.assertEqual(code,r.status_code,r.text); return r.json()
    def words(self,made):
        pdf = pdf_text(base64.b64decode(made["pdf"]))
        word = "\n".join(p.text for p in Document(io.BytesIO(base64.b64decode(made["docx"]))).paragraphs)
        return pdf,word

    def test_import(self):
        """RECORD-2. Everything is to check, and nothing is dropped."""
        self.bring(); self.assertEqual(["Robin Sample","Springfield"],self.record()["left"])
        with job_record.store(False) as c:
            for table in ("request_log","audit"): self.assertNotIn("Robin",json.dumps([list(x) for x in c.execute(f"SELECT * FROM {table}")]),"RECORD-1")
        r = self.record()["entries"]
        self.assertEqual([("work","Operations Analyst","Northwind Health","Rivertown, WI","Mar 2024 - Oct 2025"),("work","Inventory Clerk","Northwind Health","","Jan 2023 - Feb 2024"),("education","Lakeside College","","Lakeside, WI","May 2023"),("certifications","Certifications","","",""),("skills","Technologies","","","")],[(e["kind"],e["title"],e["org"],e["place"],e["dates"]) for e in r])
        self.assertEqual(["Reconciled 400 claim payments a week","Wrote the test cases for a new benefits setup and the notes that went with them"],[l["text"] for l in r[0]["lines"]])
        self.assertEqual(["Claims basics (Part 1, Part 2)","First aid"],[l["text"] for l in r[3]["lines"]]); self.assertFalse(any(x["checked"] for e in r for x in (e,*e["lines"])))
        said = json.dumps(r)
        for word in PASTED.replace("•"," ").split()[3:]:
            if word.strip("-|:;") and word.strip(";:") not in ("WORK","EXPERIENCE","EDUCATION","CERTIFICATIONS","&","SKILLS","Certifications","Technologies"): self.assertIn(word.strip(";"),said,word)
        self.bring(); again = self.record()["entries"]; self.assertEqual(10,len(again)); ids = [x["id"] for e in again for x in (e,*e["lines"])]; self.assertEqual(len(ids),len(set(ids)),"It adds, and no ID twice")
        self.assertIn("Nothing was brought in",self.bring("Just words",422)["detail"])
    def test_nothing_of_an_odd_resume_is_dropped(self):
        """RECORD-2."""
        text = "EXPERIENCE\nAnalyst | Acme | 2020 - 2021\n● Sorted mail\n•\nClerk | Beta | 2018 - 2019\nFiled\n\nGamma\nPacker\n06/2020 to 08/2022\n• "+"word "*200+"ending\n\nDelta 2018 - 2020\nHelper 2017\n\nINTERESTS\nKites\n"
        e,left = job_record.parsed(text); said = json.dumps([e,left])
        for word in ("Analyst","Acme","Sorted","Clerk","Beta","Filed","Gamma","Packer","06/2020","08/2022","ending","2017","Kites"): self.assertIn(word,said,word)
        self.assertEqual([("Analyst","Acme"),("Clerk","Beta")],[(x["title"],x["org"]) for x in e[:2]]); self.assertEqual(["Sorted mail"],[l["text"] for l in e[0]["lines"]]); self.assertIn("Kites",left); self.assertNotIn("Kites",json.dumps(e))
        self.assertEqual("06/2020 to 08/2022",next(x for x in e if x["org"]=="Gamma")["dates"])
        tabbed = job_record.parsed("EXPERIENCE\nAcme Corp\tSpringfield\t2020 - 2021\nAnalyst\n• Sorted mail\n")[0][0]
        self.assertEqual(("Analyst","Acme Corp","Springfield"),(tabbed["title"],tabbed["org"],tabbed["place"]))
    def test_what_was_left_over_stays(self):
        """RECORD-2."""
        self.bring(); self.checked(); self.assertEqual(["Robin Sample","Springfield"],self.record()["left"],"A tick or a change keeps the list")
        self.bring(); self.assertEqual(4,len(self.record()["left"]),"A second import adds to it")
        self.said("job-search/record",200,revision=self.record()["revision"],entries=json.dumps(dict(entries=self.record()["entries"])),seen=True); self.assertEqual([],self.record()["left"])
    def test_saving(self):
        """RECORD-1."""
        entry = dict(kind="work",title="Clerk",org="Shop",lines=[dict(text="Sold plants",checked=True)],checked=True); self.save([entry]); r = self.record(); self.assertEqual("L2",r["entries"][0]["lines"][0]["id"])
        self.assertIn("elsewhere",self.save(r["entries"],409,revision=0)["detail"]); self.assertIn("password",self.save([dict(entry,lines=[dict(text="password: hunter22x")])],422)["detail"])
        self.assertIn("not its own",self.save([dict(entry,id="E99")],422)["detail"]); self.assertEqual(r,self.record())
        with job_record.store(False) as c:
            for table in ("request_log","audit"): self.assertNotIn("Sold plants",json.dumps([list(x) for x in c.execute(f"SELECT * FROM {table}")]))
        self.save([]); self.save([entry]); self.assertEqual("L4",self.record()["entries"][0]["lines"][0]["id"],"An ID is not used again")
        self.scoped("w","worker"); self.get("w","job-search/record",403)
    def test_versions_and_files(self):
        """RECORD-3, 4 and 5."""
        self.me(); self.bring(); v = self.version()["id"]
        self.assertIn("Nothing in this version is checked",self.raw(v,None,409)["detail"])
        e = self.checked(); e[0]["lines"][1]["checked"] = False; e[1]["checked"] = False; self.save(e)
        shown = self.record()["versions"][0]; self.assertTrue(shown["changed"]); self.assertEqual(2,len(shown["left_out"]))
        pdf,word = self.words(self.raw(v,None,200))
        for text in (pdf,word):
            for there in ("Robin Sample","robin@example.com","Operations Analyst, Northwind Health","Mar 2024 - Oct 2025","Reconciled 400 claim payments a week","Technologies: Oracle; QuickBooks Desktop","GPA: 3.5/4.0"): self.assertIn(there,text)
            for gone in ("Wrote the test cases","Inventory Clerk","Counted stock"): self.assertNotIn(gone,text)
        order = [e[2]["id"],e[0]["lines"][0]["id"],e[0]["id"]]; self.version(picked=order,id=v); self.assertFalse(self.record()["versions"][0]["changed"])
        got = self.get("owner","job-search/record/versions/"+v); self.assertEqual(1,got["pages"]); self.assertNotIn("Technologies",got["text"])
        e = self.record()["entries"]; e[0]["lines"][0]["text"] = "Reconciled 500 claim payments a week"; self.save(e)
        self.assertTrue(self.record()["versions"][0]["changed"]); self.assertIn("500",self.get("owner","job-search/record/versions/"+v)["text"],"A version holds no text of its own")
        self.assertIn("one name",self.version("general",code=422)["detail"])
        e[0]["lines"][0]["text"] = "Moved → on"; self.save(e); self.assertIn("U+2192",self.raw(v,None,422)["detail"])
        self.ok("owner","job-search/record/versions/remove",revision=self.record()["revision"],id=v); self.assertEqual([],self.record()["versions"])
    def test_kept_with_an_application(self):
        """RECORD-6."""
        self.me(); self.bring(); self.checked(); v = self.version()["id"]
        self.send(dict(postings=many(1,2,3,description="Claim payments and test cases"))); self.finish()
        made = self.raw(v,id(1),200); e = self.record()["entries"]; e[0]["lines"][0]["text"] = "Changed later"; self.save(e)
        page = self.get("owner","job-search/apply/postings/"+id(1)); self.assertEqual((["General"],None),([x["name"] for x in page["versions"]],page["sent"]))
        self.decide(1,status="applied",resume_variant="General"); page = self.get("owner","job-search/apply/postings/"+id(1))
        self.assertEqual(("General",True,True),(page["sent"]["version"],page["sent"]["downloaded"],page["sent"]["files"]))
        kept = self.get("owner","job-search/record/sent/"+id(1)); self.assertEqual((made["pdf"],made["docx"]),(kept["pdf"],kept["docx"]),"The files that were downloaded")
        self.assertNotIn("Changed later",self.words(kept)[0])
        self.decide(2,status="applied",resume_variant="General"); self.assertFalse(self.get("owner","job-search/apply/postings/"+id(2))["sent"]["downloaded"]); self.assertIn("Changed later",self.words(self.get("owner","job-search/record/sent/"+id(2)))[0])
        self.decide(3,status="applied",resume_variant="Another"); self.assertFalse(self.get("owner","job-search/apply/postings/"+id(3))["sent"]["files"]); self.get("owner","job-search/record/sent/"+id(3),404)
        with job_record.store(False) as c: data = json.loads(c.execute("SELECT data FROM job_sent WHERE id=?",(id(1),)).fetchone()[0])
        self.assertTrue({"score","verdict","first_seen","record"}<=set(data))
        self.undo(1); self.assertIsNone(self.get("owner","job-search/apply/postings/"+id(1))["sent"]); self.get("owner","job-search/record/sent/"+id(1),404)
        self.decide(1,status="applied",resume_variant="General"); again = self.get("owner","job-search/record/sent/"+id(1)); self.assertEqual(made["pdf"],again["pdf"],"The files that were sent come back after an Undo")
    def test_a_renamed_or_removed_version(self):
        """RECORD-6."""
        self.me(); self.bring(); self.checked(); v = self.version()["id"]; self.send(dict(postings=many(1,2))); self.finish()
        first,second = self.raw(v,id(1),200),self.raw(v,id(2),200); self.version("Renamed",id=v); self.decide(1,status="applied",resume_variant="Renamed"); self.assertEqual(first["pdf"],self.get("owner","job-search/record/sent/"+id(1))["pdf"])
        self.ok("owner","job-search/record/versions/remove",revision=self.record()["revision"],id=v); self.decide(2,status="applied",resume_variant="General"); self.assertEqual(second["pdf"],self.get("owner","job-search/record/sent/"+id(2))["pdf"])
    def test_a_pasted_control_character_in_the_name_still_makes_files(self):
        self.me(); self.bring(); self.checked(); v = self.version()["id"]
        with patch.object(job_record.job_me,"me",lambda c,real=job_record.job_me.me:dict(real(c),name="Robin\x07 Example",contact=["robin\x00@example.com","\x01"])):
            self.assertTrue(self.raw(v,None,200)["docx"])
    def test_only_the_right_files_are_kept(self):
        """RECORD-6."""
        self.me(); self.bring(); self.checked(); v = self.version()["id"]; self.send(dict(postings=many(1,2))); self.finish()
        old = self.raw(v,id(1),200); self.version("Old",id=v); new = self.version()["id"]; e = self.record()["entries"]; e[0]["lines"][0]["text"] = "Newer words"; self.save(e)
        latest = self.raw(new,id(1),200); self.decide(1,status="applied",resume_variant="General"); kept = self.get("owner","job-search/record/sent/"+id(1))["pdf"]
        self.assertEqual(latest["pdf"],kept,"The version's own files, not those of one that had its name"); self.assertNotEqual(old["pdf"],kept)
        self.decide(2,status="applied",resume_variant="General"); self.undo(2); e[0]["lines"][0]["text"] = "Words of the second day"; self.save(e)
        self.decide(2,status="applied",resume_variant="General"); self.assertIn("Words of the second day",self.words(self.get("owner","job-search/record/sent/"+id(2)))[0],"Nothing was downloaded, so the files are of the day it was marked")
    def test_job_search_alone(self):
        """RECORD-7."""
        self.me(); self.bring(); self.checked(); v = self.version()["id"]; self.send(dict(postings=many(1))); self.finish(); self.decide(1,status="applied",resume_variant="General")
        kept = self.sql("SELECT * FROM job_sent"); old = self.path+".old"; shutil.copy(self.path,old); self.save([]); self.sql("DELETE FROM job_sent")
        recovery.one(self.path,old,"job-search",self.path+".new"); self.path += ".new"
        self.assertEqual(kept,self.sql("SELECT * FROM job_sent")); self.assertIn("Northwind",self.sql("SELECT data FROM job_master")[0][0])
if __name__=="__main__": unittest.main()
