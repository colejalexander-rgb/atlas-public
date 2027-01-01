"""One interface for Codex and Claude Code. A provider's own program runs only where REAL names it, and only in a sandbox
with a gateway (gate.py, GATE-03). Everywhere else only fake_provider.py can run. Allowing a real one is a reviewed code change,
not a setting.

Each adapter answers the same questions: how to check the sign-in, how to ask for work, and what came back.
Work pauses unless the output positively shows it was covered by a subscription. The formats follow the
programs' own documentation as of December 2026 and have never been tried against a real account.
"""
import json, os, re
from dataclasses import dataclass
from pathlib import Path

class Off(Exception): pass

@dataclass(frozen=True)
class Run:
    state:str   # ok, failed, quota or billing
    detail:str
    resets_at:float|None=None
    model:str|None=None
    fresh_tokens:int|None=None
    cached_tokens:int|None=None
    output_tokens:int|None=None

def plain(prompt):
    """A prompt that starts with a dash could be read as an option, such as one that turns safety off."""
    if prompt.lstrip().startswith("-"): raise Off("A prompt may not start with a dash")
    return prompt
LIMIT = re.compile(r"hit your .{0,40}limit|usage limit",re.I)
MONEY = re.compile(r"credit|spend limit|budget|billing|payment|api key",re.I)

def fits(name,model):
    """Whether a model's name is one of this provider's. It is a word or a full name, never an option."""
    return bool(PROVIDERS[name].models.fullmatch(model or ""))
def asked(name,model):
    """A pattern for what the program may ask its provider for when it is started with this model. A short name stands for the
    newest of its kind, and a full name for itself."""
    if not fits(name,model): raise Off(f"{str(model)[:80]!r} is not a model of {name}")
    short = PROVIDERS[name].short
    return short.format(model) if model.isalpha() and short else re.escape(model)

def events(text):
    out = []
    for line in text.split("\n"):      # JSON may hold other line breaks as they are, so only this one ends an event
        try: e = json.loads(line)
        except (ValueError,RecursionError): continue
        if isinstance(e,dict): out.append(e)
    return out
def whole(text):
    """Whether every line is an event. One that was cut off could have changed the answer."""
    return len(events(text))==sum(bool(line.strip()) for line in text.split("\n"))
def counts(usage,*names):
    values = [usage.get(n) if isinstance(usage,dict) else None for n in names]
    return values if all(type(v) is int and v>=0 for v in values) else None
def moment(value):
    """A time as Atlas takes it, or None. An odd one may not cost the pause that it came with."""
    return value if type(value) in (int,float) and 0<=value<=1e11 else None
def stopped(text,resets_at=None):
    """Classify a refusal. Anything about money comes first, because it must never be retried."""
    if MONEY.search(text): return Run("billing","The provider asked for credits or a different way to pay")
    if LIMIT.search(text): return Run("quota","The subscription's allowance is used up",resets_at)

class Claude:
    name,sign_in = "claude",("claude","auth","status")
    models,short = re.compile(r"fable|opus|sonnet|haiku|claude-[a-z0-9]+(-[a-z0-9]+){0,6}"),r"claude-{}-[0-9]+(-[0-9]+){{0,2}}"
    keys = ("ANTHROPIC_API_KEY","ANTHROPIC_AUTH_TOKEN","CLAUDE_CODE_USE_BEDROCK","CLAUDE_CODE_USE_VERTEX","CLAUDE_CODE_USE_FOUNDRY")
    def included(self,code,text,gated=False):
        """Whether the program is signed in the way a subscription is. Behind a gateway it holds a placeholder, and all it can say is that
        it has a token (Claude Code 2.1.358). What the real sign-in is, a subscription's or a paid key, the program cannot know there: that
        is for whoever fills the gateway's file, and the account's usage page shows it. read() only tells what the program itself holds."""
        try: return code==0 and json.loads(text).get("authMethod") in (("claude.ai","oauth_token") if gated else ("claude.ai",))
        except (ValueError,AttributeError): return False
    def command(self,prompt,effort=None,look=False,model=None,tools=None):
        """look is for a check: the program may read its folder and nothing else. With tools empty it has none at all. Without a prompt it reads one on its input."""
        return ["claude","-p",*([plain(prompt)] if prompt is not None else []),"--output-format","stream-json","--verbose",*(["--permission-mode","dontAsk","--tools","","--strict-mcp-config"] if tools=="" else ["--permission-mode","dontAsk","--tools","Read","--allowedTools","Read","--strict-mcp-config"] if look else ["--permission-mode","acceptEdits"]),"--no-session-persistence",*(["--model",model] if model else []),*(["--effort",effort] if effort else [])]
    def said(self,text):
        """The program's own last words."""
        return next((str(e.get("result") or "") for e in reversed(events(text)) if e.get("type")=="result"),"")
    def read(self,code,text):
        seen = events(text)
        first = next((e for e in seen if e.get("type")=="system" and e.get("subtype")=="init"),{})
        limits = [e.get("rate_limit_info") or {} for e in seen if e.get("type")=="rate_limit_event"]
        last = next((e for e in reversed(seen) if e.get("type")=="result"),None)
        if any(x.get("errorCode")=="credits_required" for x in limits): return Run("billing","The allowance is used up and only paid credits would continue")
        if any(x.get("overageEnabled") for x in limits): return Run("billing","Extra paid usage is switched on for this account")
        if first.get("apiKeySource")!="none": return Run("billing","The output does not show that the subscription paid for this")
        for x in limits:
            if x.get("status")=="rejected": return Run("quota","The subscription's allowance is used up",moment(x.get("resetsAt")))
        if last is None: return Run("failed",f"Claude Code stopped with exit {code} and no result")
        if last.get("api_error_status")==401: return Run("billing","Claude did not take the sign-in. Make a new one, then resume Claude in Atlas")      # it pauses like billing: only a person can put it right
        if last.get("is_error") or code: return stopped(str(last.get("result"))) or Run("failed",f"Claude Code reported an error, exit {code}")
        n = counts(last.get("usage"),"input_tokens","cache_creation_input_tokens","cache_read_input_tokens","output_tokens")
        if n is None: return Run("billing","The output does not say how much was used")
        return Run("ok","Finished",None,first.get("model"),n[0]+n[1],n[2],n[3])

