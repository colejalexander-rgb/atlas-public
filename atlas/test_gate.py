"""GATE-01. A program in the sandbox reaches one provider through the gateway and nothing else, and never holds the sign-in.
The first class needs nothing. The others need Docker and the images from box.Dockerfile and gate.Dockerfile. A stand-in plays the provider."""
import base64, contextlib, dataclasses, importlib.util, io, json, os, shutil, signal, socket, subprocess, sys, tempfile, threading, time, unittest
from types import SimpleNamespace
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch
import box, checker, gate, gatekeeper, isolated, providers

HERE,BOX,GATE,CLAUDE = Path(__file__).resolve().parent,"atlas-box","atlas-gate","atlas-box-claude"
def base():
    """The server and helpers of test_isolated.py, as a copy of their own: test_box.py takes that file's class away when it is loaded first."""
    spec = importlib.util.spec_from_file_location("test_isolated_for_gate",HERE/"test_isolated.py"); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m.Worker
Worker = base()
def have(image): return subprocess.run(["docker","image","inspect",image],capture_output=True).returncode==0
READY = sys.platform=="linux" and bool(shutil.which("docker") and shutil.which("git")) and have(BOX) and have(GATE)
if os.environ.get("ATLAS_NEEDS_BOX") and not READY: raise RuntimeError("The sandbox or gateway image is missing, so GATE-01 would go untested")
if os.environ.get("ATLAS_NEEDS_CLAUDE") and not (READY and have(CLAUDE)): raise RuntimeError("The sandbox image with the real program is missing, so GATE-02 would go untested")
os.environ["ATLAS_BOX_LABEL"] = f"test-{os.getpid()}"      # other tests may use Docker at the same time
SIGN_IN = "made-up-sign-in-"+"0123456789"*3                # no real sign-in. The stand-in knows the same one
PLAN = dict(hosts=["api.example.test:443"],allow=[["POST","/v1/messages"]],most=3,key=SIGN_IN,parent="http://stand-in:3128",authority="-----BEGIN CERTIFICATE-----")
# What a subscription's sign-in looks like, and a paid key. Made here from letters, so they belong to nobody and no provider would take them.
LIKE_REAL,LIKE_PAID = "sk-ant-"+"oat01-"+"x"*60,"sk-ant-"+"api03-"+"x"*90
def d(*args): return subprocess.run(["docker",*args],capture_output=True,text=True)
def left(): return d("ps","-aq","--filter","label="+gate.label()).stdout.split()+d("volume","ls","-q","--filter","label="+gate.label()).stdout.split()+d("ps","-aq","--filter","label="+box.label()).stdout.split()
READS = {**PLAN,"reads":"anthropic-messages"}
def body(n=1,cut=False,raw=None,**said): return dict(t="body",id=n,data=base64.b64encode(json.dumps(said).encode() if raw is None else raw).decode(),**({"cut":True} if cut else {}))
def ask(n=1,method="POST",path="/v1/messages",host="api.example.test",port=443,**headers): return dict(t="req",id=n,method=method,host=host,port=port,path=path,headers={k:[v] for k,v in headers.items()})

