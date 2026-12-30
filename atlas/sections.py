"""What the page offers this sign-in. PAGE-01.

With ATLAS_PRACTICE=off the practice parts are left out, so that an installed Atlas shows only what is real.
Nothing is deleted: the routes, tables and records all stay. This only reads.
"""
import re
from settings import setting

def practice():
    """Whether the made-up screens and buttons are offered. Only "off" leaves them out."""
    return setting("PRACTICE")!="off"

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
    if practice(): return ["Job Search","GigCheck","Finance",*(["Burble"] if owner else [])]
    if not owner: return []
    # GigCheck is set aside until it holds a shift. A removed one counts, so that it can still be put back.
    return ["Job Search",*(["GigCheck"] if holds(c,"SELECT 1 FROM gig_shifts") else []),"Finance","Burble"]

def notices(c,view):
    """alerts.view without what was told about sample hosts, resolvers and services. A notice keeps only its words, so a name is what tells."""
    import services      # here, because app.py reads this file before the database it needs is set up
    def names(simulated): return {n for n, in c.execute("""SELECT source FROM readings WHERE json_extract(envelope,'$.simulated')=:s
        UNION SELECT name FROM resolvers WHERE simulated=:s UNION SELECT name FROM services WHERE simulated=:s""",dict(s=simulated))}
    real = names(0)
    # The practice buttons' own names count also once they are removed.
    made_up = (names(1)|{"sample-computer","sample-laptop",*(x[1] for x in services.SAMPLES)})-real
    def about(line,found): return any(re.search(rf"(?<![\w-]){re.escape(n)}(?![\w-])",line) for n in found)
    kept = []
    for notice in view["notices"]:
        # A line that names a real one too is kept, and says that a sample is in it.
        lines = [line+(" · sample data" if about(line,made_up) else "") for line in notice["lines"] if not about(line,made_up) or about(line,real)]
        if lines: kept.append(dict(notice,lines=lines))
    return dict(view,notices=kept,open=[a for a in view["open"] if a["source"] in real or not about(a["source"],made_up)],
                planned=[x for x in view["planned"] if x["source"] not in made_up])
