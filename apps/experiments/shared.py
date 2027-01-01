"""What every income experiment shares: its limits, the mark of its rules, its records and one verdict (INCOME-03).

It reads nothing, stores nothing, and never goes online, buys, posts or sends anything. The caller hands over an
experiment and its records, both plain dictionaries. Money is in cents, except hourly_dollars, as in register.json.
"""
import hashlib, json, re
from collections import Counter
from datetime import date, datetime
import lab

LIMITS = ("records","passes","minutes","end_date")      # hourly_dollars is the only one that may be left out
RULES = ("round","question","limits","budget_dollars","continue_if","stop_if")
COUNTED = ("owner","atlas")      # who may enter a record that counts. Atlas means a program that read an approved source
WHO = (*COUNTED,"agent")
ROOM = {True:1,False:2}      # how many may be on paper at once: those that need the owner's time, and those that do not (INCOME-04)
ONLY_YOU = "every rule is met. Only the owner decides what follows"


def whole(value,least): return type(value) is int and value>=least
def number(value): return type(value) in (int,float) and 0<value<float("inf")
def called(record): return str(record.get("id") or "").strip()
def day(value):
    """A day written as 2026-12-30, or None."""
    if not isinstance(value,str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}",value): return None
    try: return date.fromisoformat(value)
    except ValueError: return None


def check(experiments):
    """What is wrong with a list of experiments, in words. The register's own rules hold for each of them too."""
    out = [text for e in experiments for text in lab.check([e])]
    ids = [e.get("id") for e in experiments]
    out += [f"{i}: the id is used twice" for i in sorted({str(i) for i in ids if i and ids.count(i)>1})]
    for yours,most in ROOM.items():
        if sum(e.get("stage")=="paper" and e.get("needs_owner",True)==yours for e in experiments)>most:
            out.append(f"Only {most} that {'needs' if yours else 'do not need'} the owner's time can be on paper at once")
    for e in experiments:
        name,limits = e.get("id") or "An experiment without an id",e.get("limits")
        if not isinstance(limits,dict): out.append(f"{name}: it has no limits"); continue
        def wrong(text): out.append(f"{name}: {text}")
        if unknown := sorted(set(limits)-{*LIMITS,"hourly_dollars"}): wrong(f"there is no limit called {', '.join(unknown)}")
        if not whole(limits.get("records"),1): wrong("say how many records finish it, at least 1")
        elif not whole(limits.get("passes"),1) or limits["passes"]>limits["records"]: wrong("the passes must be from 1 to the number of records")
        if not whole(limits.get("minutes"),1): wrong("limit the owner's minutes, at least 1")
        if not day(limits.get("end_date")): wrong("the end date must look like 2027-01-31")
        if "hourly_dollars" in limits and not number(limits["hourly_dollars"]): wrong("the hourly target must be more than 0, or left out")
    return out


def mark(experiment):
    """A short mark of the rules and the round. It changes when one of them does, and not with the name, the stage or the next step."""
    rules = {k:experiment.get(k) for k in RULES}
    return hashlib.sha256(json.dumps(rules,sort_keys=True).encode()).hexdigest()[:12]


def missing(record,hourly):
    """Why a record is not finished, in words. An empty list means that it counts."""
    out = list(record.get("problems") or [])
    if not called(record): out.append("It has no id")
    if not day(record.get("day")): out.append("The date is missing")
    if not str(record.get("source") or "").strip(): out.append("The source is missing")
    if record.get("by") not in WHO: out.append("Who entered it is missing")
    elif record["by"] not in COUNTED: out.append("An agent entered it, so it does not count")
    if type(record.get("passed")) is not bool: out.append("Whether it passed is missing")
    if hourly and type(record.get("left")) is not int: out.append("What is left after costs is missing")
    if not whole(record.get("spent",0),0): out.append("What was spent must be whole cents, 0 or more")
    return out


