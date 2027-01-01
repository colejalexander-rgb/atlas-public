"""Whether a test really ran to its end (PROOF-01). Exit code 0 alone does not say so: the job's own code runs inside the test and can end it early.

It reads what the test program prints when it is done. Code that prints a false ending on purpose passes here, and so does an early end after
another whole run in the same output, so whoever reviews still reads the change. isolated.py runs this file as a program of its own, as a pattern can be slow.
"""
import json, re, sys

TAIL = 200_000      # characters at the end of the output that are looked at
COLOUR = re.compile(r"\x1b\[[0-9;]*m"); BROKEN = re.compile(r"^!{3,} .+ !{3,}$",re.M)      # how pytest says that it was ended before its last test
DOTS,LINES = re.compile(r"^([.sxu]+)\n-{70}\n\Z",re.M),re.compile(r"\.\.\. (?:ok|expected failure)$",re.M)      # unittest's own signs of tests that ran: the last line above its rule, or with -v a line for each
KNOWN = (re.compile(r"^Ran (\d+) tests? in \S+s\n+OK(?: \((?:.*\b)?skipped=(\d+).*\)| \(.*\))?$",re.M),      # unittest
         re.compile(r"^(?:=+ )?(\d+) passed(?:, .*)? in \S+s.*$",re.M))      # pytest
# What Python or a test program would load in place of its own part, from the folder that a test runs in. A project may well have a folder named test.
PARTS = (sys.stdlib_module_names|{"pytest","_pytest","pluggy","iniconfig","packaging","sitecustomize","usercustomize"})-{"test","this","antigravity"}
LOADED = (".py",".pyc",".so",".pyd")
SETTINGS = {"conftest.py","pytest.ini",".pytest.ini","pytest.toml",".pytest.toml","tox.ini","setup.cfg","pyproject.toml"}      # where pytest looks for what to run, in any folder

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
    end,least = COLOUR.sub("",output.replace("\r\n","\n"))[-TAIL:],said.get("least",1)
    seen = [m for p in ([re.compile(said["says"],re.M)] if said.get("says") else KNOWN) for m in p.finditer(end)]
    if not seen: return "The test ended without saying that its tests ran, so it is no pass"
    last = max(seen,key=lambda m:m.end())
    if last.re is KNOWN[1] and BROKEN.search(end): return "The test program was ended before its last test, so it is no pass"
    try:
        ran = int(last[1])
        # A skipped class or a skipped part of a test is counted as skipped and not as run, so the signs of single tests can show more.
        if last.re is KNOWN[0] and last[2]: ran = min(ran,max(ran-int(last[2]),sum(x.count(".")+x.count("x") for x in DOTS.findall(end[:last.start()])),len(LINES.findall(end[:last.start()]))))
    except (TypeError,ValueError): return "The test did not say how many tests ran, so it is no pass"
    return None if ran>=least else f"Only {ran} of at least {least} test{'s'[:least>1]} ran, so it is no pass"
FAILED = re.compile(r"^Ran (\d{1,7}) tests? in \S+s\n+FAILED \(([^()\n]+)\)$",re.M)
def failing(output):
    """Whether tests that were written before the work fail as they should: (why not, None) or (None, what they showed). Only unittest tells a failed check from an error (LINE-03)."""
    seen = list(FAILED.finditer(COLOUR.sub("",output.replace("\r\n","\n"))[-TAIL:]))
    if not seen: return "The tests ended without saying that they ran, so they show nothing",None
    ran,said = int(seen[-1][1]),dict(x.partition("=")[::2] for x in seen[-1][2].split(", "))
    if other := sorted(set(said)-{"failures"}): return f"Every test has to run and to end by its checks. These did not: {', '.join(f'{said[k]} {k}' for k in other)}",None
    return None,f"The tests run, and {said['failures']} failed checks in {ran} test{'s'[:ran>1]} show what is missing. The work comes next"
def refused(added,links=(),packages=()):
    """Why an added file makes the test say nothing, or None. links are the added paths that are one, as that can lead to a whole folder.
    A test may run in any folder, so every folder counts except packages, those that were one before the change."""
    for path in added:
        *above,last = path.split("/")
        if last in SETTINGS: return f"The worker added {path[:200]}, which can leave tests out, so the test says nothing. If it belongs in the project, add it yourself first"
        if last.split(".")[0]=="__init__" and last.endswith(LOADED) and above: *above,name = above
        elif last.endswith(LOADED) or path in links: name = last.split(".")[0]
        else: continue
        if name in PARTS and (not above or "/".join(above) not in packages): return f"The worker added {path[:200]}, which Python could take for a part of its own, so the test says nothing"

if __name__=="__main__":
    given = json.load(sys.stdin); print(json.dumps(missing(given["output"],given["said"])))
