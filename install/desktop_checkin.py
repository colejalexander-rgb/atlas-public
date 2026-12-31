"""Tell an outside service every five minutes that this computer is on, so that silence sends the owner an email. ALERT-02.

  python install/desktop_checkin.py --print     says what it would send, and sends nothing
  python install/desktop_checkin.py             checks in once

Atlas cannot say that its own computer is off. Healthchecks.io can: it waits for the check-ins. A night off is no fault,
so what silence means depends on the hour of the last check-in:

  by day       "all is well", then "a job has started". The service expects its end within the check's grace time, so
               silence sends the email about 20 minutes later
  by night     "all is well" alone. Silence is then allowed for the check's whole period, 16 hours

The address is a secret: whoever has it can fake a check-in. It is never printed, logged or put in Git. Nothing but the
request itself is sent. Standard library only. HOST.md section 11 has the settings of the check and the task that runs this.
"""
import argparse, sys, urllib.parse
from datetime import datetime
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent/"linux"))      # as in desktop_reporter.py
import checkin, dns_reporter
from changes_reader import note

def hour(): return datetime.now().hour      # the computer's own time, so summer time needs no care
def by_day(at,first,last):
    """Whether silence from now on is a fault. A day may run past midnight: 18 to 2."""
    return first<=at<last if first<last else at>=first or at<last
def address(text):
    """The one address in the file. A mistake is told without showing it."""
    found = checkin.addresses(text)
    if set(found)!={"server"}: raise ValueError("The file must have one line: server= and the check's address")
    parts = urllib.parse.urlsplit(found["server"])
    if parts.query or parts.path.endswith("/") or parts.path.rsplit("/",1)[-1] in ("","start","fail","log"):
        raise ValueError("Copy the check's address as it is shown there, with nothing added")
    return found["server"]

def options(argv):
    p = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--file",default=str(Path.home()/"AtlasCheckin"/"address"),help="the file with the secret address")
    p.add_argument("--day",nargs=2,type=int,metavar=("FROM","TO"),default=[8,20],help="the hours in which silence is a fault, such as 8 20")
    p.add_argument("--print",action="store_true",help="say what would be sent without sending it")
    return p.parse_args(argv)
def work(a):
    """One run. Gives the line for the log."""
    if not all(0<=h<=24 for h in a.day) or a.day[0]==a.day[1]: sys.exit("--day takes two different hours from 0 to 24")
    try: url = address(dns_reporter.secret(a.file,"address"))
    except SystemExit as e: sys.exit(str(e.code).replace("AtlasReader","AtlasCheckin"))      # it names the other reader's folder
    except ValueError as e: sys.exit(str(e))
    day = by_day(hour(),*a.day)
    kind = "by day: silence from now on sends an email soon" if day else "by night: silence from now on may be a night off"
    if a.print: print(f"Would check in {kind}"); return None
    # The first ends what the last run started, and tells the service that the computer is back. Only then can the next begin.
    for step in ("","/start") if day else ("",):
        if why := checkin.checkin(url+step): sys.exit(("Checked in, but silence would not be told soon: " if step else "Not checked in: ")+why)
    return f"Checked in {kind}"
def main(argv=None):
    a = options(argv)
    # pythonw shows nothing, so the log is where a run says how it ended. --print writes nothing.
    log = None if a.print else Path(a.file).with_name("log.txt")
    try: said = work(a)
    except SystemExit as e:
        if log and e.code: note(log,f"Failed: {e.code}")
        raise
    except Exception as e:
        if log: note(log,f"Failed: {type(e).__name__}")
        raise
    if log: note(log,said); print(said)
if __name__=="__main__": main()
