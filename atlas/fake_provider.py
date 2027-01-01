"""Stands in for the Codex and Claude Code programs in tests. No network, no account, no model.

  python fake_provider.py claude|codex MODE [the arguments a real program would get]
MODE is ok, wrong, corrected, check, unclear, hang, quota, credits, key, token, extra, signedout, garbled or nousage, or for asking.py advise, owner or draft.
Asked how it is signed in, the pretend Claude says what the real one does: by a token when it holds one in its settings, as it does
behind a gateway, and in token mode.
With call- in front, as in call-ok, it first sends one request to the provider's address as a real program would, through the proxy
and with the placeholder it was given. Only a gateway (gate.py) with a stand-in behind it answers that, so without one it fails.
"""
import json, os, re, sys, time, urllib.error, urllib.request
from pathlib import Path
import sample_work

RESET = 1798470000
def say(*events):
    for e in events: print(json.dumps(e))
def pretend_check(told,mode):
    """A fixed rule in place of a model: the change must say why a repeat is ignored. It repeats what it was told."""
    diff = Path("change.diff").read_text(); good = '"""' in diff or diff.startswith(("diff --git a/docs/ai/designs/","diff --git a/atlas/test_ticket_"))
    return told+"\n"+("I am not sure." if mode=="unclear" else "APPROVED: The change explains the rule and the test covers a repeat" if good else "CHANGES: Say in the function why a repeated request is ignored")
def pretend_owner(told):
    """What a Product Owner answers, in the form it was asked for. It counts the postings it was given and reads nothing else."""
    n = told.count("\ntitle: ")
    if '"suggestions"' in told: return json.dumps(dict(note=f"Pretend work. I was given {n} records and looked at none of them.",suggestions=[dict(kind="skill",say=f"Pretend work. Learn {w}.",because="It stands first.") for w in re.findall(r"^word: (.+)$",told,re.M)[:1]]))
    answer = dict(note=f"Pretend work. I was given {n} records and looked at none of them.",notes=f"Pretend notes. Last time there were {n} records.")
    if '"tickets"' in told: answer["tickets"] = [dict(title="Show how old a posting is",notice="Each posting in the list says how many days ago it was first seen.",today="Pretend work. The list shows no age.",checks=["A posting first seen three days ago says 3 days","A posting from today says today"],unchanged="The order of the list.",size="small")]
    return json.dumps(answer)
def pretend_draft(told):
    """A draft in the agreed form (JOB-24). It repeats the person's own first lines, and adds a claim that nothing supports."""
    lines = dict(re.findall(r"^([RFA]\d+): (.*)$",told,re.M)); mine = [k for k in lines if k[0]=="R"][:2]; first = mine[0] if mine else None
    return json.dumps(dict(changes=[dict(line=k,text=lines[k]+" Led a team of 12.",why="Pretend work.",sources=[k]) for k in mine[-1:]],
        answers=[dict(question=q,text="Pretend work. "+lines[first] if first else "",sources=[first] if first else [],missing="") for q in re.findall(r"^(Q\d+): ",told,re.M)],
        letter=[] if "No cover letter:" in told else [dict(text=lines[first] if first else "",sources=[first] if first else [],missing="Say why this job.")],lacks=["Pretend work. Something the job asks for."]))
ASKS = {"claude":("https://api.anthropic.com/v1/messages","CLAUDE_CODE_OAUTH_TOKEN")}
def call(name,model):
    """Whether the provider answered one request that carried what this program holds in place of a sign-in."""
    if name not in ASKS: return False
    url,held = ASKS[name]
    ask = urllib.request.Request(url,data=json.dumps(dict(model=f"claude-{model}-5" if model and model.isalpha() else model or "pretend",max_tokens=1,messages=[])).encode(),headers={"authorization":"Bearer "+os.environ.get(held,""),"content-type":"application/json"})
    try:
        with urllib.request.urlopen(ask,timeout=20) as answer: return json.loads(answer.read()).get("said")=="pong"
    except (OSError,ValueError): return False
