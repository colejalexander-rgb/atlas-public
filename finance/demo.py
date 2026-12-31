from finance import *
SAMPLE="""date,amount,description
2026-12-01,1200.00,Sample income
2026-12-03,-25.00,Same purchase
2026-12-03,-25.00,Same purchase
2026-12-04,-500.00,Sample rent
"""
def make_demo():
    c=db()
    first=import_csv(c,"synthetic-checking","example",SAMPLE,"2026-12-01","2026-12-31")
    replay=import_csv(c,"synthetic-checking","example",SAMPLE,"2026-12-01","2026-12-31")
    reconciliation=reconcile(c,"synthetic-checking","2026-12-01","2026-12-31","1500","2150")
    import_shift(c,dict(shift_id="sample-1",date="2026-12-14",platform="Example",minutes=240,miles=60,gross_base=80,incentives=10,tips=10,tolls=0,vehicle_cost_per_mile=".35",reserve=".20"))
    scenarios={}
    for label,salary,other,costs,move in [
        ("No income",0,0,{"rent":1000,"other":1200},0),
        ("Sample salary",60000,0,{"rent":1000,"other":1200},0),
        ("Shared costs (illustrative)",60000,0,{"rent":600,"other":1200},1000),
        ("Gig income scenario",0,2400,{"rent":1000,"other":1200},0),
    ]: scenarios[label]=scenario(4000,salary,.22,other,costs,move)
    return dict(first=first,replay=replay,reconciliation=reconciliation,shift=shift_summary(c),scenarios=scenarios,loan_base=loan(8000,".07",200),loan_extra=loan(8000,".07",200,100))
def usd(x):return "$"+f"{x/100:,.2f}"
def render(data):
    rec=data["reconciliation"]; shift=data["shift"]
    cards=[("Calculated cash",usd(rec["calculated_ending"])),("Reconciliation difference",usd(rec["difference"])),("Transactions",str(rec["count"])),("Shift net / hour",usd(shift["net_hourly"]))]
    head='''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Finance offline demo</title><style>:root{color-scheme:light dark;--bg:#0b0d14;--panel:#121620;--open:#191e2c;--border:#242a39;--edge:#69718f;--ink:#f5f6ff;--muted:#a6aec2;--accent:#b8b3ff;--ok:#80e1c4;--warn:#ffbe96;--bad:#ff8f96}@media(prefers-color-scheme:light){:root{--bg:#f1f1f7;--panel:#f9f9fd;--open:#fff;--border:#d8d9e6;--edge:#767d97;--ink:#171a28;--muted:#515870;--accent:#5145b8;--ok:#17694f;--warn:#874e12;--bad:#a92f3a}}*{box-sizing:border-box}body{font:15px/1.5 Inter,Geist,system-ui,sans-serif;font-variant-numeric:tabular-nums;margin:auto;padding:20px;max-width:850px;background:var(--bg);color:var(--ink)}h1{font-size:24px;margin:8px 0}h2{font-size:18px;margin:20px 0 8px}p{color:var(--muted)}section{display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:12px}article{padding:12px 14px;background:var(--panel);border:1px solid var(--border);border-radius:6px;font-size:13px;color:var(--muted)}strong{display:block;font-size:20px;font-weight:600;margin-top:4px;color:var(--ink)}table{width:100%;border-collapse:collapse}td,th{padding:10px 5px;text-align:right;white-space:nowrap;border-bottom:1px solid var(--border)}td:first-child,th:first-child{text-align:left;white-space:normal}.scroll{overflow:auto}</style><main><h1>Finance · Offline demo</h1><p>Synthetic fixtures only. Not connected to your bank or live dashboard.</p><section>'''
    body="".join(f"<article>{html.escape(l)}<strong>{html.escape(v)}</strong></article>" for l,v in cards)
    body+=f'</section><h2>Import &amp; reconcile</h2><p>Added {data["first"]["added"]}; replay added {data["replay"]["added"]}. Opening {usd(rec["opening"])} + receipts {usd(rec["incoming"])} − spending {usd(rec["outgoing"])} = {usd(rec["calculated_ending"])}.</p><h2>Planning scenarios</h2><p>Illustrative $4,000 starting cash. 22% salary reserve, not a tax estimate. Other income is already spendable.</p><div class="scroll"><table><thead><tr><th>Scenario</th><th>Income/mo</th><th>Costs/mo</th><th>Net/mo</th><th>Month 12 cash</th></tr></thead><tbody>'
    for k,v in data["scenarios"].items(): body+=f'<tr><td>{html.escape(k)}</td><td>{usd(v["monthly_income"])}</td><td>{usd(v["monthly_costs"])}</td><td>{usd(v["monthly_net"])}</td><td>{usd(v["month_end"][-1])}</td></tr>'
    body+=f'</tbody></table></div><h2>Upcoming sample bills</h2><p>Jan 1 housing $1,000 · Jan 10 loan $200 · Jan 15 utilities $100. Dates and figures fictional; totals represented in scenario costs.</p><h2>Debt sensitivity</h2><p>$8,000 at 7% APR: $200/mo: {data["loan_base"]["months"]} months, {usd(data["loan_base"]["interest"])} interest. With $100 extra: {data["loan_extra"]["months"]} months, {usd(data["loan_extra"]["interest"])} interest.</p><h2>Actual gig shift</h2><p>Gross {usd(shift["gross"])}; vehicle/tolls {usd(shift["vehicle_and_tolls"])}; before reserve {usd(shift["net_before_reserve"])}; spendable {usd(shift["spendable"])}. This is analytic only; bank deposits are not inserted twice.</p></main></html>'
    return head+body
if __name__=="__main__":
    result=make_demo()
    Path("finance-demo.html").write_text(render(result),encoding="utf-8")
    Path("sample-results.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(json.dumps(result,indent=2))
