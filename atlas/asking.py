"""Give one advisor's question, or what a Product Owner reads, to Claude's program and take its answer (ADVISE-01, OWNER-01).

The text goes to the program on its input, exactly as Atlas keeps and shows it. The program starts in an empty folder without a
single tool, so it can read, change and look up nothing. What comes back is only text: this module carries nothing out.
"""
import contextlib, re, tempfile
from pathlib import Path
import checker
from box import Box
from providers import PROVIDERS, Off, program

SECONDS = 840      # less than Atlas waits for an answer (advisors.LONGEST)
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,79}")      # as chat.Model
MOST = 40_000      # characters of an answer that Atlas takes

def ask(fake,about,text,model,image=None,way=None,effort=None,over=lambda:None,still=lambda:None,early="failed"):
    """How the question ended, as advisors.Give takes it. pause is there when Claude must stop for everybody, as something would cost money.
    still: why the text may not leave after all, asked once, right before it goes. early: how a try ends that broke off before that."""
    if way and not image: raise Off("A gateway is for a program in a sandbox, so the question needs a sandbox image too")
    chosen,start = PROVIDERS["claude"],program("claude",fake,gated=bool(way)); left = False
    try:
        with tempfile.TemporaryDirectory(prefix="atlas-ask-") as folder:
            folder = Path(folder); (folder/"home").mkdir(); (folder/"work").mkdir()
            with (way() if way else contextlib.nullcontext()) as g, (Box(image,g) if image else contextlib.nullcontext()) as box:
                if fake is None and g is None: raise Off("Claude's own program runs only in a sandbox with a gateway")
                if fake is not None and g is not None and g.pretend is None: raise Off("A gateway that leads to the provider itself is for the provider's own program")
                said,code = checker.run([*start,*chosen.sign_in[1:]],folder,20,checker.subprocess.STDOUT,box,over=over)
                if not chosen.included(code,said,gated=g is not None): return dict(outcome=early,text=(why := "Claude is not signed in with a subscription"),pause=dict(reason="billing",detail=why))
                if why := over() or still(): raise checker.Stopped(why)
                left = True      # from here on it may have used the allowance
                said,code = checker.run([*start,*chosen.command(None,tools="",model=model,effort=effort)[1:]],folder,SECONDS,box=box,told=f"{about}\n\n{text}",over=over)
    except checker.Stopped as e: return dict(outcome="unclear" if left else "unsent",text=f"No answer came: {e}"[:300])      # unsent: the text never went, so nothing counts
    except (checker.NoVerdict,Off,OSError) as e: return dict(outcome="unclear" if left else early,text=f"No answer came: {e}"[:300])
    seen = chosen.read(code,said); answer = "".join(x for x in chosen.said(said) if x.isprintable() or x in "\n\t").strip()
    if seen.state=="quota": return dict(outcome="limit",text=seen.detail,resets_at=seen.resets_at if isinstance(seen.resets_at,(int,float)) and 0<=seen.resets_at<=1e11 else None)      # an odd time may not cost the pause
    if seen.state=="billing": return dict(outcome="failed",text=seen.detail,pause=dict(reason="billing",detail=seen.detail))
    if seen.state!="ok": return dict(outcome="failed",text=seen.detail)
    if not checker.whole(said) or not answer: return dict(outcome="unclear",text="The answer arrived damaged or empty")
    return dict(outcome="answered",text=answer if len(answer)<=MOST else answer[:MOST-30]+"\n\n(The rest was cut off.)",model=next((m for m in (seen.model,model) if m and NAME.fullmatch(m)),"unknown"))      # an odd name may not cost the answer
