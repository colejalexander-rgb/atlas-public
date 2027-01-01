"""JOB-30: the order of the made-up cases by the older app's score and by the chance of being hired, the first 15 of each, as Markdown."""
import test_rating as cases

def order(rank_of):
    return sorted(cases.CASES["cases"],key=lambda c:(-rank_of(c),c["id"]))
def new(c):
    job,gated,place = cases.inputs(c)
    return cases.rating.rate(job,gated,place,cases.S,cases.NOW,cases.STOCK,cases.LESSONS)
def table():
    old = {c["id"]:cases.rated(c)["rank"] for c in cases.CASES["cases"]}; now = {c["id"]:new(c)["rank"] for c in cases.CASES["cases"]}
    before,after = order(lambda c:old[c["id"]]),order(lambda c:now[c["id"]])
    place = {c["id"]:n for n,c in enumerate(before,1)}
    said = lambda c,ranks:f"{c['title']} ({c['id']}), {ranks[c['id']]}"
    rows = [f"| {n} | {said(a,old)} | {said(b,now)} | {place[b['id']]} |" for n,(a,b) in enumerate(zip(before[:15],after[:15]),1)]
    return "\n".join(["# Old and new order, first 15","",f"Made-up sample cases only ({len(old)} of them, apps/jobs/rating-cases.json). Old: the older app's score. New: the chance of being hired.","",
        "| # | Old order | New order | Old place of the new one |","| --- | --- | --- | --- |",*rows,""])
if __name__=="__main__": print(table())
