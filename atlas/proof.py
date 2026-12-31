"""Whether a test really ran to its end (PROOF-01). Exit code 0 alone does not say so: the job's own code runs inside the test and can end it early.

It reads what the test program prints when it is done. Code that prints a false ending on purpose passes here, so whoever reviews still reads the change.
"""
import re, sys

TAIL = 4000      # characters at the end of the output that are looked at, so that a slow pattern stays cheap
KNOWN = (re.compile(r"^Ran (\d+) tests? in \S+s\n+OK(?: \((?:.*\b)?skipped=(\d+).*\)| \(.*\))?$",re.M),      # unittest
         re.compile(r"^(?:=+ )?(\d+) passed(?:, .*)? in \S+s.*$",re.M))      # pytest
# What Python or a test program would load in place of its own part, from the folder that the test runs in. A project may well have a folder named test.
PARTS = (sys.stdlib_module_names|{"pytest","_pytest","pluggy","iniconfig","packaging","sitecustomize","usercustomize"})-{"test","this","antigravity"}
LOADED = (".py",".pyc",".so",".pyd")

class Wrong(ValueError): """This is no proof that anybody can ask for."""
def asked(said):
    """What a test has to show, checked: {} for a test program that is known, or says, a pattern whose first group is the count, and least."""
    if not isinstance(said,dict) or set(said)-{"says","least"}: raise Wrong("A proof has only says and least")
    least,says = said.get("least",1),said.get("says")
    if type(least) is not int or not 1<=least<=1_000_000: raise Wrong("least is a number of tests, at least 1")
    if says is not None:
        if not isinstance(says,str) or not 1<=len(says)<=300: raise Wrong("says is a pattern of at most 300 characters")
        try: made = re.compile(says,re.M)
        except (re.error,OverflowError,RecursionError): raise Wrong("says is not a pattern that Python can read") from None
        if made.groups!=1: raise Wrong("says needs exactly one group, around the number of tests")
        if made.search(""): raise Wrong("says also fits an empty output, so it proves nothing")
    return said
def missing(output,said):
    """Why this output does not show that enough tests ran, or None."""
    end,least = output.replace("\r\n","\n")[-TAIL:],said.get("least",1)
    seen = [m for p in ([re.compile(said["says"],re.M)] if said.get("says") else KNOWN) for m in p.finditer(end)]
    if not seen: return "The test ended without saying that its tests ran, so it is no pass"
    last = max(seen,key=lambda m:m.end())
    try: ran = int(last[1])-int((last[2] if last.re.groups>1 else None) or 0)
    except (TypeError,ValueError): return "The test did not say how many tests ran, so it is no pass"
    return None if ran>=least else f"Only {ran} of at least {least} test{'s'[:least>1]} ran, so it is no pass"
def stand_in(added):
    """The first added file that Python would take for a part of itself or of the test program, or None."""
    for path in added:
        first,_,rest = path.partition("/"); name = first.split(".")[0]
        if name in PARTS and (first.endswith(LOADED) if not rest else rest.split(".")[0]=="__init__" and rest.endswith(LOADED)): return path