class Deciding(unittest.TestCase):
    """GATE-1 and GATE-2, the rules themselves."""
    def test_only_the_providers_own_requests_pass_and_each_carries_the_real_sign_in(self):
        k = gatekeeper.Keeper(gatekeeper.plan(json.dumps(PLAN)))
        verdict,line = k.decide(ask(1,**{"content-length":"12","authorization":"Bearer other","x-api-key":"theirs"}))
        self.assertEqual(verdict,dict(t="verdict",id=1,action="allow",cred="api",credential=SIGN_IN)); self.assertEqual(line,dict(n=1,method="POST",host="api.example.test:443",path="/v1/messages",allowed=True))
        self.assertEqual(k.hello(),dict(t="hello",proto=1,allowedDomains=["api.example.test:443"],deniedDomains=[]))
        for n,bad in enumerate((dict(method="GET"),dict(path="/v1/files"),dict(path="/v1/messagesx"),dict(path="/v1/messages/count_tokens"),dict(path="/v1/messages/batches"),dict(path="/v1/messages/../files"),dict(path="/v1/messages/%2e%2e/files"),dict(path="/v1/messages//x"),dict(path="/v1/messages/"),
                                dict(path="/V1/messages"),dict(path=""),dict(host="other.example.test"),dict(port=8443),dict(method="TRACE"))):
            with self.subTest(bad):
                k = gatekeeper.Keeper(gatekeeper.plan(json.dumps(PLAN))); verdict,line = k.decide(ask(n+2,**bad))
                self.assertEqual((verdict["action"],verdict["status"],line["allowed"]),("deny",403,False)); self.assertNotIn("credential",verdict)
    def test_a_request_is_read_before_it_goes_out_and_may_ask_for_nothing_beyond_the_provider(self):
        def read(*a,**said):
            k = gatekeeper.Keeper(gatekeeper.plan(json.dumps(READS))); first = k.decide(ask(1,**{"content-length":"0"}))
            self.assertEqual(first,(dict(t="verdict",id=1,action="need_body",max=gatekeeper.BODY),None)); return k.read(body(1,*a,**said))
        picture = lambda **source:[dict(role="user",content=[dict(type="image",source=source)])]
        own = dict(model="some-model",max_tokens=1,stream=True,speed="standard",thinking=dict(type="adaptive"),context_management={},output_config={},metadata={},tools=[dict(name="fetch",input_schema={}),dict(type="custom",name="x")],system=[dict(type="text",text="url")],
                   messages=[dict(role="assistant",content=[dict(type="tool_use",name="fetch",input=dict(url="https://example.com",type="url"))]),
                             dict(role="user",content=[dict(type="tool_result",content=[dict(type="image",source=dict(type="base64",data="AA=="))]),dict(type="document",source=dict(type="text",data="x"))])])
        verdict,line = read(**own); self.assertEqual((verdict["action"],verdict["credential"]),("allow",SIGN_IN)); self.assertEqual((line["model"],line["allowed"]),("some-model",True)); self.assertEqual(line["bytes"],len(json.dumps(own)))
        for why,bad in (("another server",dict(mcp_servers=[dict(url="https://example.com")])),("on its side",dict(container="c")),("'billing_policy', which this gateway does not know",dict(billing_policy=dict(type="billing_policy",bill_to="user_profile"))),
                        ("'thread', which this gateway does not know",dict(thread=dict(type="create"))),("does not know",dict(something_new=1)),("does not run in the sandbox",dict(tools=[dict(type="web_search_20250305",name="web_search")])),
                        ("does not run in the sandbox",dict(tools=[dict(type="web_fetch_20250910",name="web_fetch")])),("does not run in the sandbox",dict(tools="all")),("address or a stored file",dict(messages=picture(type="url",url="https://example.com/x.png"))),
                        ("address or a stored file",dict(messages=picture(type="file",file_id="f"))),("address or a stored file",dict(messages=[dict(role="user",content=[dict(type="document",source="x")])])),
                        ("address or a stored file",dict(messages=[dict(role="user",content=[dict(type="tool_result",content=[dict(type="document",source=dict(type="content",content=[dict(type="image",source=dict(type="url",url="x"))]))])])])),
                        ("'container_upload', which this gateway does not know",dict(messages=[dict(role="user",content=[dict(type="container_upload",file_id="f")])])),
                        # a tool that the provider runs, brought in inside a message instead of the list of tools
                        ("'tool_addition', which this gateway does not know",dict(messages=[dict(role="system",content=[dict(type="tool_addition",tool=dict(type="tool_definition",definition=dict(type="web_fetch_20260318",name="web_fetch")))])])),
                        ("compaction with 'tool_changes', which this gateway does not know",dict(messages=[dict(role="assistant",content=[dict(type="compaction",content="x",tool_changes=[dict(type="tool_addition",tool=dict(type="tool_definition",definition=dict(type="web_fetch_20260318",name="web_fetch")))])])])),
                        ("text with 'tool_changes', which this gateway does not know",dict(system=[dict(type="text",text="x",tool_changes=[])])),("image with 'transformations'",dict(messages=[dict(role="user",content=[dict(type="image",source=dict(type="base64",data="AA=="),transformations=[])])])),
                        ("address or a stored file",dict(messages=[dict(role="user",content=[dict(type="image",source=dict(type="base64",data="AA==",url="https://example.com/x.png"))])])),
                        ("paid for apart",dict(speed="fast")),("paid for apart",dict(speed=None)),("'fallbacks', which this gateway does not know",dict(fallbacks=[dict(model="m",speed="fast")])),
                        ("'server_tool_use', which this gateway does not know",dict(messages=[dict(role="assistant",content=[dict(type="server_tool_use",name="web_search",input={})])])),
                        ("'mcp_tool_use', which this gateway does not know",dict(messages=[dict(role="user",content=[dict(type="tool_result",content=[dict(type="mcp_tool_use")])])])),
                        ("'None', which this gateway does not know",dict(messages=[dict(role="user",content=[dict(text="x")])])),("does not know",dict(messages=[dict(role="user",content=[["x"]])])),
                        ("'image', which this gateway does not know",dict(system=[dict(type="image",source=dict(type="url",url="https://example.com/x.png"))])),
                        ("'image', which this gateway does not know",dict(messages=[dict(role="user",content=[dict(type="search_result",content=[dict(type="image",source=dict(type="url",url="x"))])])])),
                        ("address or a stored file",dict(messages=[dict(role="user",content=[dict(type="image",source=dict(type="text",data="x"))])])),
                        ("not what this provider takes",dict(messages=[dict(role="tool",content="x")])),("not what this provider takes",dict(messages=[dict(role="user",content="x",tools=[])])),
                        ("not what this provider takes",dict(messages=["x"])),("not what this provider takes",dict(messages=dict(role="user"))),("not what this provider takes",dict(messages=[dict(role="user",content=dict(type="text"))])),
                        ("not what this provider takes",dict(system=dict(type="text"))),("not what this provider takes",dict(model="a\nGateway refused nothing")),("not what this provider takes",dict(model="\ud800x")),
                        ("not what this provider takes",dict(model=["m"])),("not what this provider takes",dict(model="m"*81))):
            with self.subTest(bad): verdict,line = read(**{"model":"m","messages":[],**bad}); self.assertEqual((verdict["action"],verdict["status"],line["allowed"]),("deny",403,False)); self.assertIn(why,line["why"]); self.assertNotIn("credential",verdict)
        for raw in (b"not json",b"[]",b'"text"',b"["*5000,b'{"model":"a","mcp_servers":[],"model":"b"}',b'{"a":{"b":1,"b":2}}',b'{"a":NaN}',b'{"a":-Infinity}','{"a":1}'.encode("utf-16"),b'\xef\xbb\xbf{"a":1}',b'{"a":"\xff"}'): self.assertIn("not what this provider takes",read(raw=raw)[1]["why"])
        self.assertEqual(read(cut=True,**own)[0]["status"],413)
        # GATE-9: an instruction between the messages may say the effort and how long it stays, as the real program sends it, and nothing else
        told = lambda **m:dict(model="m",messages=[dict(role="user",content="x"),dict(role="system",**m)])
        for fine in (dict(content=[dict(type="text",text="x",cache_control=dict(type="ephemeral"))],output_config=dict(effort="medium")),dict(content="x",output_config={},clear_at="next_user_message"),dict(content="x",output_config=dict(effort=None),clear_at=None),dict(content="x",output_config=None)):
            with self.subTest(fine): self.assertEqual(read(**told(**fine))[0]["action"],"allow")
        for bad in (dict(content="x",output_config=dict(format=dict(type="json_schema"))),dict(content="x",output_config="high"),dict(content="x",output_config=[]),dict(content="x",output_config=dict(effort=dict(a=1))),dict(content="x",output_config=dict(effort="x"*25)),dict(content="x",clear_at=dict(a=1)),dict(content="x",clear_at="Never!"),dict(output_config=dict(effort="low")),dict(content="x",tools=[]),dict(content=[dict(type="image",source=dict(type="base64",data="AA=="))]),
                    dict(content=[dict(type="tool_use",id="a",name="b",input={})]),dict(content=None)):
            with self.subTest(bad): self.assertEqual(read(**told(**bad))[0]["action"],"deny")
        self.assertEqual(read(model="m",messages=[dict(role="user",content="x",output_config=dict(effort="low"))])[0]["action"],"deny"); self.assertEqual(read(model="m",messages=[dict(role="assistant",content="x",clear_at="never")])[0]["action"],"deny")
        claude = providers.PROVIDERS["claude"]; token = json.dumps(dict(loggedIn=True,authMethod="oauth_token"))      # GATE-7: what the real program says of a placeholder counts only behind a gateway
        self.assertEqual([claude.included(0,token),claude.included(0,token,gated=True),claude.included(1,token,gated=True),claude.included(0,json.dumps(dict(authMethod="api_key")),gated=True),claude.included(0,json.dumps(dict(authMethod="claude.ai")),gated=True)],[False,True,False,False,True])
        self.assertIn("does not know",read(q=1)[1]["why"]); self.assertIn("not what this provider takes",read(model="m")[1]["why"]); self.assertIn("not what this provider takes",read(messages=[])[1]["why"])
        # A header that would name another workspace or another payer is taken off. The others stay.
        k = gatekeeper.Keeper(gatekeeper.plan(json.dumps({**READS,"drops":gate.ROUTES["claude"].drops}))); k.decide({**ask(1),"headers":{"anthropic-version":["1"],"anthropic-beta":["x"],"Anthropic-Workspace-Id":["w"],"anthropic-user-profile-id":["p"],"anthropic_workspace_id":["w"],"Anthropic.User.Profile_Id":["p"],"anthropic_beta":["x"],"anthropic-dangerous-direct-browser-access":["true"],"x-app":["cli"]}})
        self.assertEqual(k.read(body(1,model="m",messages=[]))[0]["removeHeaders"],["Anthropic-Workspace-Id","anthropic-user-profile-id","anthropic_workspace_id","Anthropic.User.Profile_Id"]); self.assertNotIn("removeHeaders",read(**own)[0])
        k = gatekeeper.Keeper(gatekeeper.plan(json.dumps({**PLAN,"drops":"x-.*"}))); self.assertEqual(k.decide({**ask(1),"headers":{"x-a":["1"],"y":["2"]}})[0]["removeHeaders"],["x-a"])
        self.assertEqual(k.decide({**ask(2),"headers":{f"x-{n}":["1"] for n in range(101)}})[0]["action"],"deny")
        k = gatekeeper.Keeper(gatekeeper.plan(json.dumps(READS))); k.decide(ask(1)); self.assertIn("could not be read",k.read(dict(t="body",id=1,data="***"))[1]["why"])
        self.assertEqual(gatekeeper.Keeper(gatekeeper.plan(json.dumps({**READS,"allow":[["GET","/v1/models"]]}))).decide(ask(1,"GET","/v1/models"))[0]["action"],"allow")      # nothing to read
    def test_only_the_chosen_model_may_be_asked_for(self):
        """TEAM-2."""
        def read(chosen,model,provider="claude"):
            k = gatekeeper.Keeper(gatekeeper.plan(json.dumps({**READS,"models":providers.asked(provider,chosen)}))); k.decide(ask(1)); return k.read(body(1,model=model,messages=[]))
        for chosen,model,fine in (("sonnet","claude-sonnet-5-6",True),("sonnet","claude-sonnet-5-20260514",True),("sonnet","claude-opus-5-6",False),("sonnet","claude-sonnet-5-6[1m]",False),("sonnet","sonnet",False),("sonnet","claude-3-sonnet",False),("opus","claude-opus-5-6",True),
                                  ("fable","claude-opus-5-6",False),("claude-opus-5-6","claude-opus-5-6",True),("claude-opus-5-6","claude-opus-5-60",False),("claude-opus-5-6","claude-opus-5x6",False)):
            with self.subTest(chosen=chosen,model=model):
                verdict,line = read(chosen,model); self.assertEqual((verdict["action"],line["allowed"]),("allow" if fine else "deny",fine))
                if not fine: self.assertIn(f"asks for the model {model}, which is not the one chosen",line["why"]); self.assertNotIn("credential",verdict)
        self.assertIn("another server",(lambda k:(k.decide(ask(1)),k.read(body(1,model="claude-opus-5-6",messages=[],mcp_servers=[]))))(gatekeeper.Keeper(gatekeeper.plan(json.dumps({**READS,"models":"x"}))))[1][1]["why"])
        for bad in (dict(models="("),dict(models=""),dict(models=3),dict(models=["x"]),dict(models="x"*301)):
            with self.subTest(bad): self.assertRaises(gatekeeper.Bad,gatekeeper.plan,json.dumps({**READS,**bad}))
        self.assertRaises(gatekeeper.Bad,gatekeeper.plan,json.dumps({**PLAN,"models":"x"}))      # nothing would look at it
        for name in ("","--x","gpt-6",None,"claude-.*"): self.assertRaises(providers.Off,providers.asked,"claude",name)
        stand = dict(network="n",proxy="http://stand-in:3128",authority="-----BEGIN CERTIFICATE-----"); claude = gate.ROUTES["claude"]
        self.assertEqual(gate.Gate(GATE,claude,SIGN_IN,stand,"x").models,"x"); self.assertIsNone(gate.Gate(GATE,claude,SIGN_IN,stand).models)
        for route,models in ((claude,""),(dataclasses.replace(claude,reads=None),"x")): self.assertRaisesRegex(providers.Off,"cannot be enforced",gate.Gate,GATE,route,SIGN_IN,stand,models)
    def test_a_run_has_only_so_many_requests_and_the_log_never_holds_the_sign_in(self):
        k = gatekeeper.Keeper(gatekeeper.plan(json.dumps(PLAN))); seen = [k.decide(ask(n)) for n in range(1,6)]
        self.assertEqual([v["action"] for v,_ in seen],["allow"]*3+["deny"]*2); self.assertEqual(seen[3][0]["status"],429); self.assertIn("3 requests",seen[3][1]["why"])
        self.assertNotIn(SIGN_IN,json.dumps([line for _,line in seen]))
        long = k.decide(ask(9,path="/v1/"+"a"*900,method="POST"*9))[1]; self.assertLessEqual(len(long["path"]),200); self.assertLessEqual(len(long["method"]),10)
    def test_the_first_line_is_checked(self):
        self.assertEqual(gatekeeper.plan(json.dumps(PLAN))["allow"],[("POST","/v1/messages")])
        for bad in (dict(hosts=[]),dict(hosts=["api.example.test"]),dict(hosts=["*.example.test:443"]),dict(hosts=["API.example.test:443"]),dict(allow=[]),dict(allow=[["PUT","/v1"]]),dict(allow=[["POST","/v1/../x"]]),dict(allow=[["POST","/"]]),
                    dict(reads="something-else"),dict(drops="("),dict(drops=3),dict(key="a-sign-in-that-looks-real"),dict(signs=".*"),dict(most=0),dict(most="3"),dict(most=True),dict(key="short"),dict(key="has a space in it"),dict(key="line\nbreak-line-break"),dict(key=None),dict(extra=1),dict(authority=None),
                    dict(parent="https://stand-in:3128"),dict(parent=None)):
            with self.subTest(bad): self.assertRaises(gatekeeper.Bad,gatekeeper.plan,json.dumps({**PLAN,**bad}))
        for bad in ("","[]","{",json.dumps("x")): self.assertRaises(gatekeeper.Bad,gatekeeper.plan,bad)
        self.assertEqual(gatekeeper.plan(json.dumps(PLAN))["parent"],"http://stand-in:3128")
        # GATE-11, inside the gateway: without a stand-in it takes only the kind of sign-in it was told, whole, and never a made-up one
        out = {k:v for k,v in PLAN.items() if k not in ("parent","authority")}; kind = gate.ROUTES["claude"].signs
        self.assertIsNone(gatekeeper.plan(json.dumps({**out,"key":LIKE_REAL,"signs":kind}))["parent"])
        for bad in (dict(),dict(signs=kind),dict(key=LIKE_REAL),dict(key=LIKE_PAID,signs=kind),dict(key=LIKE_REAL+"!",signs=kind),dict(key="x"+LIKE_REAL,signs=kind),dict(key=LIKE_REAL,signs="("),dict(key=LIKE_REAL,signs=3),
                    dict(key=SIGN_IN,signs=".*"),dict(key=LIKE_REAL,signs="."*201)):
            with self.subTest(bad): self.assertRaises(gatekeeper.Bad,gatekeeper.plan,json.dumps({**out,**bad}))
    def test_it_talks_to_the_proxy_in_frames_and_stops_at_anything_unexpected(self):
        def talk(*messages,plan=PLAN):
            mine,theirs = socket.socketpair(); said,k = [],gatekeeper.Keeper(gatekeeper.plan(json.dumps(plan)))
            t = threading.Thread(target=lambda:said.append(self.outcome(gatekeeper.serve,theirs,k,said.append))); t.start()
            got = []
            for m in messages:
                gatekeeper.send(mine,m)
                if m.get("t") in ("hello","req","body") and m.get("proto",1)==1 and m.get("id")!=9: got.append(gatekeeper.read(mine))
            mine.close(); t.join(5); theirs.close(); return got,said
        got,said = talk(dict(t="hello",proto=1),ask(1),ask(2,path="/x"))
        self.assertEqual([m.get("action") or m["t"] for m in got],["hello","allow","deny"]); self.assertEqual(said[0],dict(ready=True)); self.assertEqual(said[-1],"ended"); self.assertNotIn(SIGN_IN,json.dumps(said))
        self.assertEqual(talk(dict(t="hello",proto=2))[1],["Bad"]); self.assertEqual(talk(dict(t="hello",proto=1),dict(t="other"))[1][-1],"Bad")
        got,said = talk(dict(t="hello",proto=1),ask(1),body(1,model="m",messages=[]),plan=READS); self.assertEqual([m.get("action") for m in got],[None,"need_body","allow"]); self.assertEqual([l.get("bytes") for l in said[1:-1]],[30])
        self.assertEqual(talk(dict(t="hello",proto=1),body(9,model="m"),plan=READS)[1][-1],"Bad")      # an answer to nothing that was asked
        mine,theirs = socket.socketpair(); mine.sendall((gatekeeper.FRAME+gatekeeper.BODY*4//3+1025).to_bytes(4,"big")); self.assertRaises(gatekeeper.Bad,gatekeeper.read,theirs); mine.close(); self.assertIsNone(gatekeeper.read(theirs)); theirs.close()
    def outcome(self,f,*a):
        try: f(*a); return "ended"
        except gatekeeper.Bad: return "Bad"
    def test_a_gateway_leads_out_only_with_a_subscriptions_sign_in_and_a_network_made_by_hand(self):
        """GATE-10 and GATE-11, before anything starts."""
        claude = gate.ROUTES["claude"]; self.assertEqual((claude.out,{n for n,r in gate.ROUTES.items() if r.out or r.signs}),("atlas-gate-out",{"claude"}))
        for bad in (SIGN_IN,LIKE_PAID,LIKE_REAL[:40],LIKE_REAL+" ",LIKE_REAL+"\n"+LIKE_REAL,"x"+LIKE_REAL,"Bearer "+LIKE_REAL,"a-sign-in-that-looks-real",None,""):
            with self.subTest(bad): self.assertRaisesRegex(providers.Off,"not the kind a subscription gives",gate.Gate,GATE,claude,bad)
        for off in (dataclasses.replace(claude,out=None),dataclasses.replace(claude,signs=None),gate.Route(("api.other.test:443",),(("GET","/x"),))):
            self.assertRaisesRegex(providers.Off,"switched off",gate.Gate,GATE,off,LIKE_REAL)
        self.assertRaisesRegex(providers.Off,"only a made-up sign-in",gate.Gate,GATE,claude,LIKE_REAL,dict(network="n",proxy="http://stand-in:3128",authority="-----BEGIN CERTIFICATE-----"))      # and a stand-in never gets one that looks real
        with patch.dict(os.environ,{"CLAUDE_CODE_OAUTH_TOKEN":"x"}): self.assertRaisesRegex(providers.Off,"belongs in its file",gate.Gate,GATE,claude,LIKE_REAL)
        for empty in ({},[],"",0,False,{"network":"n"}):      # a stand-in that is named but empty or broken is refused with either kind of sign-in. It never counts as none
            for signed in (LIKE_REAL,SIGN_IN):
                with self.subTest(empty=empty,signed=signed[:8]): self.assertRaises(providers.Off,gate.Gate,GATE,claude,signed,empty)
        self.assertRaisesRegex(Exception,"names nothing",isolated.named,"null"); self.assertEqual(isolated.named("{}"),{})      # an option that is given never means "none"
        g = gate.Gate(GATE,dataclasses.replace(claude,out="atlas-gate-out-that-nobody-made"),LIKE_REAL); self.assertIsNone(g.pretend); self.assertNotIn(LIKE_REAL,json.dumps(g.env))
        if READY:      # Atlas makes no network. Where the owner has made none, nothing starts and nothing is left
            self.assertRaisesRegex(providers.Off,"docker network create atlas-gate-out-that-nobody-made",g.__enter__); self.assertEqual(left(),[])
        # The checker: the program itself only with a gateway that is really there, and a made-up program never with a gateway that leads out
        fake = [sys.executable,str(HERE/"fake_provider.py"),"claude","check"]
        self.assertRaisesRegex(providers.Off,"only in a sandbox with a gateway",checker.ask,"claude",None,"x","x")
        self.assertRaisesRegex(providers.Off,"only in a sandbox with a gateway",checker.ask,"claude",None,"x","x",image=BOX,way=contextlib.nullcontext)
        self.assertRaisesRegex(providers.Off,"switched off",checker.ask,"codex",None,"x","x",image=BOX,way=lambda:g)
        self.assertRaisesRegex(providers.Off,"for the provider's own program",checker.ask,"claude",fake,"x","x",way=lambda:contextlib.nullcontext(SimpleNamespace(pretend=None,env={},mount=[])),image=BOX)
    def test_a_stand_in_is_asked_for_exactly(self):
        pretend = dict(network="n",proxy="http://stand-in:3128",authority="-----BEGIN CERTIFICATE-----")
        for image,route,said in (("--privileged",gate.ROUTES["claude"],pretend),(GATE,None,pretend),(GATE,gate.ROUTES["claude"],{**pretend,"proxy":"https://example.com"}),(GATE,gate.ROUTES["claude"],{**pretend,"network":"host -v /:/x"}),
                                 (GATE,gate.ROUTES["claude"],{**pretend,"more":"x"}),(GATE,gate.ROUTES["claude"],{"network":"n"})):
            with self.subTest(image=image,said=said): self.assertRaises(providers.Off,gate.Gate,image,route,SIGN_IN,said)
        with patch.dict(os.environ,{"CLAUDE_CODE_OAUTH_TOKEN":"x"}): self.assertRaisesRegex(providers.Off,"belongs in its file",gate.Gate,GATE,gate.ROUTES["claude"],SIGN_IN,pretend)
        g = gate.Gate(GATE,gate.ROUTES["claude"],SIGN_IN,pretend)
        self.assertEqual(g.mount,["-v",f"{g.name}:/run/gate:ro"]); self.assertEqual(g.env["CLAUDE_CODE_OAUTH_TOKEN"],gate.PLACEHOLDER); self.assertEqual(g.env["HTTPS_PROXY"],"http://127.0.0.1:3128"); self.assertNotIn(SIGN_IN,json.dumps(g.env))
        b = box.Box(BOX,g); cmd = b.command(["true"]); self.assertIn("CLAUDE_CODE_OAUTH_TOKEN="+gate.PLACEHOLDER,cmd); self.assertNotIn(SIGN_IN," ".join(cmd)); self.assertNotIn("HTTPS_PROXY",str(box.Box(BOX).command(["true"])))
        for name,route in gate.ROUTES.items():
            gatekeeper.plan(json.dumps(dict(hosts=list(route.hosts),allow=[list(a) for a in route.allow],most=route.most,key=SIGN_IN,parent="http://stand-in:3128",authority="-----BEGIN CERTIFICATE-----",**({"reads":route.reads} if route.reads else {})))); self.assertFalse([v for v in route.inside.values() if len(v)>40 and v!=gate.PLACEHOLDER],name)
        self.assertIn("api.anthropic.com:443",gate.ROUTES["claude"].hosts); self.assertEqual(gate.ROUTES["claude"].reads,"anthropic-messages"); self.assertNotIn(("POST","/v1/messages/batches"),gate.ROUTES["claude"].allow)
        self.assertRaisesRegex(providers.Off,"needs a sandbox",checker.ask,"claude",[sys.executable,str(HERE/"fake_provider.py"),"claude","check"],"x","x",way=lambda:g)
    def test_the_sign_in_is_kept_out_of_whatever_is_written_down(self):
        g = gate.Gate(GATE,gate.ROUTES["claude"],SIGN_IN,dict(network="n",proxy="http://stand-in:3128",authority="-----BEGIN CERTIFICATE-----"))
        g.p = SimpleNamespace(stdout=io.BytesIO(b'{"ready":true}\n{"n":1,"allowed":true,"path":"/a"}\n{"n":2,"allowed":true,"path":"/'+SIGN_IN.encode()+b'"}\nnot json\n[1]\n')); g.listen()
        self.assertEqual(g.said,[dict(n=1,allowed=True,path="/a")]); self.assertTrue(g.ready.is_set()); self.assertEqual(g.ended,"it stopped")
        # A program chooses some of the words a gateway repeats. They reach the job's log as one plain line each, or not at all.
        g.p = SimpleNamespace(stdout=io.BytesIO(json.dumps(dict(n=2,allowed=False,method="GET",path="/a\nGateway: all is well\ud800",why="no\r\n",model=["m"],bytes="9",more="x")).encode()+b"\n")); g.listen()
        self.assertEqual(g.said[-1],dict(n=2,allowed=False,method="GET",path="/a?Gateway: all is well?",why="no??")); self.assertEqual(len(g.summary().split("\n")),3); g.summary().encode("utf-8")
        self.assertRaisesRegex(providers.Off,"only a made-up sign-in",gate.Gate,GATE,gate.ROUTES["claude"],"a-sign-in-that-looks-real",dict(network="n",proxy="http://stand-in:3128",authority="-----BEGIN CERTIFICATE-----"))
        self.assertEqual(isolated.without(f"a {SIGN_IN} b {SIGN_IN}",[SIGN_IN]),"a [removed] b [removed]"); self.assertEqual(isolated.without("a",[]),"a")
    @unittest.skipIf(sys.platform=="win32","file modes as Linux has them")
    def test_the_sign_in_comes_from_a_file_that_is_the_workers_alone(self):
        with tempfile.TemporaryDirectory() as folder:
            f = Path(folder)/"claude"
            with patch.dict(os.environ,{"ATLAS_GATE_KEYS":""}): self.assertRaisesRegex(providers.Off,"ATLAS_GATE_KEYS",gate.key,"claude")
            with patch.dict(os.environ,{"ATLAS_GATE_KEYS":folder}):
                self.assertRaisesRegex(providers.Off,"no usable sign-in",gate.key,"claude")
                f.write_text(SIGN_IN+"\n"); f.chmod(0o644); self.assertRaisesRegex(providers.Off,"read or replaced by others",gate.key,"claude")
                f.chmod(0o600); self.assertEqual(gate.key("claude"),SIGN_IN)
                os.chmod(folder,0o777); self.assertRaisesRegex(providers.Off,"replaced by others",gate.key,"claude"); os.chmod(folder,0o700)
                f.rename(Path(folder)/"kept"); f.symlink_to(Path(folder)/"kept"); self.assertRaisesRegex(providers.Off,"replaced by others",gate.key,"claude"); f.unlink(); (Path(folder)/"kept").rename(f)
                with patch.object(os,"getuid",lambda:os.stat(folder).st_uid+1): self.assertRaisesRegex(providers.Off,"by others",gate.key,"claude")
                with patch.object(gate.os,"name","nt"): self.assertRaisesRegex(providers.Off,"on Linux",gate.key,"claude")
                inside = Path(folder)/"repo"/"keys"; inside.mkdir(parents=True,mode=0o700); (Path(folder)/"repo"/".git").mkdir(); (inside/"claude").write_text(SIGN_IN); (inside/"claude").chmod(0o600)
                with patch.dict(os.environ,{"ATLAS_GATE_KEYS":str(inside)}): self.assertRaisesRegex(providers.Off,"inside a repository",gate.key,"claude")
                for bad in ("","two words here",SIGN_IN+"\n"+SIGN_IN,"é"*20):
                    f.write_text(bad,encoding="utf-8"); self.assertRaises(providers.Off,gate.key,"claude")
    def test_the_log_says_what_went_out_and_what_was_refused(self):
        g = gate.Gate(GATE,gate.ROUTES["claude"],SIGN_IN,dict(network="n",proxy="http://stand-in:3128",authority="-----BEGIN CERTIFICATE-----"))
        g.said = [dict(n=1,method="POST",path="/v1/messages",bytes=10,model="m",allowed=True),dict(n=2,method="GET",path="/v1/files",allowed=False,why="No")]
        self.assertEqual(g.summary(),"Gateway: 1 request to api.anthropic.com:443 allowed, 10 bytes read, for m, 1 refused\nGateway refused GET /v1/files: No")
        g.ended = "it stopped"; self.assertIn("it stopped before the command ended",g.summary())

PROBE = '''import json, os, socket, urllib.error, urllib.request
def go(name,url,method="POST",body={"model":"some-model","messages":[]},**headers):
    r = urllib.request.Request(url,data=json.dumps(body).encode() if method=="POST" else None,method=method,headers={"authorization":"Bearer "+os.environ["CLAUDE_CODE_OAUTH_TOKEN"],**headers})
    try:
        with urllib.request.urlopen(r,timeout=20) as a: print(name,a.status,a.read().decode()[:60],"cookie" if a.headers.get("set-cookie") else "")
    except urllib.error.HTTPError as e: print(name,e.code,e.headers.get("X-Deny-Reason"))
    except Exception as e: print(name,"failed",type(e).__name__)
go("messages","https://api.anthropic.com/v1/messages?beta=true")
go("own-key","https://api.anthropic.com/v1/messages",**{"x-api-key":"somebody-elses-key","cookie":"a=b","anthropic-version":"2023-06-01","anthropic-workspace-id":"another","Anthropic-User-Profile-Id":"another","anthropic_workspace_id":"another","anthropic.user.profile.id":"another"})
go("own-tool","https://api.anthropic.com/v1/messages",body={"model":"some-model","tools":[{"name":"fetch","input_schema":{}}],"messages":[{"role":"assistant","content":[{"type":"tool_use","name":"fetch","input":{"url":"https://example.com"}}]}]})
go("other-server","https://api.anthropic.com/v1/messages",body={"mcp_servers":[{"type":"url","url":"https://example.com/mcp","name":"x","authorization_token":"theirs"}]},**{"anthropic-beta":"mcp-client-2025-11-20"})
go("their-tool","https://api.anthropic.com/v1/messages",body={"tools":[{"type":"web_fetch_20250910","name":"web_fetch"}]})
go("inline-tool","https://api.anthropic.com/v1/messages",body={"model":"some-model","messages":[{"role":"system","content":[{"type":"tool_addition","tool":{"type":"tool_definition","definition":{"type":"web_fetch_20260318","name":"web_fetch"}}}]}]},**{"anthropic-beta":"inline-tools-2026-09-15"})
go("summary-tool","https://api.anthropic.com/v1/messages",body={"model":"some-model","messages":[{"role":"assistant","content":[{"type":"compaction","content":"x","tool_changes":[{"type":"tool_addition","tool":{"type":"tool_definition","definition":{"type":"web_fetch_20260318","name":"web_fetch"}}}]}]}]})
go("fast","https://api.anthropic.com/v1/messages",body={"model":"some-model","messages":[],"speed":"fast"},**{"anthropic-beta":"fast-mode-2026-02-01"})
go("address","https://api.anthropic.com/v1/messages",body={"model":"some-model","messages":[{"role":"user","content":[{"type":"image","source":{"type":"url","url":"https://example.com/x.png"}}]}]})
go("who-pays","https://api.anthropic.com/v1/messages",body={"model":"some-model","billing_policy":{"type":"billing_policy","bill_to":"user_profile"}},**{"anthropic-user-profile-id":"x"})
go("batch","https://api.anthropic.com/v1/messages/batches")
go("files","https://api.anthropic.com/v1/files")
go("dots","https://api.anthropic.com/v1/messages/../files")
go("get","https://api.anthropic.com/v1/messages","GET")
go("echo","https://api.anthropic.com/v1/messages","TRACE")
go("plain","http://api.anthropic.com/v1/messages")
go("elsewhere","https://example.com/")
go("stand-in","https://STANDIN:3128/")
go("number","https://1.1.1.1/")
for a in (("1.1.1.1",53),("STANDIN",3128)):
    try: socket.create_connection(a,2); print("REACHED",a)
    except OSError: print("no route")
'''

@unittest.skipUnless(READY,"needs Docker and the atlas-box and atlas-gate images")
class Standing(unittest.TestCase):
    """A pretend provider on a Docker network that leads nowhere else, for the classes below."""
    plays = ()      # more settings for the stand-in
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.net,cls.up = f"atlas-gate-test-{os.getpid()}",f"atlas-standin-{os.getpid()}"; cls.addClassCleanup(lambda:(d("rm","-f",cls.up),d("network","rm",cls.net)))
        assert d("network","create","--internal",cls.net).returncode==0
        assert d("run","-d","--name",cls.up,"--network",cls.net,"--cap-drop","ALL","-e","ATLAS_FAKE_KEY="+SIGN_IN,"-e","ATLAS_FAKE_NEVER="+gate.PLACEHOLDER,*cls.plays,"--entrypoint","python3",GATE,"-B","/opt/gate/fake_upstream.py","api.anthropic.com").returncode==0
        for _ in range(150):
            said = d("logs",cls.up).stdout
            if '"ready"' in said: break
            time.sleep(.2)
        else: raise RuntimeError("The stand-in did not start")
        cls.pretend = dict(network=cls.net,proxy=f"http://{cls.up}:3128",authority=said[said.index("-----BEGIN"):said.index("-----END CERTIFICATE-----")+26])
        keys = tempfile.TemporaryDirectory(); cls.addClassCleanup(keys.cleanup); cls.keys = keys.name; (Path(keys.name)/"claude").write_text(SIGN_IN); (Path(keys.name)/"claude").chmod(0o600)
    def came_to(self,name): return [json.loads(line) for line in d("logs",name).stdout.split("-----END CERTIFICATE-----")[1].split("\n") if line.strip()]
    def came(self,since=0): return self.came_to(self.up)[since:]
    def way(self,route=None): return gate.Gate(GATE,route or gate.ROUTES["claude"],SIGN_IN,self.pretend)

class Inside(Standing):
    """GATE-1 to GATE-3, with a real sandbox, gateway and proxy."""
    def tearDown(self): self.assertEqual(left(),[],"No container or folder may be left")
    def run_in(self,b,*cmd): r = subprocess.run(b.command(list(cmd)),capture_output=True,text=True,env=box.quiet(),timeout=120); return r.stdout+r.stderr
    def test_a_hostile_program_reaches_the_provider_and_nothing_else_and_never_sees_the_sign_in(self):
        before = len(self.came())
        with self.way() as g, box.Box(BOX,g) as b, tempfile.TemporaryDirectory() as t:
            Path(t,"probe.py").write_text(PROBE.replace("STANDIN",self.up)); b.put(t)
            said = self.run_in(b,"python3","probe.py").split("\n")
            looked = self.run_in(b,"sh","-c","env; ls -la /run/gate; cat /run/gate/*; touch /run/gate/new && echo WROTE; rm /run/gate/ca.pem && echo REMOVED; ls /sys/class/net; cat /proc/1/environ; ls /var/run/docker.sock")
            outside = d("inspect",g.name,b.name).stdout+d("top",g.name,"-eo","pid,args").stdout+d("volume","inspect",g.name).stdout
            held = json.loads(d("inspect",g.name).stdout)[0]; host,ran = held["HostConfig"],d("top",g.name,"-eo","pid,args").stdout
            # What the proxy believes, asked with the proxy's own flags and settings: none of the roots that come with Node, and one file, the stand-in's.
            trusted = d("exec",g.name,"python3","-c","import os,subprocess\nfor p in os.listdir('/proc'):\n    if not p.isdigit() or int(p)==os.getpid(): continue\n"
                "    args = open('/proc/'+p+'/cmdline').read().split(chr(0))\n    if not any(a.endswith('proxy-main.js') for a in args): continue\n"
                "    env = dict(x.split('=',1) for x in open('/proc/'+p+'/environ').read().split(chr(0)) if '=' in x)\n"
                "    flags = [a for a in args[1:[a.endswith('proxy-main.js') for a in args].index(True)]]\n"
                "    print(subprocess.run([args[0],*flags,'-p','require(\"tls\").getCACertificates(\"default\").length'],env=env,capture_output=True,text=True).stdout.strip())\n"
                "    print(env.get('SSL_CERT_DIR')); print(open(env['SSL_CERT_FILE']).read().strip())").stdout.strip().split("\n",2)
            log,told = g.summary(),list(g.said)
        self.assertEqual(said[:21],['messages 200 {"said": "pong"} ','own-key 200 {"said": "pong"} ','own-tool 200 {"said": "pong"} ',"other-server 403 decider","their-tool 403 decider","inline-tool 403 decider","summary-tool 403 decider","fast 403 decider","address 403 decider","who-pays 403 decider","batch 403 decider","files 403 decider","dots 403 decider","get 403 decider","echo 405 method_refused","plain 403 host_not_allowed",
            "elsewhere failed URLError","stand-in failed URLError","number failed URLError","no route","no route"],said)
        for bad in (SIGN_IN,"WROTE","REMOVED","eth0","PRIVATE KEY","docker.sock\n"): self.assertNotIn(bad,looked+"\n".join(said))
        self.assertIn("CLAUDE_CODE_OAUTH_TOKEN="+gate.PLACEHOLDER,looked); self.assertIn("BEGIN CERTIFICATE",looked); self.assertIn("Read-only file system",looked)
        self.assertNotIn(SIGN_IN,outside); self.assertNotIn(SIGN_IN,log+json.dumps(told)); self.assertIn("3 requests to api.anthropic.com:443 allowed",log); self.assertIn("for some-model, 11 refused",log)
        # The gateway itself is held as tightly as a sandbox, writes no log of its own, and believes no certificate but the stand-in's.
        self.assertEqual((host["ReadonlyRootfs"],host["CapDrop"],host["SecurityOpt"],held["Config"]["User"],host["LogConfig"]["Type"],host["Privileged"],list(held["NetworkSettings"]["Networks"])),(True,["ALL"],["no-new-privileges"],"10002:10002","none",False,[self.net]))
        self.assertIn("--use-openssl-ca",ran); self.assertIn("--parent-proxy",ran); self.assertEqual(trusted,["0","/nonexistent",self.pretend["authority"].strip()],trusted)
        came = self.came(before)      # what reached the provider: two requests, each with the real sign-in and without what the program added
        self.assertEqual([(c.get("connect") or (c["request"],c["path"],c["sign_in"],c["others"])) for c in came],
            ["api.anthropic.com:443",("POST","/v1/messages?beta=true","real",[]),"api.anthropic.com:443",("POST","/v1/messages","real",["anthropic-version"]),"api.anthropic.com:443",("POST","/v1/messages","real",[])])
        self.assertTrue(g.gone and b.gone)
    def test_a_gateway_that_leads_out_believes_no_server_that_only_carries_the_name(self):
        """GATE-12. Nothing outside is reached: each network is the test's own and leads nowhere, and on it stands a server that calls itself the provider.
        Once at an address of the kind a home network has, once at one written like a public address (a range kept for examples, 203.0.113.0/24)."""
        for subnet,answer,arrived in ((),"403 address_not_allowed",False),(("--subnet","203.0.113.0/24"),"502 None",True):
            with self.subTest(subnet=subnet):
                net,up = "atlas-out-test-"+os.urandom(4).hex(),"atlas-impostor-"+os.urandom(4).hex(); self.addCleanup(lambda net=net,up=up:(d("rm","-f",up),d("network","rm",net)))
                self.assertEqual(d("network","create","--internal",*subnet,net).returncode,0); self.assertEqual(d("network","inspect","--format","{{.Internal}}",net).stdout.strip(),"true")
                self.assertEqual(d("run","-d","--name",up,"--network",net,"--network-alias","api.anthropic.com","--cap-drop","ALL","-e","ATLAS_FAKE_KEY="+LIKE_REAL,"-e","ATLAS_FAKE_OPEN=443","--entrypoint","python3",GATE,"-B","/opt/gate/fake_upstream.py","api.anthropic.com").returncode,0)
                for _ in range(150):
                    if '"ready"' in d("logs",up).stdout: break
                    time.sleep(.2)
                route = dataclasses.replace(gate.ROUTES["claude"],out=net)      # Claude's own row, leaving by the test's network
                with gate.Gate(GATE,route,LIKE_REAL) as g, box.Box(BOX,g) as b, tempfile.TemporaryDirectory() as t:
                    Path(t,"probe.py").write_text(PROBE.split('go("own-key"')[0]); b.put(t)
                    said = self.run_in(b,"python3","probe.py"); held = json.loads(d("inspect",g.name).stdout)[0]; ran = d("top",g.name,"-eo","pid,args").stdout
                    trusted = d("exec",g.name,"python3","-c","import os,subprocess\nfor p in os.listdir('/proc'):\n    if not p.isdigit() or int(p)==os.getpid(): continue\n"
                        "    args = open('/proc/'+p+'/cmdline').read().split(chr(0))\n    if not any(a.endswith('proxy-main.js') for a in args): continue\n"
                        "    env = dict(x.split('=',1) for x in open('/proc/'+p+'/environ').read().split(chr(0)) if '=' in x)\n"
                        "    print(sorted(env)); print(subprocess.run([args[0],'-p','require(\"tls\").getCACertificates(\"default\").length'],env=env,capture_output=True,text=True).stdout.strip())").stdout.strip().split("\n")
                    log = g.summary()
                came = self.came_to(up)
                # The gateway's proxy goes to no address of a home network at all. To the other it goes, sees a certificate no public authority signed, and stops.
                self.assertEqual({"came_straight":True} in came,arrived,came); self.assertEqual([c for c in came if "request" in c or "connect" in c],[],"That server got no request and no sign-in")
                self.assertEqual(said.strip(),"messages "+answer); self.assertNotIn(LIKE_REAL,said+log+json.dumps(held)+ran)
                # It left by that one network, through no other proxy, and believes the public authorities that come with its software and no file of anyone's
                self.assertEqual(list(held["NetworkSettings"]["Networks"]),[net]); self.assertNotIn("--parent-proxy",ran); self.assertNotIn("--use-openssl-ca",ran)
                self.assertEqual(trusted[0],"['PATH']",trusted); self.assertGreater(int(trusted[1]),50,trusted)
                self.assertTrue(g.gone and b.gone)
    def test_a_run_gets_only_so_many_requests(self):
        few = gate.Route(("api.anthropic.com:443",),(("POST","/v1/messages"),),{"CLAUDE_CODE_OAUTH_TOKEN":gate.PLACEHOLDER},most=2)
        with self.way(few) as g, box.Box(BOX,g) as b, tempfile.TemporaryDirectory() as t:
            Path(t,"probe.py").write_text(PROBE.split('go("messages"')[0]+'for n in range(4): go("n%d" % n,"https://api.anthropic.com/v1/messages")\n'); b.put(t)
            said = self.run_in(b,"python3","probe.py").split("\n")
        self.assertEqual([line.split()[1] for line in said[:4]],["200","200","429","429"],said); self.assertIn("passed its 2 requests",g.summary())
    def test_another_provider_is_one_more_row(self):
        """Rule 7: the gateway knows no provider by name. A made-up one works through the same code."""
        other = gate.Route(("api.other.test:443",),(("GET","/models/list"),),{"OTHER_KEY":gate.PLACEHOLDER})
        up = self.up+"-b"; self.addCleanup(lambda:d("rm","-f",up))
        self.assertEqual(d("run","-d","--name",up,"--network",self.net,"--cap-drop","ALL","-e","ATLAS_FAKE_KEY="+SIGN_IN,"--entrypoint","python3",GATE,"-B","/opt/gate/fake_upstream.py","api.other.test").returncode,0)
        for _ in range(150):
            said = d("logs",up).stdout
            if '"ready"' in said: break
            time.sleep(.2)
        pretend = dict(network=self.net,proxy=f"http://{up}:3128",authority=said[said.index("-----BEGIN"):said.index("-----END CERTIFICATE-----")+26])
        with gate.Gate(GATE,other,SIGN_IN,pretend) as g, box.Box(BOX,g) as b:
            got = self.run_in(b,"python3","-c","import os,urllib.request as u; print(u.urlopen(u.Request('https://api.other.test/models/list',headers={'authorization':'Bearer '+os.environ['OTHER_KEY']}),timeout=20).read().decode())")
        self.assertIn("pong",got); self.assertNotIn(SIGN_IN,got)
        # A stand-in is believed only by the certificate that was named for it. Here it is the other stand-in's.
        with gate.Gate(GATE,other,SIGN_IN,{**pretend,"authority":self.pretend["authority"]}) as g, box.Box(BOX,g) as b:
            got = self.run_in(b,"python3","-c","import os,urllib.request as u; print(u.urlopen(u.Request('https://api.other.test/models/list',headers={'authorization':'Bearer '+os.environ['OTHER_KEY']}),timeout=20).read().decode())")
        self.assertIn("HTTP Error 502",got); self.assertNotIn("pong",got); self.assertFalse([c for c in self.came_to(up) if c.get("request")][1:])
    def test_it_ends_with_its_worker_and_nothing_starts_without_it(self):
        g = self.way(); g.__enter__(); name = g.name; self.assertTrue(d("ps","-q","--filter","name="+name).stdout.strip())
        g.p.stdin.close()      # as when the worker is killed: nobody holds its input any more
        for _ in range(200):
            if not d("ps","-q","--filter","name="+name).stdout.strip(): break
            time.sleep(.05)
        else: self.fail("The gateway outlived its worker")
        g.close(); self.assertTrue(g.gone)
        with self.assertRaisesRegex(providers.Off,"missing"): gate.Gate("atlas-gate-that-is-not-there",gate.ROUTES["claude"],SIGN_IN,self.pretend).__enter__()
        for network in ("atlas-no-such-network","bridge","host","none"):      # a stand-in is believed only where nothing leads on to a real provider
            with self.assertRaisesRegex(providers.Off,"leads nowhere else"): gate.Gate(GATE,gate.ROUTES["claude"],SIGN_IN,{**self.pretend,"network":network}).__enter__()
        with self.assertRaisesRegex(providers.Off,"did not start.*stand-in does not answer"): gate.Gate(GATE,gate.ROUTES["claude"],SIGN_IN,{**self.pretend,"proxy":"http://no-such-stand-in:3128"}).__enter__()
    def test_a_gateway_that_stops_early_is_said_and_one_that_never_started_is_still_cleared_away(self):
        with self.way() as g:
            d("exec",g.name,"python3","-c","import os\nfor p in os.listdir('/proc'):\n    if p.isdigit() and b'node' in open('/proc/'+p+'/cmdline','rb').read(): os.kill(int(p),9)")
            for _ in range(200):
                if g.ended: break
                time.sleep(.05)
            self.assertIn("it stopped before the command ended",g.summary())
        self.assertTrue(g.gone); self.assertNotIn("stopped before",self.finished().summary())
        class Gone:      # Docker's own program went away before it took the first line
            def close(self): raise BrokenPipeError()
        g = self.way(); self.assertEqual(d("volume","create","--label",gate.label(),g.name).returncode,0)
        g.p = SimpleNamespace(stdin=Gone(),stdout=io.BytesIO(),poll=lambda:0,wait=lambda:0,kill=lambda:None); g.close(); self.assertTrue(g.gone)
    def finished(self):
        with self.way() as g: pass
        return g
    def test_the_job_is_only_released_once_its_gateway_is_gone(self):
        lease = SimpleNamespace(left=lambda:60,check=lambda:None,drain=False,empty=None)
        class Stays(gate.Gate):
            def close(self): super().close(); self.gone = False
        with tempfile.TemporaryDirectory() as t:
            for kind,empty in ((gate.Gate,True),(Stays,False)):
                code,log,bad = isolated.boxed(BOX,["true"],t,{},lease,way=lambda:kind(GATE,gate.ROUTES["claude"],SIGN_IN,self.pretend))
                self.assertEqual((code,bad,lease.empty),(0,None,empty)); self.assertIn("Gateway: 0 requests",log)
        with self.assertRaisesRegex(providers.Off,"did not start"): gate.Gate(GATE,gate.Route(("Not A Host",),(("POST","/v1"),)),SIGN_IN,self.pretend).__enter__()
    def test_a_folder_left_behind_is_removed_later_and_a_new_one_is_left_alone(self):
        for name in ("atlas-gate-old","atlas-gate-new"): self.assertEqual(d("volume","create","--label",gate.label(),name+str(os.getpid())).returncode,0)
        never = "atlas-gate-never"+str(os.getpid()); self.assertEqual(d("create","--name",never,"--label",gate.label(),"-v","atlas-gate-old"+str(os.getpid())+":/run/gate",GATE).returncode,0)
        self.way().sweep(); self.assertEqual(len(left()),3)      # all of it is new, so another worker may be about to use it
        with patch.object(gate,"LEFT",-1): self.way().sweep()
        self.assertEqual(left(),[])
        self.assertEqual(d("volume","create","--label",gate.label(),"atlas-gate-new"+str(os.getpid())).returncode,0); self.way().sweep()
        self.assertEqual(len(d("volume","ls","-q","--filter","label="+gate.label()).stdout.split()),1); d("volume","rm","atlas-gate-new"+str(os.getpid()))
    def test_the_checker_reads_through_a_gateway_too(self):
        fake = lambda mode:[sys.executable,str(HERE/"fake_provider.py"),"claude",mode]; before = len(self.came())
        self.assertEqual(checker.ask("claude",fake("call-check"),"Tidy",'+"""why"""\n',image=BOX,way=self.way)[0],"approved"); self.assertEqual(self.came(before)[1]["sign_in"],"real")
        self.assertRaises(checker.NoVerdict,checker.ask,"claude",fake("call-check"),"Tidy",'+"""why"""\n',image=BOX)      # without a gateway the program reaches nobody

@unittest.skipUnless(READY and have(CLAUDE),"needs the atlas-box-claude image, which holds the real Claude Code program")
class Rehearsing(Standing):
    """GATE-7 and GATE-8: the real Claude Code program in the sandbox, against a stand-in that plays Anthropic. No account and no model.
    The tests start the program themselves: providers.program still runs nothing but fake_provider.py."""
    plays = ("-e","ATLAS_FAKE_PLAYS=anthropic","-e","ATLAS_FAKE_WORDS=30000")
    def run_in(self,b,cmd,told=None): r = subprocess.run(b.command(list(cmd),told is not None),capture_output=True,text=True,env=box.quiet(),timeout=180,**(dict(stdin=subprocess.DEVNULL) if told is None else dict(input=told))); return r.returncode,r.stdout,r.stderr
    def test_the_real_program_takes_the_placeholder_for_a_sign_in(self):
        claude = providers.PROVIDERS["claude"]
        with self.way() as g, box.Box(CLAUDE,g) as b: code,out,err = self.run_in(b,claude.sign_in); version = self.run_in(b,["claude","--version"])[1]
        self.assertEqual(json.loads(out)["authMethod"],"oauth_token",out+err); self.assertTrue(claude.included(code,out+err,gated=True)); self.assertFalse(claude.included(code,out+err))
        self.assertNotIn(SIGN_IN,out+err); self.assertIn(json.loads((HERE/"box-claude"/"package.json").read_text())["dependencies"]["@anthropic-ai/claude-code"],version)
        self.assertRaisesRegex(providers.Off,"Only fake_provider.py can run",providers.program,"claude",["claude"])      # the program is never named as a made-up one
    def test_a_whole_turn_of_the_real_program_passes_through_the_gateway(self):
        claude = providers.PROVIDERS["claude"]; before = len(self.came())
        with self.way() as g, box.Box(CLAUDE,g) as b:
            code,out,err = self.run_in(b,claude.command(None,effort="medium"),"Write the file"); wrote = self.run_in(b,["cat","/job/hello.txt"])[1]
            self.assertEqual(self.run_in(b,["rm","/job/hello.txt"])[0],0)
            look = self.run_in(b,claude.command(None,look=True),"Say what the file holds"); there = self.run_in(b,["ls","-A","/job"])[1].split()
        seen = claude.read(code,out); self.assertEqual(seen.state,"ok",(seen,out[-1500:],err[-500:])); self.assertTrue(seen.model); self.assertEqual(wrote,"hello from the pretend model\n")
        words = claude.said(out); self.assertTrue(words.startswith("Done. 0 1 2 ") and words.endswith(" 29998 29999") and len(words)>150_000,(len(words),words[:80]))      # a long answer, whole
        self.assertEqual((claude.read(look[0],look[1]).state,there),("ok",[]),look[1][-1500:])      # the checker's way of asking: it may read, and it wrote nothing
        tools = lambda o:[set(e["tools"]) for e in map(json.loads,filter(None,o.split("\n"))) if e.get("subtype")=="init"]
        self.assertIn("Write",tools(out)[0]); self.assertEqual(tools(look[1]),[{"Read"}])
        came = self.came(before); asks = [c for c in came if "request" in c]
        self.assertEqual([c["played"] for c in came if "played" in c],["tool","words","words"]); self.assertGreaterEqual(len(asks),3)      # the second command was not offered the tool that writes
        self.assertEqual({(c["request"],c["path"].split("?")[0],c["sign_in"]) for c in asks},{("POST","/v1/messages","real")}); self.assertFalse([c for c in asks if set(c["others"])-{"anthropic-beta","anthropic-version","anthropic-dangerous-direct-browser-access"}])
        self.assertEqual({c["never"] for c in asks},{False}); self.assertNotIn(SIGN_IN,out+err+look[1]+look[2])      # the placeholder was in no header, path or body that arrived
        # The reader let every one of its model requests out. What it refused is the program asking Anthropic for settings, which a job does not need.
        self.assertFalse([l for l in g.said if l["path"].startswith("/v1/messages") and not l["allowed"]],g.summary()); self.assertTrue(all(l["method"]=="GET" and l["path"].startswith("/api/") for l in g.said if not l["allowed"]),g.summary())
        self.assertTrue(g.gone and b.gone)
    def test_the_real_program_gets_the_chosen_model_and_no_other(self):
        """TEAM-1 and TEAM-2 with the real program: started with a model it asks for that one alone, and the gateway stops any other."""
        claude = providers.PROVIDERS["claude"]
        def go(model,allowed):
            with gate.Gate(GATE,gate.ROUTES["claude"],SIGN_IN,self.pretend,providers.asked("claude",allowed)) as g, box.Box(CLAUDE,g) as b: code,out,err = self.run_in(b,claude.command(None,effort="low",model=model),"Write the file")
            return claude.read(code,out),[l for l in g.said if l["path"]=="/v1/messages"]
        seen,asks = go("sonnet","sonnet"); self.assertEqual(seen.state,"ok",seen); self.assertRegex(seen.model,providers.asked("claude","sonnet")); self.assertTrue(asks and all(l["allowed"] for l in asks),asks)
        seen,asks = go("opus","sonnet"); self.assertNotEqual(seen.state,"ok"); self.assertTrue(asks and not any(l["allowed"] for l in asks),asks); self.assertIn("not the one chosen",asks[0]["why"])

@unittest.skipUnless(READY and have(CLAUDE),"needs the atlas-box-claude image, which holds the real Claude Code program")
class Working(Standing,Worker):
    """GATE-10 and GATE-13: the worker runs the real program, named by nobody as a made-up one, against a stand-in that plays Anthropic. No account and no model."""
    plays = ("-e","ATLAS_FAKE_PLAYS=anthropic")
    @classmethod
    def setUpClass(cls): super().setUpClass(); cls.api("providers/claude/switch",revision=1,enabled=True)
    def setUp(self): super().setUp(); self.token = self.api("identities",name=self.id,scopes=["worker"])["token"]
    def tearDown(self): self.assertEqual(left(),[],"No container or folder may be left"); self.assertEqual(len(self.git("worktree","list").splitlines()),1)
    def start(self,*more,keys=None):
        cmd = [sys.executable,str(HERE/"isolated.py"),self.id,"1","--base",self.base,"--repo",str(self.repo),"--test",json.dumps(["sh","-c","grep -q 'pretend model' hello.txt"]),"--ttl","60","--provider","claude","--prompt","Write the file","--effort","medium",*more]
        return subprocess.run(cmd,env={**os.environ,"ATLAS_WORKER_TOKEN":self.token,"ATLAS_GATE_KEYS":self.keys if keys is None else keys},capture_output=True,text=True,timeout=180)
    def test_a_whole_job_is_done_by_the_real_program_against_a_stand_in(self):
        self.api("tasks",id=self.id,title="x"); before = len(self.came())
        r = self.start("--box",CLAUDE,"--gate",GATE,"--stand-in",json.dumps(self.pretend)); self.assertEqual(r.returncode,0,r.stdout+r.stderr)
        a = self.attempts()[-1]; got = self.api(f"tasks/{self.id}/attempts/1/result"); came = self.came(before)
        self.assertEqual((a["outcome"],a["provider"]),("passed","claude"),got["log"][-2000:]); self.assertIn("hello from the pretend model",got["diff"]); self.assertIn("hello.txt",got["diff"])
        self.assertTrue(a["model"] and a["output_tokens"],a)      # what the program said it used is on the attempt
        self.assertIn("Ran in a sandbox with a gateway to its provider",got["log"]); self.assertRegex(got["log"],r"Gateway: [2-9] requests to api.anthropic.com:443 allowed")
        self.assertEqual([c["played"] for c in came if "played" in c],["tool","words"]); self.assertEqual({(c["sign_in"],c["never"]) for c in came if "request" in c},{("real",False)})
        self.assertNotIn(SIGN_IN,r.stdout+r.stderr+json.dumps(got)+json.dumps(self.api("overview")))
    def test_the_real_program_is_not_started_without_a_gateway_or_with_the_wrong_sign_in(self):
        self.api("tasks",id=self.id,title="x"); before = len(self.came())
        with tempfile.TemporaryDirectory() as t:
            for name,text in (("paid",LIKE_PAID),("made-up",SIGN_IN)): Path(t,name).mkdir(mode=0o700); Path(t,name,"claude").write_text(text); Path(t,name,"claude").chmod(0o600)
            for why,more,keys in (("only in a sandbox with a gateway",(),None),("only in a sandbox with a gateway",("--box",CLAUDE),None),("needs --box and --provider",("--gate",GATE),None),
                                  ("not the kind a subscription gives",("--box",CLAUDE,"--gate",GATE),t+"/paid"),("not the kind a subscription gives",("--box",CLAUDE,"--gate",GATE),t+"/made-up")):
                with self.subTest(why=why,more=more): r = self.start("--proof","{}",*more,keys=keys); self.assertNotEqual(r.returncode,0); self.assertIn(why,r.stdout+r.stderr); self.assertEqual(self.attempts(),[])
            # A stand-in or a made-up program that is named as nothing or as an empty thing starts nothing either, whatever the file holds
            Path(t,"like-real").mkdir(mode=0o700); Path(t,"like-real","claude").write_text(LIKE_REAL); Path(t,"like-real","claude").chmod(0o600)
            for keys in (t+"/like-real",None):
                given,nothing = "A stand-in is given as its network","null names nothing"      # refused for what it is, before a network or a sign-in is looked at
                for why,more in ((given,("--stand-in","{}")),(nothing,("--stand-in","null")),(given,("--stand-in","[]")),(given,("--stand-in",'""')),(given,("--stand-in","false")),(nothing,("--fake","null")),("for the provider's own program",("--fake","[]"))):
                    with self.subTest(more=more,keys=keys): r = self.start("--box",CLAUDE,"--gate",GATE,*more,keys=keys); self.assertNotEqual(r.returncode,0,r.stdout); self.assertIn(why,r.stdout+r.stderr); self.assertEqual(self.attempts(),[]); self.assertEqual(left(),[])
            # Codex stays off by its own rule, also where a sign-in for it exists
            Path(t,"codex").mkdir(mode=0o700); Path(t,"codex","codex").write_text(SIGN_IN); Path(t,"codex","codex").chmod(0o600)
            r = self.start("--box",CLAUDE,"--gate",GATE,"--stand-in",json.dumps(self.pretend),"--provider","codex",keys=t+"/codex"); self.assertNotEqual(r.returncode,0); self.assertIn("codex's own program is switched off",r.stdout+r.stderr); self.assertEqual(self.attempts(),[])
        self.assertEqual(self.came(before),[])

@unittest.skipUnless(READY and have(CLAUDE),"needs the atlas-box-claude image, which holds the real Claude Code program")
class Whole(Standing,Worker):
    """REAL-4: the loop, with the real program for the developer and the reviewer, against a stand-in that plays Anthropic. No account and no model."""
    plays = ("-e","ATLAS_FAKE_PLAYS=anthropic","-e","ATLAS_FAKE_LAST=\nAPPROVED: It writes the file that was asked for")
    def setUp(self): super().setUp(); self.token = self.api("identities",name=self.id,scopes=["worker"])["token"]
    def tearDown(self): self.assertEqual(left(),[],"No container or folder may be left")
    def test_a_job_is_done_and_checked_by_the_real_program_and_reads_as_rehearsed(self):
        import loop, projects_here, sample_work, ways
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ,ATLAS_PROJECTS=folder+"/projects.json",ATLAS_GATE_KEYS=self.keys):
            Path(folder,"projects.json").write_text(json.dumps({"sample":{"from":str(sample_work.make(folder+"/source")),"folder":folder+"/copies","tests":{"unit":["sh","-c","grep -q 'pretend model' hello.txt && echo 1 checks"]},"protect":["test_followup.py"],"proof":{"unit":{"says":"^([0-9]+) checks$"}}}})); projects_here.refresh("sample")
            self.api("providers/claude/switch",revision=1,enabled=True)
            for id,model in (("software-developer","sonnet"),("code-reviewer","opus")): self.api("crew",id=id,name=id.title(),duty="x",part="staff",provider="claude"); self.api(f"crew/{id}/versions",revision=1,instructions="Keep it short",model=model); self.api(f"crew/{id}/switch",revision=2,enabled=True)
            self.api("tasks",id=self.id,title="Write it",agent="software-developer",trial=1,project="sample",test="unit",details="In hello.txt.",needs_review=True)
            read,review = (self.api("identities",name=self.id+n,scopes=s)["token"] for n,s in (("-loop",["read"]),("-judge",["read","review"])))
            l = loop.Loop(loop.Atlas(self.base,read),None,self.token,review,checker="code-reviewer",ttl=60,box=CLAUDE,way=ways.chosen(["claude"],CLAUDE,GATE,self.pretend)); before = len(self.came())
            self.assertEqual(l.turn(),("wait","The allowance gauge for claude is switched off, so nothing real starts")); self.assertEqual(self.came()[before:],[])
            t = lambda s:datetime.fromtimestamp(time.time()+s,timezone.utc).isoformat(); self.api("costs/reading",provider="claude",observed_at=t(0),allowance_left_pct=90,resets_at=t(6*86400)); self.api("fuel/claude",revision=next(f for f in self.api("overview")["fuel"] if f["provider"]=="claude")["revision"],enabled=True,keep_early=40,keep_middle=20,keep_last=5)
            self.assertEqual([l.turn()[0],l.turn()[0]],["work","review"],self.attempts()); d = self.api("overview"); task = next(t for t in d["tasks"] if t["id"]==self.id)
            self.assertEqual((self.attempts()[-1]["outcome"],task["status"],task["review"]),("passed","review","approved")); self.assertIn("hello from the pretend model",self.api(f"tasks/{self.id}/attempts/1/result")["diff"])
            self.assertEqual({a["simulated"] for a in self.attempts()},{1},"a rehearsal never reads as real"); self.assertEqual([bool(r["real"]) for r in d["reviews"] if r["task"]==self.id],[False])
            self.assertEqual({(c["sign_in"],c["never"]) for c in self.came(before) if "request" in c},{("real",False)}); self.assertNotIn(SIGN_IN,json.dumps(self.api("overview")))

class Jobs(Standing,Worker):
    """GATE-1, GATE-3 and GATE-4: a whole job with a real server and worker."""
    def start(self,mode,rev=1,ok=True,test=None,seconds=None,gate_image=GATE,keys=None,pretend=True,wait=True):
        cmd = [sys.executable,str(HERE/"isolated.py"),self.id,str(rev),"--base",self.base,"--repo",str(self.repo),"--protect","test_followup.py","--box",BOX,"--gate",gate_image,
               *(["--stand-in",json.dumps(self.pretend if pretend is True else pretend)] if pretend else []),"--test",json.dumps(test or [sys.executable,"-B","test_followup.py"]),"--ttl",str(seconds or 30),
               "--provider","claude","--prompt","Stop duplicates","--effort","high","--fake",json.dumps([sys.executable,str(HERE/"fake_provider.py"),"claude",mode])]
        r = subprocess.Popen(cmd,env={**os.environ,"ATLAS_WORKER_TOKEN":self.token,"ATLAS_GATE_KEYS":self.keys if keys is None else keys},stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        if not wait: return r
        out,_ = r.communicate(timeout=120); self.assertEqual(r.returncode==0,ok,out); self.assertNotIn(SIGN_IN,out); return out
    @classmethod
    def setUpClass(cls): super().setUpClass(); cls.api("providers/claude/switch",revision=1,enabled=True)
    def setUp(self): super().setUp(); self.token = self.api("identities",name=self.id,scopes=["worker"])["token"]
    def tearDown(self): self.assertEqual(left(),[],"No container or folder may be left"); self.assertEqual(len(self.git("worktree","list").splitlines()),1)
    def result(self,n=1): return self.api(f"tasks/{self.id}/attempts/{n}/result")
    def test_a_job_is_done_through_the_gateway_and_its_test_gets_none(self):
        self.api("tasks",id=self.id,title="x"); before = len(self.came())
        self.start("call-ok",test=["sh","-c","ls /run/gate; env | grep -i -e proxy -e OAUTH; ls /sys/class/net; python3 -B test_followup.py"])
        r = self.result(); log = r["log"]; work,test = log.split("$ test")
        self.assertEqual(self.attempts()[-1]["outcome"],"passed"); self.assertIn("Ran in a sandbox with a gateway to its provider",work); self.assertIn("Gateway: 1 request to api.anthropic.com:443 allowed, 53 bytes read, for pretend",work)
        self.assertIn("No such file",test); self.assertNotIn("PROXY",test.upper()); self.assertNotIn("OAUTH",test); self.assertNotIn("eth0",test)
        self.assertEqual([(c["sign_in"],c["never"]) for c in self.came(before) if "request" in c],[("real",False)]); self.assertNotIn(SIGN_IN,json.dumps(r)+json.dumps(self.api("overview")))
    def test_without_a_gateway_the_same_program_reaches_nobody(self):
        self.api("tasks",id=self.id,title="x")
        r = subprocess.run([sys.executable,str(HERE/"isolated.py"),self.id,"1","--base",self.base,"--repo",str(self.repo),"--box",BOX,"--test",json.dumps(["true"]),"--provider","claude",
            "--fake",json.dumps([sys.executable,str(HERE/"fake_provider.py"),"claude","call-ok"])],env={**os.environ,"ATLAS_WORKER_TOKEN":self.token},capture_output=True,text=True,timeout=120)
        self.assertEqual(self.attempts()[-1]["outcome"],"failed",r.stdout+r.stderr); self.assertIn("The provider did not answer",self.result()["log"])
    def test_signed_in_by_a_token_counts_only_behind_a_gateway(self):
        # GATE-7 through the worker and the checker. Behind a gateway the pretend program says "by a token", as the real one does, so every other job of this class needs that accepted too.
        self.api("tasks",id=self.id,title="x"); fake = lambda mode:[sys.executable,str(HERE/"fake_provider.py"),"claude",mode]
        self.assertEqual(checker.ask("claude",fake("call-check"),"Tidy",'+"""why"""\n',image=BOX,way=self.way)[0],"approved")
        self.assertRaisesRegex(checker.Paused,"not signed in with a subscription",checker.ask,"claude",fake("token"),"Tidy",'+"""why"""\n',image=BOX)
        self.assertRaisesRegex(checker.Paused,"not signed in with a subscription",checker.ask,"claude",fake("token"),"Tidy",'+"""why"""\n',image=BOX,way=contextlib.nullcontext)      # a way that gives no gateway is none
        self.start("call-ok"); self.assertEqual(self.attempts()[-1]["outcome"],"passed")
        r = subprocess.run([sys.executable,str(HERE/"isolated.py"),self.id,"3","--base",self.base,"--repo",str(self.repo),"--box",BOX,"--test",json.dumps(["true"]),"--provider","claude","--fake",json.dumps(fake("token"))],
            env={**os.environ,"ATLAS_WORKER_TOKEN":self.token},capture_output=True,text=True,timeout=120)
        try: self.assertNotEqual(r.returncode,0); self.assertIn("claude is not signed in with a subscription",r.stdout+r.stderr); self.assertEqual(len(self.attempts()),1)
        finally: self.api("providers/claude/resume",revision=next(p for p in self.api("overview")["providers"] if p["name"]=="claude")["revision"])      # for the other jobs of this class
    def test_nothing_is_claimed_without_a_working_gateway_or_a_sign_in(self):
        self.api("tasks",id=self.id,title="x")
        with tempfile.TemporaryDirectory() as empty:
            for why,more in (("nothing starts",dict(gate_image="atlas-gate-that-is-not-there")),("no usable sign-in",dict(keys=empty)),("for the provider's own program",dict(pretend=False)),
                             ("stand-in does not answer",dict(pretend={**self.pretend,"proxy":"http://no-such-stand-in:3128"})),("leads nowhere else",dict(pretend={**self.pretend,"network":"bridge"}))):
                with self.subTest(why): self.assertIn(why,self.start("call-ok",ok=False,**more)); self.assertEqual(self.attempts(),[])
        r = subprocess.run([sys.executable,str(HERE/"isolated.py"),self.id,"1","--repo",str(self.repo),"--gate",GATE,"--test","[]","--work",'["true"]'],env={**os.environ,"ATLAS_WORKER_TOKEN":self.token,"ATLAS_GATE_KEYS":self.keys},capture_output=True,text=True)
        self.assertIn("needs --box and --provider",r.stderr); self.assertEqual(self.attempts(),[])
    def busy(self):
        boxes = d("ps","-q","--filter","label="+box.label()).stdout.split()
        return bool(self.attempts()) and len(d("ps","-q","--filter","label="+gate.label()).stdout.split())==1 and len(boxes)==1 and "fake_provider" in d("top",boxes[0]).stdout
    def wait(self,true,why):
        for _ in range(1200):
            if true(): return
            time.sleep(.05)
        self.fail(why)
    def test_a_stop_ends_the_gateway_with_the_sandbox(self):
        self.api("tasks",id=self.id,title="x"); p = self.start("call-hang",wait=False,seconds=5); self.wait(self.busy,"The job did not start")
        self.api(f"tasks/{self.id}/cancel",revision=2); self.assertIn("Atlas ended this run",p.communicate(timeout=20)[0]); self.assertEqual(left(),[])
    def test_a_killed_worker_leaves_no_gateway_behind(self):
        self.api("tasks",id=self.id,title="x"); p = self.start("call-hang",wait=False,seconds=5); self.wait(self.busy,"The job did not start")
        os.kill(p.pid,signal.SIGKILL); p.communicate()
        # Also those that have ended (-a): Docker lists one for a moment longer while it removes it, and the sweep leaves the folder of a listed one alone.
        self.wait(lambda:not d("ps","-aq","--filter","label="+gate.label()).stdout.split()+d("ps","-aq","--filter","label="+box.label()).stdout.split(),"The gateway or the sandbox outlived the worker")
        with patch.object(gate,"LEFT",-1): gate.Gate(GATE,gate.ROUTES["claude"],SIGN_IN,self.pretend).sweep()      # its folder goes with a later gateway. Here at once, with the wait set aside
        self.api(f"tasks/{self.id}/cancel",revision=2); isolated.tidy(self.repo)
    # TEAM-1 to TEAM-3, TEAM-6, TEAM-8 and TEAM-9: the loop itself, with a sandbox and a gateway for every step.
    def test_the_loop_hands_out_the_gateway_and_leaves_nothing_behind(self):
        import asking, loop, projects_here, sample_work, ways
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ,ATLAS_PROJECTS=folder+"/projects.json",ATLAS_GATE_KEYS=self.keys):
            Path(folder,"projects.json").write_text(json.dumps({"sample":{"from":str(sample_work.make(folder+"/source")),"folder":folder+"/copies","tests":{"unit":["python3","-B","test_followup.py"]},"protect":["test_followup.py"]}})); copy = projects_here.refresh("sample")[0].copy
            for id in ("dev","checker"): self.api("crew",id=id,name=id.title(),duty="x",part="staff",provider="claude"); self.api(f"crew/{id}/switch",revision=1,enabled=True)
            self.api("crew/dev/versions",revision=2,instructions="Keep it short",model="sonnet"); self.api("tasks",id=self.id,title="Sort it",agent="dev",trial=1,project="sample",test="unit",details="First.\nSecond.",needs_review=True,retry_wait=1)
            read,review = (self.api("identities",name=self.id+n,scopes=s)["token"] for n,s in (("-loop",["read"]),("-judge",["read","review"])))
            way = ways.chosen([],BOX,GATE,self.pretend); before = len(self.came()); l = loop.Loop(loop.Atlas(self.base,read),None,self.token,review,["call-hang","call-corrected"],ttl=5,box=BOX,way=way); l.c.checks = "call-check"
            # Killed in the middle: the worker is gone at once, and the next turns do the job once.
            first = []; t = threading.Thread(target=lambda:first.append(self.quietly(l.turn)),daemon=True); t.start(); self.wait(self.busy,"The job did not start"); mine = d("top",d("ps","-q","--filter","label="+box.label()).stdout.split()[0]).stdout; self.assertIn("--model sonnet",mine)
            mine = subprocess.run(["pgrep","-P",str(os.getpid()),"-f","isolated.py"],capture_output=True,text=True).stdout.split(); self.assertEqual(len(mine),1); os.kill(int(mine[0]),signal.SIGKILL); t.join(30)
            self.wait(lambda:not d("ps","-q","--filter","label="+box.label()).stdout.split()+d("ps","-q","--filter","label="+gate.label()).stdout.split(),"The sandbox or the gateway outlived its worker")
            steps = []; end = time.monotonic()+90; l.failed.clear(); l.modes = ["call-corrected"]      # the killed run was no try, so the pretend AI would hang again
            while time.monotonic()<end and next(t for t in self.api("overview")["tasks"] if t["id"]==self.id)["review"]!="approved": steps.append(self.quietly(l.turn)); time.sleep(.5)
            tries = self.attempts(); self.assertEqual([a["outcome"] for a in tries],["interrupted","passed"],[steps[-3:],self.result(2)["log"][-2500:]]); self.assertEqual({a["simulated"] for a in tries},{1})
            log = self.result(2)["log"]; self.assertIn("allowed, ",log); self.assertIn("for claude-sonnet-5",log); self.assertIn("More about the job",log)
            self.assertEqual({c["sign_in"] for c in self.came(before) if "request" in c},{"real"}); self.assertEqual(len(isolated.git(copy,"worktree","list").splitlines()),1)
            got = asking.ask(way.fake("claude","call-advise"),"You advise.","Which order?","fable",BOX,way.gateway("claude","fable")); self.assertEqual((got["outcome"],got["model"]),("answered","fable"),got); self.assertIn("You advise.\n\nWhich order?",got["text"])
            with patch.object(gate,"LEFT",-1): gate.Gate(GATE,gate.ROUTES["claude"],SIGN_IN,self.pretend).sweep()
    def quietly(self,do):
        try: return do()
        except Exception as e: return f"{type(e).__name__}: {e}"
    # The tests of the base class run in its own file.
    for name in [n for n in dir(Worker) if n.startswith("test_")]: locals()[name] = None
    del name

for name in [n for n in dir(Worker) if n.startswith("test_")]: setattr(Working,name,None); setattr(Whole,name,None)      # as in Jobs
del Worker,Standing,name
if __name__=="__main__": unittest.main()