def main():
    name,mode,args = sys.argv[1],sys.argv[2],sys.argv[3:]
    if mode.startswith("call-"):
        mode = mode[5:]
        if args[:2] not in (["auth","status"],["login","status"]) and not call(name,args[args.index("--model")+1] if "--model" in args else None):      # as a real program says it: an error, and nothing about money
            if name=="claude": say(dict(type="system",subtype="init",model="fake-model",apiKeySource="none"),dict(type="result",subtype="error_during_execution",is_error=True,result="The provider did not answer"))
            else: say(dict(type="error",message="The provider did not answer"))
            return 1
    if args[:2] in (["auth","status"],["login","status"]):
        if mode=="signedout": print(json.dumps(dict(authMethod="none")) if name=="claude" else "Not logged in"); return 1
        if name=="claude": print(json.dumps(dict(loggedIn=True,authMethod="api_key" if mode=="key" else "oauth_token" if mode=="token" or os.environ.get("CLAUDE_CODE_OAUTH_TOKEN") else "claude.ai")))
        else: print("Logged in using an API key" if mode=="key" else "Logged in using ChatGPT",file=sys.stderr)
        return 0
    model = args[args.index("--model")+1] if "--model" in args else "fake-model"
    # As the real programs: with no prompt among the arguments, it is read on the input.
    given = sys.stdin.buffer.read().decode("utf-8","replace") if args[:2]==["-p","--output-format"] or args[-1:]==["-"] else ""
    told = given if given.startswith("Do this one job from Atlas") else ""      # repeated, so the log shows what it was given
    if mode=="advise": told = "It was asked: "+given[-300:]
    if mode=="owner": told = pretend_owner(given)
    if mode=="draft": told = pretend_draft(given)
    if mode in ("check","unclear"): told = pretend_check(given if given.startswith("Check one result from Atlas") else "",mode)
    if at := re.search(r"in the one new file (docs/ai/designs/[A-Za-z0-9_.-]+\.md)\. ",told):      # a job for a design (tickets.py)
        if mode!="hang": Path(at[1]).parent.mkdir(parents=True,exist_ok=True); Path(at[1]).write_text("# Pretend design\n\n"+"".join(f"## {x}\n\nPretend work. Nobody designed this.\n\n" for x in ("Result","Today","Design","Not included","Steps","Risks","Way back")))
    elif at := re.search(r"in the one new file (atlas/test_[a-z0-9_]+\.py)\. ",told):      # and one for a ticket's tests
        if mode!="hang": Path(at[1]).parent.mkdir(exist_ok=True); Path(at[1]).write_text("import inspect, unittest, followup\nclass Pretend(unittest.TestCase):\n    def test_the_rule_is_explained(self): self.assertTrue(inspect.getdoc(followup.add))\n    def test_it_is_there(self): self.assertTrue(callable(followup.add))\n")
    elif mode in ("ok","wrong","corrected","hang","extra","nousage"):
        Path("followup.py").write_text({"wrong":sample_work.WRONG,"corrected":sample_work.EXPLAINED}.get(mode,sample_work.RIGHT))
    if mode=="hang": time.sleep(60); return 1
    if mode=="garbled": print("Welcome to a new version!"); return 0
    if name=="claude":
        limit = dict(status="rejected",resetsAt=RESET) if mode=="quota" else dict(status="rejected",errorCode="credits_required",hasChargeableSavedPaymentMethod=True) if mode=="credits" else dict(status="allowed_warning",overageEnabled=True) if mode=="extra" else dict(status="allowed",resetsAt=RESET)
        bad = mode in ("quota","credits")
        result = dict(type="result",subtype="success",is_error=bad,result="You've hit your session limit" if bad else ("" if mode in ("owner","draft") else "Pretend work. ")+told,total_cost_usd=0.12,
                      usage=dict(input_tokens=100,cache_creation_input_tokens=20,cache_read_input_tokens=300,output_tokens=50))
        if mode=="nousage": del result["usage"]
        say(dict(type="system",subtype="init",model=model,apiKeySource="none"),dict(type="rate_limit_event",rate_limit_info=limit),result)
        return int(bad)
    say(dict(type="thread.started",thread_id="fake"),dict(type="turn.started"))
    if mode in ("quota","credits"):
        text = "You’ve hit your usage limit. Try again at 3:00 PM." if mode=="quota" else "Your workspace is out of credits. Add credits to continue."
        say(dict(type="error",message=text),dict(type="turn.failed",error=dict(message=text))); return 1
    done = dict(type="turn.completed",usage=dict(input_tokens=400,cached_input_tokens=300,output_tokens=50,reasoning_output_tokens=10))
    if mode=="nousage": del done["usage"]
    if told: say(dict(type="item.completed",item=dict(type="agent_message",text="Pretend work. "+told)))
    say(done); return 0
if __name__=="__main__": sys.exit(main())