def verdict(experiment,records,today):
    """keep going, stop or promising, with the reason. Records count in the order given, up to the agreed number.

    A record has: id, rules (the mark it was made under), day, source, by, passed, left (cents after all costs),
    minutes (the owner's, spent finding out), later (more minutes that a pass would take), spent (cents really paid)
    and problems (what the experiment's own sums found missing).
    """
    if bad := check([experiment]): raise ValueError(". ".join(bad))
    records = list(records)
    if isinstance(today,datetime): today = today.date()
    if twice := sorted(i for i,n in Counter(map(called,records)).items() if i and n>1): raise ValueError(f"The same record is there twice: {', '.join(twice)}")
    limits,now = experiment["limits"],mark(experiment)
    need,enough,target = limits["records"],limits["passes"],limits.get("hourly_dollars")
    mine = [r for r in records if r.get("rules")==now]
    done = [r for r in mine if not missing(r,target)][:need]
    good = [r for r in done if r["passed"]]
    # Time and money count for every record of these rules, also a rejected or unfinished one.
    known = [r["minutes"] if whole(r.get("minutes"),0) else None for r in mine]
    unknown = [(called(r) or "a record without an id") for r,m in zip(mine,known) if m is None]
    minutes = sum(m or 0 for m in known)
    # Money is never forgiven by a change of rules, so every record counts here.
    spent = sum(r["spent"] for r in records if whole(r.get("spent"),0))
    unclear = [called(r) or "a record without an id" for r in records if not whole(r.get("spent",0),0)]
    unknown_later = [(called(r) or "a record without an id") for r in good if not whole(r.get("later",0),0)]
    out = dict(done=len(done),passes=len(good),minutes=minutes,spent=spent,left_out=len(records)-len(mine),hourly=None)
    if target:
        hours = minutes+sum(r.get("later",0) for r in good if whole(r.get("later",0),0))
        out["hourly"] = sum(r["left"] for r in good)*60//max(hours,1)      # no time at all counts as a minute: money made in none is not $0 an hour
    def say(answer,why):
        if out["left_out"]: why += f". {out['left_out']} made under other rules left out"
        return dict(out,answer=answer,why=why)
    if spent>experiment["budget_dollars"]*100: return say("stop",f"{lab.dollars(spent)} was spent, over the budget of ${experiment['budget_dollars']}")
    if len(good)+need-len(done)<enough: return say("stop",f"{enough} passes can no longer be reached")
    if len(done)<need:
        if minutes>=limits["minutes"]: return say("stop",f"the {limits['minutes']} minutes are used up")
        if today>day(limits["end_date"]): return say("stop",f"the end date, {limits['end_date']}, has passed")
        return say("keep going",f"{need-len(done)} more to finish")
    if target and out["hourly"]<target*100: return say("stop",f"{lab.dollars(out['hourly'])} an hour is below {lab.dollars(round(target*100))}")
    if unclear: return say("keep going",f"what was spent is unclear for {', '.join(unclear)}")
    if unknown: return say("keep going",f"the minutes are missing for {', '.join(unknown)}")
    if unknown_later: return say("keep going",f"the later minutes are missing for {', '.join(unknown_later)}")
    return say("promising",ONLY_YOU)


def arbitrage(entry):
    """The register's retail arbitrage entry in the shared form."""
    own = entry["limits"]
    return dict(entry,limits=dict(records=own["items"],passes=own["passes"],minutes=own["lookup_minutes"],
                                  hourly_dollars=own["hourly_dollars"],end_date=own["end_date"]))


def from_item(out,row,rules):
    """One looked-up item as a record: what lab.work_out answered, and the row it read."""
    when = (row.get("Date") or "").strip()
    for shape in ("%Y-%m-%d","%m/%d/%Y"):      # the two that lab.is_date takes
        try: when = datetime.strptime(when,shape).date().isoformat(); break
        except ValueError: pass
    return dict(id=out["id"],rules=rules,day=when,source=row.get("Sold price evidence"),by="owner",
                passed=out["passed"],left=out.get("left"),minutes=out["lookup"],later=out.get("handling",0),spent=0,problems=out["problems"])
