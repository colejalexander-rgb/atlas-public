"""What the page offers this sign-in. PAGE-01.

With ATLAS_PRACTICE=off the practice parts are left out, so that an installed Atlas shows only what is real.
Nothing is deleted: the routes, tables and records all stay. This only reads.
"""
import json, re
from settings import setting

def practice():
    """Whether the made-up screens and buttons are offered. Only "off" leaves them out."""
    return setting("PRACTICE").lower()!="off"

def holds(c,query): return c.execute(f"SELECT EXISTS({query})").fetchone()[0]==1

def sections(c,actor):
    """The sections to show this sign-in, in order. Chat is not among them: the page offers it by itself."""
    if practice(): return ["Status","Services","Work","Agents","Development","Usage","Apps","Home","Network","Records"]
    # Apps come second, and the four the phone keeps along its bottom come first, so nothing moves there when Services joins them.
    shown = {"Status":True,
             "Apps":actor=="owner",      # another sign-in would see samples only
             "Development":True,
             "Services":holds(c,"SELECT 1 FROM services"),
             "Home":holds(c,"SELECT 1 FROM receivers WHERE simulated=0"),
             "Network":holds(c,"SELECT 1 FROM resolvers WHERE simulated=0"),
             "Records":True}
    return [name for name,yes in shown.items() if yes]

def apps(c,actor):
    """The apps to show this sign-in, in order."""
    owner = actor=="owner"
    if practice(): return ["Job Search","GigCheck","Finance",*(["Burble","Resale test"] if owner else [])]
    if not owner: return []
    # GigCheck is set aside until it holds a shift. A removed one counts, so that it can still be put back.
    # The resale test is always offered: its page is where the first item is typed.
    return ["Job Search",*(["GigCheck"] if holds(c,"SELECT 1 FROM gig_shifts") else []),"Finance","Burble","Resale test"]

def notices(c,view):
    """alerts.view without what was told about sample hosts, resolvers and services. A notice keeps only its words, so a name is what tells."""
    import alerts, services      # here, because app.py reads this file before the database it needs is set up
    def names(simulated): return {n for n, in c.execute("""SELECT source FROM readings WHERE json_extract(envelope,'$.simulated')=:s
        UNION SELECT name FROM resolvers WHERE simulated=:s UNION SELECT name FROM services WHERE simulated=:s
        UNION SELECT id FROM services WHERE simulated=:s""",dict(s=simulated))}
    real = names(0)
    # The practice buttons' own names count also once they are removed.
    made_up = (names(1)|{"sample-computer","sample-laptop",*(word for x in services.SAMPLES for word in x[:2])})-real
    def word(name): return rf"(?<![\w-]){re.escape(name)}(?![\w-])"
    def about(line,found): return any(re.search(word(n),line) for n in found)
    def told(line):
        """The line as it may be shown, or nothing. One that names a real one too is kept, and says that a sample is in it."""
        if not about(line,made_up): return line
        # The sample names go first: a real "Finance" is not named by "Sample Finance".
        left = line
        for name in sorted(made_up,key=len,reverse=True): left = re.sub(word(name),"",left)
        return line+" · sample data" if about(left,real) else None
    kept = []
    # Every stored notice is looked at, so that newer sample ones cannot push a real one off the list.
    for at,kind,lines in c.execute("SELECT at,kind,lines FROM notices ORDER BY id DESC"):
        if shown := [t for line in json.loads(lines) if (t:=told(line))]:
            kept.append(dict(at=alerts.iso(at),kind=kind,lines=shown,delivery="simulated"))
        if len(kept)==alerts.SHOWN: break
    return dict(view,notices=kept,open=[a for a in view["open"] if a["source"].split(":",1)[-1] not in made_up],
                planned=[x for x in view["planned"] if x["source"] not in made_up])
