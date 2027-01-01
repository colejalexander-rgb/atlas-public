"""LINE-04: what the sending program does with a change and with GitHub. GitHub is made up here and nothing leaves this computer."""
import base64, hashlib, http.server, io, itertools, json, re, shutil, subprocess, sys, tempfile, threading, unittest, urllib.parse
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock
import deliver, reading
from deliver import MAIN, TO, Trouble, Unfit, named

KEY = "github_pat_"+"Ab1"*20
class Hub:
    """GitHub as far as the program sees it. fails: how many requests go well before the answer of the next one is lost, once."""
    def __init__(self,files,**more):
        self.blobs,self.trees,self.commits,self.refs,self.pulls,self.asked,self.keys = {},{},{},{},[],[],set(); self.fails = None; self.private,self.no,self.bad,self.redirect = [],set(),set(),None; self.__dict__.update(more)
        self.refs[MAIN] = self.commit(self.tree({p:(m,self.blob(d)) for p,(m,d) in files.items()}),[],"first")
        hub = self
        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self,*a): pass
            def do_GET(self): self.one(None)
            def do_POST(self): self.one(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            def one(self,body):
                hub.keys.add(self.headers["Authorization"]); hub.asked.append((self.command,self.path,body)); code,said = hub.answer(self.path,body)
                if hub.fails is not None:
                    hub.fails -= 1
                    if hub.fails<0: hub.fails = None; self.close_connection = True; return      # done, and nobody is told
                data = json.dumps(said).encode(); self.send_response(code); self.send_header("Content-Length",str(len(data))); self.send_header("github-authentication-token-expiration","2027-12-30 00:00:00 UTC")
                if code==302: self.send_header("Location",hub.redirect)
                self.end_headers(); self.wfile.write(data)
        self.s = http.server.ThreadingHTTPServer(("127.0.0.1",0),H); threading.Thread(target=self.s.serve_forever,args=(.01,),daemon=True).start(); self.url = f"http://127.0.0.1:{self.s.server_port}"
    def stop(self): self.s.shutdown(); self.s.server_close()
    def blob(self,d): n = named(d); self.blobs[n] = d; return n
    def keep(self,what,x): n = hashlib.sha1(json.dumps(x,sort_keys=True).encode()).hexdigest(); what[n] = x; return n
    def tree(self,files): return self.keep(self.trees,{p:list(x) for p,x in files.items()})
    def commit(self,tree,parents,message,**who): return self.keep(self.commits,dict(tree=tree,parents=parents,message=message,**who))
    def files(self,ref): return {p:(m,self.blobs[n]) for p,(m,n) in self.trees[self.commits[self.refs[ref]]["tree"]].items()}
    def answer(self,path,b):
        path,_,q = path.partition("?"); q = dict(urllib.parse.parse_qsl(q))
        if path=="/user/repos": return 200,self.private
        if not path.startswith("/repos/"+TO): return 404,{}
        at = path[len("/repos/"+TO):].strip("/")
        if self.redirect: return 302,{}
        if b is not None and at in self.no: return 403,{}
        if b is not None and at in self.bad: return 422,{}
        if b is None:
            if at=="": return 200,dict(full_name=TO,default_branch=MAIN)
            if at=="pulls": return 200,[p for p in self.pulls if q["head"]==TO.split("/")[0]+":"+p["head"]]
            kind,_,n = at.removeprefix("git/").partition("/")
            if kind=="ref": n = n.removeprefix("heads/"); return (200,dict(object=dict(sha=self.refs[n]))) if n in self.refs else (404,{})
            if kind=="commits": c = self.commits[n]; return 200,dict(tree=dict(sha=c["tree"]),message=c["message"],parents=c["parents"])
            if kind=="trees": return 200,dict(truncated=False,tree=[dict(path=p,mode=m,sha=s,type="blob") for p,(m,s) in self.trees[n].items()])
            if kind=="blobs": return 200,dict(content=base64.encodebytes(self.blobs[n]).decode())
        elif at=="git/blobs": return 201,dict(sha=self.blob(b["content"].encode()))
        elif at=="git/trees":
            t = {p:tuple(x) for p,x in self.trees[b["base_tree"]].items()}
            for e in b["tree"]:
                if e.get("sha"): assert e["sha"] in self.blobs; t[e["path"]] = (e["mode"],e["sha"])
                elif "content" in e: assert e["content"]; t[e["path"]] = (e["mode"],self.blob(e["content"].encode()))
                else: assert e["sha"] is None; del t[e["path"]]
            return 201,dict(sha=self.tree(t))
        elif at=="git/commits": return 201,dict(sha=self.commit(b["tree"],b["parents"],b["message"],author=b["author"],committer=b["committer"]))
        elif at=="git/refs":
            n = b["ref"].removeprefix("refs/heads/")
            if n in self.refs: return 422,{}
            self.refs[n] = b["sha"]; return 201,{}
        elif at=="pulls":
            if b["head"] not in self.refs or any(p["head"]==b["head"] for p in self.pulls): return 422,{}
            self.pulls.append(dict(b,number=100+len(self.pulls))); return 201,dict(number=self.pulls[-1]["number"])
        return 404,{}
class Side:
    """Atlas, as far as the program sees it."""
    def __init__(self,job): self.deaf = False; self.job,self.ended,self.told,self.calls,self.until = job,[],[],0,None
    def next(self,trouble=None): self.calls += 1; self.told.append(trouble); on = not self.ended and (self.until is None or self.calls<=self.until); return dict(on=on,delivery=self.job if on else None)
    def done(self,job,**said):
        if self.deaf: return dict(refused=403)
        self.ended.append(said); return {}
OLD = "".join(f"line {n}\n" for n in range(1,21)).encode()
FILES = {"a.py":("100644",OLD),"b/run.sh":("100755",b"#!/bin/sh\necho a\n"),"gone.txt":("100644",b"bye\n"),"end.txt":("100644",b"no end"),"link":("120000",b"a.py")}
def diff(at,old,new,a,b,mode="100644"):
    """A change of one part, as Git shows it."""
    return f"diff --git a/{at} b/{at}\nindex {named(old)}..{named(new)} {mode}\n--- a/{at}\n+++ b/{at}\n"+a+b
NEW = OLD.replace(b"line 10\n",b"line ten\nand more\n")
CHANGE = diff("a.py",OLD,NEW,"@@ -7,7 +7,8 @@ line 6\n line 7\n line 8\n line 9\n-line 10\n+line ten\n+and more\n line 11\n line 12\n line 13\n","")
def job(*diffs,**more): return {**dict(task="ticket-7",number=2,digest="d"*64,title="Show the age",body="Said\n\nTask: ticket-7",at=1798459200,branch="agents/ticket-7-2-dddddddd",parts=[dict(task=f"t{n}",diff=d,author="Claude <noreply@anthropic.com>",text=f"Part {n}\n\nAI-Provider: Anthropic\n") for n,d in enumerate(diffs)]),**more}

@unittest.skipIf(not shutil.which("git"),"needs git")
class Exact(unittest.TestCase):
    """PULL-3, with changes that Git itself wrote."""
    def change(self,before,after):
        import isolated
        with tempfile.TemporaryDirectory() as d:
            g = lambda *a:isolated.git(d,*a); g("init","-q")
            def lay(files):
                for x in Path(d).iterdir():
                    if x.name!=".git": shutil.rmtree(x) if x.is_dir() and not x.is_symlink() else x.unlink()
                for p,(m,data) in files.items(): (Path(d)/p).parent.mkdir(parents=True,exist_ok=True); (Path(d)/p).write_bytes(data); (Path(d)/p).chmod(int(m[-3:],8))
                g("add","-A"); g("commit","-q","--allow-empty","-m","x"); return g("rev-parse","HEAD").strip()
            return isolated.shown(d,lay(before),lay(after))
    def put(self,files,change):
        now = {p:(m,named(d)) for p,(m,d) in files.items()}; held = {named(d):d for _,d in files.values()}; out,moved = deliver.apply(now,held.__getitem__,change); files = dict(files)
        for p,x in out.items(): files.pop(p,None) if x is None else files.__setitem__(p,x)
        return files,moved
    BEFORE = {p:x for p,x in FILES.items() if p!="link"}
    def test_every_kind_of_change(self):
        big = b"".join(b"row %d\n"%n for n in range(400)); start = {**self.BEFORE,"big.txt":("100644",big)}
        cases = dict(edit={"a.py":("100644",NEW)},two={"big.txt":("100644",big.replace(b"row 5\n",b"").replace(b"row 300\n",b"row 300\nx\ny\n"))},top={"a.py":("100644",b"first\n"+OLD)},end={"a.py":("100644",OLD+b"last")},made={"new/x.py":("100644",b"x = 1\n")},
            nothing_in_it={"new/__init__.py":("100644",b"")},runs={"a.py":("100755",OLD)},runs_new={"new.sh":("100755",b"#!\n")},no_end={"end.txt":("100644",b"no end\nnow\n")},still_no_end={"end.txt":("100644",b"another end")},emptied={"a.py":("100644",b"")},
            odd={"a.py":("100644",OLD+b"--- a/x\n+++ b/y\n@@ -1 +1 @@\n\r\x0b\x0c tail\r\n\xe2\x80\xa8\xc3\xa9\n")},space={"a b/c d.txt":("100644",b"x\n")},both={"a.py":("100755",NEW),"b/run.sh":("100644",b"#!/bin/sh\necho b\n")})
        for name,more in cases.items():
            with self.subTest(name): after = {**start,**more}; self.assertEqual((after,False),self.put(start,self.change(start,after)))
        after = {p:x for p,x in start.items() if p not in ("gone.txt","big.txt")}|{"moved.txt":("100644",big+b"more\n")}
        said = self.change(start,after); self.assertIn("rename from big.txt",said); self.assertEqual((after,False),self.put(start,said))
        after = {p:x for p,x in start.items() if p!="big.txt"}|{"moved.txt":("100644",big)}; self.assertEqual((after,False),self.put(start,self.change(start,after)))
        after = {p:x for p,x in start.items() if p!="big.txt"}; self.assertEqual((after,False),self.put(start,self.change(start,after)))
    def test_a_second_time_changes_nothing(self):
        after = {**self.BEFORE,"a.py":("100644",NEW),"n":("100644",b"n\n")}; del after["gone.txt"]; self.assertEqual((after,False),self.put(after,self.change(self.BEFORE,after)))
    def test_a_newer_main(self):
        after = {**self.BEFORE,"a.py":("100644",NEW)}; said = self.change(self.BEFORE,after); late = lambda data:{**self.BEFORE,"a.py":("100644",data)}
        self.assertEqual((late(b"zero\n"+NEW),True),self.put(late(b"zero\n"+OLD),said))
        for name,data in (("the lines are gone",OLD.replace(b"line 9\n",b"nine\n")),("they are there twice",OLD+OLD),("the file is gone",None)):
            with self.subTest(name), self.assertRaisesRegex(Unfit,"no longer fits"): self.put(late(data) if data else {p:x for p,x in self.BEFORE.items() if p!="a.py"},said)
        gone = self.change(self.BEFORE,{p:x for p,x in self.BEFORE.items() if p!="gone.txt"})
        with self.assertRaisesRegex(Unfit,"no longer fits"): self.put({**self.BEFORE,"gone.txt":("100644",b"new words\n")},gone)
        new = self.change(self.BEFORE,{**self.BEFORE,"n":("100644",b"n\n")})
        with self.assertRaisesRegex(Unfit,"no longer fits"): self.put({**self.BEFORE,"n":("100644",b"other\n")},new)
class Never(unittest.TestCase):
    def test_what_is_not_sent(self):
        one = lambda at,mode="100644":f"diff --git a/{at} b/{at}\nnew file mode {mode}\nindex {'0'*40}..{named(b'x'+bytes([10]))}\n--- /dev/null\n+++ b/{at}\n@@ -0,0 +1 @@\n+x\n"
        two = one("x").replace("@@ -0,0 +1 @@","@@ -0,0 +1,2 @@"); self.assertEqual({"x":("100644",b"x\n")},deliver.apply({},None,one("x"))[0]); self.assertEqual({"ok.py":("100644",b"x\n")},deliver.apply({},None,one("ok.py"))[0])
        for bad in (one("../x"),one("a/../x"),one("/x"),one(".git/config"),one("a/.GIT/x"),one("a\\b"),one("a//b"),one("x\x01"),one("é"),one(".github/workflows/x.yml"),one(".GitHub/x"),one("x","120000"),one("x","160000"),one("x","100666"),
                one("x").replace("+++ b/x","+++ b/y"),one("x")+"+more\n",one("x")[:-3],one("x").replace("+x","\\ No newline"),one("x").replace("@@ -0,0 +1 @@","@@ -0,0 +1,5 @@"),"nothing\n","","diff --git a/x b/x\nindex "+"1"*40+".."+"2"*40+" 100644\nBinary files a/x and b/x differ\n",
                f"diff --git a/x b/x\nsimilarity index 100%\nrename from x\nrename to .github/x\n","diff --git a/x b/y\nsimilarity index 100%\nrename from x\nrename to z\n",one("x").replace("+x","+z"),two+"\\ No newline at end of file\n"+"+b\n",two+"\\ No newline at end of file\n"*2,two+"\\ odd\n+b\n"):
            with self.subTest(bad): self.assertRaises(Unfit,deliver.apply,{"x":("100644","1"*40)} if "rename" in bad or "Binary" in bad else {},lambda n:b"",bad) if bad else self.assertEqual([],deliver.parse(bad))

class Reserved(unittest.TestCase):
    """SAFE-06, HARD-5. What an assistant or an editor reads by itself is the owner's to change."""
    THEIRS = (".claude/settings.json",".mcp.json","mcp.json",".vscode/tasks.json",".cursorrules","docs/.claude/x.md","CLAUDE.md","docs/CLAUDE.md","sub/CLAUDE.local.md","sub/AGENTS.md",
        "sub/AGENTS.override.md","codex.md","a/b/GEMINI.md","x/SKILL.md","copilot-instructions.md","sub/claude.md",".env","sub/.envrc")
    PLAIN = ("docs/notes.md","docs/human/agents-guide.md","docs/ai/specs/AGENT-01.md","atlas/agents.py","atlas/compose.agents.yaml","claude_notes.py",".gitignore","sub/.gitattributes",".gitmodules",".dockerignore","a/.gitkeep")
    def test_which_names(self):
        self.assertEqual(([p for p in self.THEIRS if not deliver.steering(p)],[p for p in self.PLAIN if deliver.steering(p)]),([],[]))
        self.assertTrue(all(reading.steers(p) for p in self.THEIRS if p!="mcp.json"))      # a reader of a change gets these set apart too
    def test_new_changed_and_renamed_ones_are_not_sent(self):
        head = lambda a,b:f"diff --git a/{a} b/{b}\n"
        for at in self.THEIRS:
            for diff in (head(at,at)+f"new file mode 100644\nindex {'0'*40}..{'1'*40}\n",head(at,at)+f"index {'1'*40}..{'2'*40} 100644\n",head(at,at)+f"deleted file mode 100644\nindex {'1'*40}..{'0'*40}\n",
                    head("a.md",at)+f"similarity index 100%\nrename from a.md\nrename to {at}\n"):
                with self.subTest(at=at,diff=diff), self.assertRaisesRegex(deliver.Unfit,"never sent by itself"): deliver.parse(diff)
        for at in self.PLAIN: self.assertEqual(deliver.parse(head(at,at)+f"new file mode 100644\nindex {'0'*40}..{'1'*40}\n")[0]["new"],at)

class Sending(unittest.TestCase):
    def hub(self,files=FILES,**more): h = Hub(files,**more); self.addCleanup(h.stop); return h
    def turn(self,h,side,trouble=None):
        out = io.StringIO()
        with redirect_stdout(out): r = deliver.turn(trouble,atlas=side,hub=deliver.GitHub(KEY,h.url))
        self.assertNotIn(KEY[11:],out.getvalue()); self.assertNotIn(KEY[11:],json.dumps([side.ended,side.told])); return r
    def test_one_pull_request(self):
        h = self.hub(); main = h.refs[MAIN]; second = f"diff --git a/n.txt b/n.txt\nnew file mode 100644\nindex {'0'*40}..{named(b'n'+bytes([10]))}\n--- /dev/null\n+++ b/n.txt\n@@ -0,0 +1 @@\n+n\n"; s = Side(job(second,CHANGE))
        self.assertEqual((None,0),self.turn(h,s)); self.assertEqual([dict(state="opened",pull=100)],s.ended); self.assertEqual({**FILES,"a.py":("100644",NEW),"n.txt":("100644",b"n\n")},h.files("agents/ticket-7-2-dddddddd")); self.assertEqual(main,h.refs[MAIN])
        p, = h.pulls; self.assertEqual(("Show the age",MAIN,"Said\n\nTask: ticket-7\n\nAtlas-Change: "+"d"*64),(p["title"],p["base"],p["body"]))
        top = h.commits[h.refs["agents/ticket-7-2-dddddddd"]]; first = h.commits[top["parents"][0]]; self.assertEqual([main],first["parents"]); self.assertIn("Part 0",first["message"]); self.assertIn("Part 1",top["message"])
        for c in (top,first): self.assertEqual(("Claude","noreply@anthropic.com"),(c["author"]["name"],c["committer"]["email"]))
        self.assertEqual((None,deliver.EVERY),self.turn(h,s)); self.assertEqual(1,len(h.pulls)); self.assertEqual({"Bearer "+KEY},h.keys)
    def test_a_lost_answer_after_any_request(self):
        """The program goes on from whatever is there. main moves on in between, which changes nothing for a branch that was made."""
        whole = self.hub(); self.turn(whole,Side(job(CHANGE))); number = len(whole.asked); self.assertGreater(number,8)
        for n,moves in itertools.product(range(number),(False,True)):
            with self.subTest(n=n,moves=moves):
                h = self.hub(fails=n); s = Side(job(CHANGE)); self.assertEqual(("unreachable",deliver.AGAIN),self.turn(h,s)); self.assertEqual("unreachable",s.told[-1])
                if moves: h.refs[MAIN] = h.commit(h.tree({**{p:tuple(x) for p,x in h.trees[h.commits[h.refs[MAIN]]["tree"]].items()},"other":("100644",h.blob(b"o"))}),[h.refs[MAIN]],"x")
                self.turn(h,s,"unreachable"); self.assertEqual([dict(state="opened",pull=100)],s.ended); self.assertEqual(1,len(h.pulls)); self.assertEqual({MAIN,"agents/ticket-7-2-dddddddd"},set(h.refs)); self.assertEqual(NEW,h.files("agents/ticket-7-2-dddddddd")["a.py"][1])
    def test_all_it_ever_writes(self):
        h = self.hub(); self.turn(h,Side(job(CHANGE))); wrote = [(p,b) for m,p,b in h.asked if m!="GET"]; self.assertEqual({"git/trees","git/commits","git/refs","pulls"},{p.split(TO+"/")[1] for p,_ in wrote})
        self.assertEqual({"POST"},{m for m,_,b in h.asked if b is not None}); self.assertEqual({"ref":"refs/heads/agents/ticket-7-2-dddddddd"},{k:v for p,b in wrote if p.endswith("refs") for k,v in b.items() if k=="ref"})
        g = deliver.GitHub(KEY,h.url); n = len(h.asked)
        for what,body in (("pulls/1/merge",{}),("merges",{}),("git/refs/heads/main",dict(sha="x")),("git/refs",dict(ref="refs/heads/main")),("git/refs",dict(ref="refs/tags/agents/x")),("git/refs",{}),("contents/x",{})): self.assertRaises(ValueError,g.go,what,body)
        self.assertEqual(n,len(h.asked))
    def test_a_branch_of_somebody_else(self):
        h = self.hub(); other = h.commit(h.commits[h.refs[MAIN]]["tree"],[h.refs[MAIN]],"mine")
        for name,tip in (("other work",other),("words that claim to be its own",h.commit(h.commits[h.refs[MAIN]]["tree"],[h.refs[MAIN]],f"x\n\nAtlas-Base: {h.refs[MAIN]}\n"))):
            with self.subTest(name): h.refs["agents/ticket-7-2-dddddddd"] = tip; s = Side(job(CHANGE)); self.turn(h,s); self.assertEqual("stopped",s.ended[0]["state"]); self.assertIn("with other work",s.ended[0]["why"]); self.assertEqual((tip,[]),(h.refs["agents/ticket-7-2-dddddddd"],h.pulls))
    def test_main_moved_on(self):
        for name,files,state in (("beside it",{**FILES,"a.py":("100644",b"zero\n"+OLD)},"opened"),("it is there",{**FILES,"a.py":("100644",NEW)},"there"),("across it",{**FILES,"a.py":("100644",b"other\n")},"stopped")):
            with self.subTest(name):
                h = self.hub(files); s = Side(job(CHANGE)); self.turn(h,s); self.assertEqual(state,s.ended[0]["state"]); self.assertEqual(state=="opened",bool(h.pulls)); self.assertEqual(state=="opened",len(h.refs)==2)
                if h.pulls: self.assertIn("look at it once more",h.pulls[0]["body"])
    def test_a_stop_before_the_branch(self):
        h = self.hub(); s = Side(job(CHANGE)); s.until = 1; self.assertEqual((None,deliver.EVERY),self.turn(h,s)); self.assertEqual(([],[MAIN],[]),(s.ended,list(h.refs),h.pulls))
    def test_trouble_is_named_and_not_told(self):
        for no,want in (("git/trees","right"),("git/refs","right"),("pulls","right")):
            with self.subTest(no): s = Side(job(CHANGE)); self.assertEqual((want,deliver.AGAIN),self.turn(self.hub(no={no}),s)); self.assertEqual([],s.ended)
    def test_a_picture_that_only_moves_and_an_empty_file(self):
        """The tree names what GitHub has already, so nothing that is no text has to be sent."""
        png = b"\x89PNG\xff\x00"; h = self.hub({**FILES,"p.png":("100644",png)}); s = Side(job("diff --git a/p.png b/q.png\nsimilarity index 100%\nrename from p.png\nrename to q.png\ndiff --git a/a.py b/a.py\nold mode 100644\nnew mode 100755\n"+f"diff --git a/e b/e\nnew file mode 100644\nindex {'0'*40}..{named(b'')}\n"))
        self.turn(h,s); self.assertEqual("opened",s.ended[0]["state"]); now = h.files("agents/ticket-7-2-dddddddd"); self.assertEqual((("100644",png),("100755",OLD),("100644",b""),False),(now["q.png"],now["a.py"],now["e"],"p.png" in now))
    def test_what_github_refuses_does_not_hold_up_the_next(self):
        for bad in ("git/trees","git/commits","git/refs","pulls"):
            with self.subTest(bad): s = Side(job(CHANGE)); self.assertEqual((None,0),self.turn(self.hub(bad={bad}),s)); self.assertIn("GitHub refused",s.ended[0]["why"])
        s = Side(job(CHANGE)); self.turn(self.hub(),s)
        with mock.patch.object(deliver,"made",side_effect=KeyError("Zebracorp")): s = Side(job(CHANGE)); self.assertEqual((None,0),self.turn(self.hub(),s)); self.assertEqual("stopped",s.ended[0]["state"]); self.assertNotIn("Zebra",s.ended[0]["why"])
    def test_a_pull_request_of_other_work(self):
        h = self.hub(); h.pulls.append(dict(head="agents/ticket-7-2-dddddddd",number=55,body="mine")); s = Side(job(CHANGE)); self.turn(h,s); self.assertEqual("stopped",s.ended[0]["state"]); self.assertIn("55",s.ended[0]["why"]); self.assertEqual([MAIN],list(h.refs))
    def test_atlas_is_told_later(self):
        """Work was stopped the moment the pull request was opened."""
        h = self.hub(); s = Side(job(CHANGE)); s.deaf = True; self.turn(h,s); self.assertEqual((1,[]),(len(h.pulls),s.ended)); s.deaf = False; s.until = 0; self.turn(h,s); self.assertEqual([dict(state="opened",pull=100)],s.ended); self.assertEqual([],deliver.LEFT)
    def test_no_redirect(self):
        there = self.hub(); h = self.hub(redirect=there.url+"/"); s = Side(job(CHANGE)); self.assertEqual("repository",self.turn(h,s)[0]); self.assertEqual([],there.asked)
    def test_without_a_key(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(deliver,"KEYS",Path(d)): s = Side(job(CHANGE)); self.assertEqual(("key",deliver.AGAIN),deliver.turn(None,atlas=s)); self.assertEqual((["key"],[]),(s.told,s.ended))
    def test_the_key(self):
        h = self.hub(); self.assertIn("2027-12-30",deliver.tried(KEY,h.url)); self.assertEqual(([],[MAIN]),(h.pulls,list(h.refs)))
        for key in ("ghp_"+"a"*36,"","github_pat_x",KEY+"\n"): self.assertRaisesRegex(Unfit,"fine-grained",deliver.tried,key,h.url)
        for more,why in ((dict(private=[{}]),"private repository"),(dict(no={"git/blobs"}),"Contents"),(dict(no={"pulls"}),"Pull requests"),(dict(redirect="http://127.0.0.1:1/"),"does not reach")): self.assertRaisesRegex(Unfit,why,deliver.tried,KEY,self.hub(**more).url)
        with tempfile.TemporaryDirectory() as d, mock.patch.object(deliver,"KEYS",Path(d)), mock.patch.object(deliver.getpass,"getpass",side_effect=["no",KEY]), mock.patch.object(deliver.os,"chown"), redirect_stdout(io.StringIO()) as out:
            deliver.take(api=h.url); self.assertEqual(KEY,(Path(d)/"github").read_text()); self.assertNotIn(KEY,out.getvalue()); self.assertIn("2027-12-30",out.getvalue())
            if sys.platform!="win32": self.assertEqual(0o600,(Path(d)/"github").stat().st_mode&0o777)

if __name__=="__main__": unittest.main()
