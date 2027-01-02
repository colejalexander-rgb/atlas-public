r"""Measure a local model's speed and quality on made-up records. LOCAL-01. Nothing real is read or sent elsewhere.

  python install\model_trial.py                          the model that model_host.py serves, from its folder
  python install\model_trial.py --url http://127.0.0.1:11434 --model MODEL     another server, such as Ollama

It asks the model to sum up a made-up private note and to sort made-up bank lines, checks the answers against what was
put in, and says how fast they came. Ask with the game closed. Standard library only.
"""
import argparse, json, re, sys, time, urllib.request
from pathlib import Path

NOTE = ("Made-up note. The landlord, Ms. Example, said on Monday that the rent rises from 1,140 to 1,215 starting 1 May. "
        "The boiler is to be replaced on 14 March and someone must be home from 8 to 12. The deposit stays at 1,140. "
        "The parking space costs 60 a month and can be cancelled with 30 days' notice. Renewal papers are due back by 2 April.")
# Each fact as whole words, a date in either order.
FACTS = (r"1,?215",r"(1(st)? May|May 1(st)?)",r"(14(th)? March|March 14(th)?)",r"8(:00|\s*a\.?m\.?)?(?![\d:])",r"30",r"(2(nd)? April|April 2(nd)?)")
KINDS = ("groceries","fuel","rent","utilities","eating out","income")
LINES = (("SAMPLE MARKET #12","groceries"),("EXAMPLE FUEL 4411","fuel"),("SAMPLE PROPERTY MGMT RENT","rent"),("DEMO ELECTRIC CO","utilities"),
    ("PIZZA EXAMPLE","eating out"),("ACME SAMPLE PAYROLL DEPOSIT","income"),("DEMO WATER UTILITY","utilities"),("THE SAMPLE DINER","eating out"),
    ("EXAMPLE GROCERY COOP","groceries"),("DEMO GAS STATION PUMP 3","fuel"),("SAMPLE INTERNET SERVICE","utilities"),("COFFEE EXAMPLE CAFE","eating out"))
SUM_UP = "Sum up this note in at most five short points. Keep every date and amount.\n\n"+NOTE
SORT = (f"Give each bank line one kind of: {', '.join(KINDS)}. Answer with only the lines, each as: number kind.\n\n"
        +"\n".join(f"{n}. {name}" for n,(name,_) in enumerate(LINES,1)))

def summed(text): return sum(bool(re.search(r"(?<![\d:,.])"+f+r"(?!\d)",text,re.I)) for f in FACTS),len(FACTS)
def sorted_right(text):
    got = {}
    for line in text.lower().splitlines():
        head,_,rest = line.strip(" -*|").partition(" ")
        if head.strip(".):").isdigit(): got[int(head.strip(".):"))] = rest.strip(" -:|*.")
    return sum(got.get(n)==kind for n,(_,kind) in enumerate(LINES,1)),len(LINES)

def ask(url,model,key,text):
    """(answer, seconds, tokens written)."""
    body = dict(model=model,messages=[dict(role="user",content=text)],stream=False,temperature=0)
    q = urllib.request.Request(url.rstrip("/")+"/v1/chat/completions",data=json.dumps(body).encode(),headers={"Content-Type":"application/json",**({"Authorization":"Bearer "+key} if key else {})})
    start = time.monotonic()
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(q,timeout=600) as r: said = json.load(r)
    took = time.monotonic()-start
    rate = (said.get("timings") or {}).get("predicted_per_second")      # llama.cpp says this. Others are timed whole
    tokens = (said.get("usage") or {}).get("completion_tokens") or 0
    return said["choices"][0]["message"]["content"] or "",rate or (tokens/took if took else 0),took

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--folder",default=str(Path.home()/"AtlasModel"))
    p.add_argument("--url"); p.add_argument("--model"); p.add_argument("--show",action="store_true",help="print the answers too")
    a = p.parse_args(argv); key = None
    try:
        if not a.url:
            folder = Path(a.folder); s = json.loads((folder/"config.json").read_text(encoding="utf-8-sig"))
            a.url,a.model,key = f"http://{s['host']}:{s.get('port',8878)}",a.model or s["name"],(folder/"key").read_text().strip()
        if not a.model: sys.exit("Give --model with --url")
        took = ask(a.url,a.model,key,"Say ready.")[2]      # loads the model, so it is timed apart
        print(f"{a.model}: first answer after {took:.0f} seconds")
        for name,text,score in (("Summing up",SUM_UP,summed),("Sorting",SORT,sorted_right)):
            answer,rate,took = ask(a.url,a.model,key,text); right,of = score(answer)
            print(f"{name}: {right} of {of} right, {rate:.0f} tokens a second, {took:.1f} seconds")
            if a.show: print(answer)
    except (OSError,ValueError,KeyError,IndexError,TypeError) as e: sys.exit(f"The trial could not run: {type(e).__name__}")
if __name__=="__main__": main()
