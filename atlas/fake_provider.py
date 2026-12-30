"""Stands in for the Codex and Claude Code programs in tests. No network, no account, no model.

  python fake_provider.py claude|codex MODE [the arguments a real program would get]
MODE is ok, wrong, corrected, check, unclear, hang, quota, credits, key, extra, signedout, garbled or nousage.
"""
import json, os, sys, time
from pathlib import Path
import sample_work

RESET = 1798470000
def say(*events):
    for e in events: print(json.dumps(e))
def pretend_check(told,mode):
    """A fixed rule in place of a model: the change must say why a repeat is ignored. It repeats what it was told."""
    good = '"""' in Path("change.diff").read_text()
    return told+"\n"+("I am not sure." if mode=="unclear" else "APPROVED: The change explains the rule and the test covers a repeat" if good else "CHANGES: Say in the function why a repeated request is ignored")
def main():
    name,mode,args = sys.argv[1],sys.argv[2],sys.argv[3:]
    if args[:2] in (["auth","status"],["login","status"]):
        if mode=="signedout": print(json.dumps(dict(authMethod="none")) if name=="claude" else "Not logged in"); return 1
        if name=="claude": print(json.dumps(dict(loggedIn=True,authMethod="api_key" if mode=="key" else "claude.ai")))
        else: print("Logged in using an API key" if mode=="key" else "Logged in using ChatGPT",file=sys.stderr)
        return 0
    told = max((x for x in args if x.startswith("Do this one job from Atlas")),default="",key=len)      # repeated, so the log shows what it was given
    if mode in ("check","unclear"): told = pretend_check(max((x for x in args if x.startswith("Check one result from Atlas")),default="",key=len),mode)
    if mode in ("ok","wrong","corrected","hang","extra","nousage"):
        Path("followup.py").write_text({"wrong":sample_work.WRONG,"corrected":sample_work.EXPLAINED}.get(mode,sample_work.RIGHT))
    if mode=="hang": time.sleep(60); return 1
    if mode=="garbled": print("Welcome to a new version!"); return 0
    if name=="claude":
        limit = dict(status="rejected",resetsAt=RESET) if mode=="quota" else dict(status="rejected",errorCode="credits_required",hasChargeableSavedPaymentMethod=True) if mode=="credits" else dict(status="allowed_warning",overageEnabled=True) if mode=="extra" else dict(status="allowed",resetsAt=RESET)
        bad = mode in ("quota","credits")
        result = dict(type="result",subtype="success",is_error=bad,result="You've hit your session limit" if bad else "Pretend work. "+told,total_cost_usd=0.12,
                      usage=dict(input_tokens=100,cache_creation_input_tokens=20,cache_read_input_tokens=300,output_tokens=50))
        if mode=="nousage": del result["usage"]
        say(dict(type="system",subtype="init",model="fake-model",apiKeySource="none"),dict(type="rate_limit_event",rate_limit_info=limit),result)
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