class Codex:
    name,sign_in = "codex",("codex","login","status")
    models,short = re.compile(r"gpt-[a-z0-9]+([.-][a-z0-9]+){0,6}"),None
    keys = ("OPENAI_API_KEY","CODEX_API_KEY","CODEX_ACCESS_TOKEN")
    def included(self,code,text,gated=False): return code==0 and text.strip()=="Logged in using ChatGPT"
    def command(self,prompt,effort=None,look=False,model=None):
        return ["codex","exec","--json","--ephemeral","--sandbox",*(["read-only","--skip-git-repo-check"] if look else ["workspace-write"]),*(["--model",model] if model else []),*(["-c",f"model_reasoning_effort={effort}"] if effort else []),"-" if prompt is None else plain(prompt)]
    def said(self,text):
        items = [e.get("item") for e in events(text) if e.get("type")=="item.completed"]
        return next((str(i.get("text") or "") for i in reversed(items) if isinstance(i,dict) and i.get("type")=="agent_message"),"")
    def read(self,code,text):
        seen = events(text)
        errors = " ".join(str(e.get("message") or (e.get("error") or {}).get("message")) for e in seen if e.get("type") in ("error","turn.failed"))
        if errors or code: return stopped(errors) or Run("failed",f"Codex reported an error, exit {code}")
        turns = [counts(e.get("usage"),"input_tokens","cached_input_tokens","output_tokens") for e in seen if e.get("type")=="turn.completed"]
        if not turns or None in turns: return Run("billing","The output does not say how much was used")
        total,cached,output = (sum(t[i] for t in turns) for i in range(3))
        return Run("ok","Finished",None,None,max(0,total-cached),cached,output)

PROVIDERS = {p.name:p for p in (Claude(),Codex())}

REAL = {"claude":"claude"}      # the providers whose own program may run, and what it is called in its sandbox image (box-claude.Dockerfile)

def program(name,fake,gated=False):
    """The command to run: fake_provider.py in place of the provider's own program, or with no fake that program itself.
    gated says the caller runs it in a sandbox with a gateway. Nothing real runs anywhere else."""
    found = [k for k in PROVIDERS[name].keys if os.getenv(k)]
    if found: raise Off(f"{found[0]} is set, so work could be billed. Remove it first")
    if fake is None:
        if name not in REAL: raise Off(f"{name}'s own program is switched off in this version. Only fake_provider.py can run for it")
        if not gated: raise Off(f"{name}'s own program runs only in a sandbox with a gateway. See ACTIVATION.md")
        return [REAL[name]]
    stand_in = Path(__file__).resolve().parent/"fake_provider.py"
    if not (isinstance(fake,list) and len(fake)>1 and all(isinstance(x,str) for x in fake)
            and Path(fake[0]).name.startswith("python") and Path(fake[1]).resolve()==stand_in):
        raise Off("That is not fake_provider.py. Only fake_provider.py can run in place of a provider's program")
    return list(fake)
