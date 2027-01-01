// FIN-17. Every name, amount and account here is made up. Run: node test_endday.js
"use strict";
const assert = require("node:assert/strict"), fs = require("node:fs"), path = require("node:path"), vm = require("node:vm"), { test } = require("node:test");
const read = (name) => fs.readFileSync(path.join(__dirname, name), "utf8"), copy = (x) => JSON.parse(JSON.stringify(x));
const { endDay, parts } = require("./endday.js"), { plan } = require("./plan.js"), OWNER = JSON.parse(read("owner.sample.json")), NOW = new Date("2026-12-30T18:00:00Z");
const freeze = (x) => { if (x && typeof x === "object") Object.values(Object.freeze(x)).forEach(freeze); return x; };
const row = (id, amount, description, date, more = {}) => ({ id, accountId: "a", amount, date, description, counterparty: description, category: "uncategorized", status: "posted", ...more });
const ROOM = { id: "r", name: "Room", amount: 300, kind: "housing", everyMonths: 1, dueDay: 5, decision: "keep", match: "paper room" };
// 1,000.00 of cash on 30 December, a room of 300.00 on the 5th and, unless given, 0 of everyday spending and no income.
const set = ({ cash = "1000.00", runway = {}, rows = [], more = {} } = {}) => freeze({
  "finance-data": { accounts: { a: { id: "a", name: "a", institution: "Example Bank", type: "depository", subtype: "checking", currency: "USD", ledger: cash, balanceDate: "2026-12-30", source: "simplefin" } }, lastSync: "2026-12-30T12:00:00.000Z",
    transactions: Object.fromEntries([...["09", "10", "11", "12"].map((m) => row(`r${m}`, "300.00", "Paper room", `2026-${m}-05`)), row("s", "1.00", "Paper shop", "2026-12-29"), ...rows].map((r) => [r.id, r])) },
  "analysis-settings": { runway: { monthlyIncome: 0, everydayMonthly: 0, checkedOn: "2026-12-20", items: [ROOM], ...runway }, ...more }, "budget-settings": {} });
const week = (more = {}) => freeze({ day: "2026-12-23", cash: 100000, edits: [], typed: false, ...more });
const work = (records, given, now = NOW) => endDay(records, OWNER, { now, week: given });
const steps = (m) => m.steps.map((s) => [s.kind, s.from, s.to, s.days]);

test("ENDDAY-1 the same day as the runway, and Not known where that is", () => {
  const records = set(), v = work(records, null).value, { asIs } = plan(records, OWNER, { now: NOW }).runway.value.scenarios;
  assert.deepEqual([v.runsOutOn, v.daysLeft, v.freeCash], [asIs.runsOutOn, asIs.daysLeft, 1000]);
  assert.equal(v.runsOutOn, "2027-04-05");
  assert.deepEqual(work(set({ runway: { items: [] } }), week()), { today: "2026-12-30", value: null, unknown: ["No commitments are entered."] });
  assert.deepEqual(work(records, null, new Date("2027-01-20T18:00:00Z")).unknown, ["The records end on 2026-12-29."]);
  assert.equal(endDay(records, null, { now: NOW }).value, null);
});
test("ENDDAY-2 and ENDDAY-3 a week that went as planned moves nothing", () => {
  const { moved } = work(set(), week()).value;
  assert.deepEqual([moved.since, moved.from, moved.to, moved.days, moved.steps, moved.uneven], ["2026-12-23", "2027-04-05", "2027-04-05", 0, [], false]);
  // 365.00 a month of everyday spending is 12.00 a day, so 916.00 is what was planned.
  const spends = work(set({ cash: "916.00", runway: { everydayMonthly: 365 } }), week()).value.moved;
  assert.deepEqual(spends.steps, []);
});
test("ENDDAY-2 each part is named, and together they are the whole difference", () => {
  // Since then: 400.00 less cash than planned, 100.00 of income entered, the room went from 250.00 to 300.00 and everyday spending from 0 to 36.50.
  const before = { ...ROOM, amount: 250 }, edits = [[["runway", "monthlyIncome"], [0]], [["runway", "items"], [[before]]], [["runway", "everydayMonthly"], [0]]];
  const records = set({ cash: "600.00", runway: { monthlyIncome: 100, everydayMonthly: 36.5 } }), kept = JSON.stringify(records), { value } = work(records, week({ edits, typed: true })), { moved } = value;
  assert.equal(JSON.stringify(records), kept);
  assert.deepEqual(moved.steps.map((s) => s.kind), ["balance", "income", "commitments"].concat(moved.steps.length > 3 ? ["everyday"] : []));
  assert.equal(moved.from, "2027-04-05"); assert.equal(moved.to, value.runsOutOn); assert.equal(moved.uneven, true);
  assert.deepEqual([moved.steps[0].expected, moved.steps[0].actual, moved.steps[0].typed], [1000, 600, true]);
  assert.deepEqual([moved.steps[1].was, moved.steps[1].now, moved.steps[2].was, moved.steps[2].now], [0, 100, 250, 300]);
  assert.equal(moved.steps[0].from, moved.from); assert.equal(moved.steps.at(-1).to, moved.to);
  for (let i = 1; i < moved.steps.length; i++) assert.equal(moved.steps[i].from, moved.steps[i - 1].to);
  assert.equal(moved.steps.reduce((n, s) => n + s.days, 0), moved.days);
});
test("ENDDAY-2 a day beyond 24 months has no number, and the view that moves on is no move", () => {
  const far = work(set({ cash: "90000.00" }), week()).value.moved;
  assert.deepEqual([far.from, far.to, far.days, steps(far)], ["2027-04-05", null, null, [["balance", "2027-04-05", null, null]]]);
  // Runs out between 730 days after the 23rd and 730 days after the 30th.
  const edge = work(set({ cash: String((1000 - 7 * 1000 / 733.5).toFixed(2)), runway: { everydayMonthly: Math.round(1000 / 733.5 * 365 / 12 * 100) / 100, items: [{ ...ROOM, nextDate: "2029-06-05" }] } }), week()).value.moved;
  assert.equal(edge.from === null, edge.to === null);
});
test("ENDDAY-4 what is missing is said, and never a change of zero", () => {
  const { value } = work(set(), null); assert.deepEqual([value.moved, value.unmoved], [null, "Atlas kept no balance about a week ago."]);
  assert.match(work(set()).value.unmoved, /could not be read/);
  assert.equal(work(set(), week({ edits: [[["runway"], []]] })).value.unmoved, "The day could not be worked out for 2026-12-23. No commitments are entered.");
});
test("ENDDAY-5 why the date cannot be trusted", () => {
  const why = (given) => work(set(given), null).value.distrust;
  assert.deepEqual(why({}), []);
  assert.deepEqual(why({ runway: { monthlyIncome: null } }), ["No monthly income is entered, so none is counted."]);
  assert.deepEqual(why({ runway: { monthlyIncome: "some" } }), ["The monthly income cannot be read, so none is counted."]);
  const pay = (date, more) => [row("p", "-500.00", "Interest payroll deposit", date, more)], paid = { monthlyIncome: 500 };
  assert.deepEqual(why({ runway: paid }), ["$500.00 a month of income is counted, but none came in for 35 days."]);
  const income = { overrides: { p: "income" } };
  assert.deepEqual(why({ runway: paid, more: income, rows: pay("2026-12-01") }), []);
  for (const rows of [pay("2026-11-25"), pay("2026-12-01", { status: "pending" }), pay("2026-12-31")]) assert.equal(why({ runway: paid, more: income, rows }).length, 1);
  assert.deepEqual(why({ runway: paid, more: income, rows: [row("p", "-249.99", "Interest payroll deposit", "2026-12-20")] }), ["$500.00 a month of income is counted, but only $249.99 came in during the last 35 days."]);
  assert.match(why({ runway: { ...paid, payEndedOn: "2026-12-10" }, more: income, rows: pay("2026-12-01") }).join(), /^Your pay is entered as ended on 2026-12-10/);
  assert.deepEqual(why({ runway: { checkedOn: undefined } }), ["You have not said yet that your income and fixed costs are right."]);
  assert.deepEqual(why({ runway: { checkedOn: "2026-11-29" } }), []);
  assert.deepEqual(why({ runway: { checkedOn: "2026-11-28" } }), ["You last said on 2026-11-28 that your income and fixed costs are right."]);
  for (const checkedOn of ["2026-02-30", "2027-06-01", "soon", 5]) assert.match(why({ runway: { checkedOn } }).join(), /not said yet/);
  assert.deepEqual(why({ runway: { items: [ROOM, { name: "" }] } }), ["1 of your bills and loans cannot be read and is not counted."]);
});
// 9,000.00, a rent of 900.00 on the 5th and nothing else. paid gives the days the rent was seen on.
const rent = (today, cash, paid, more = {}) => { const r = copy(set({ cash, runway: { checkedOn: today, items: [{ ...ROOM, amount: 900 }] }, ...more })), d = r["finance-data"];
  d.transactions = Object.fromEntries(["2026-09-05", "2026-10-05", "2026-11-05", ...paid].map((date, i) => [`r${i}`, row(`r${i}`, "900.00", "Paper room", date)]).concat([["s", row("s", "0.01", "Paper shop", today)]]));
  d.accounts.a.balanceDate = today; return [freeze(r), new Date(`${today}T18:00:00Z`)]; };
test("ENDDAY-3 and ENDDAY-5 a payment that comes late or early gets its own name, and the balance no blame", () => {
  const at = (today, cash, paid, day, was) => { const [r, now] = rent(today, cash, paid); return work(r, week({ day, cash: was }), now).value; };
  const waits = at("2026-12-06", "9000.00", [], "2026-11-29", 900000);
  assert.deepEqual([waits.moved.steps.map((s) => s.kind), waits.moved.steps[0].payments], [["payments"], [{ name: "Room", how: "waits" }]]);
  assert.match(waits.distrust.join(), /^Room was due on 2026-12-05 and is not booked yet, .* sooner\.$/); assert.equal(waits.others, plan(...((r) => [r[0], OWNER, { now: r[1] }])(rent("2026-12-06", "9000.00", []))).runway.doubts.length - 1);   // not said twice
  const late = at("2026-12-13", "8100.00", ["2026-12-07"], "2026-12-06", 900000);
  assert.deepEqual([late.moved.steps.map((s) => s.kind), late.moved.steps[0].payments[0].how, late.distrust], [["payments"], "late", []]);
  const early = at("2026-12-04", "8100.00", ["2026-12-03"], "2026-11-27", 900000);
  assert.deepEqual([early.moved.steps.length, early.moved.steps[0].payments[0].how], [1, "early"]); assert.match(early.distrust.join(), /^Room, due on 2026-12-05, was already paid on 2026-12-03, .* later\.$/);
  const onDay = at("2026-12-06", "8100.00", ["2026-12-05"], "2026-11-29", 900000); assert.deepEqual([onDay.moved.steps, onDay.distrust], [[], []]);
  // Still not seen a week later: nothing new happened.
  assert.deepEqual(at("2026-12-20", "9000.00", [], "2026-12-13", 900000).moved.steps, []);
});
test("ENDDAY-3 and ENDDAY-5 an old balance is no saving", () => {
  const r = copy(set()); r["finance-data"].accounts.a.balanceDate = "2026-12-26"; const old = work(r, week()).value;
  assert.deepEqual([old.moved, old.unmoved], [null, "The balance of a is from 2026-12-26."]); assert.match(old.distrust.join(), /^The balance of a is from 2026-12-26\./);
  r["finance-data"].accounts.a.balanceDate = "2026-12-27"; assert.deepEqual(work(r, week()).value.distrust, []);
  // An unused card says nothing, and one that reports once a month has 35 days.
  const card = (ledger, balanceDate, institution = "Example Bank") => { r["finance-data"].accounts.c = { id: "c", name: "c", institution, type: "credit", subtype: "credit_card", currency: "USD", ledger, balanceDate, source: "simplefin" }; return work(r, week()).value.distrust.length; };
  const monthly = OWNER.words.monthlyCards[0].join(" ");
  assert.deepEqual([card("0.00", "2026-10-01"), card("-5.00", "2026-10-01"), card("-5.00", "2026-11-25", monthly), card("-5.00", "2026-11-24", monthly)], [0, 1, 0, 1]);
});
test("ENDDAY-3 and ENDDAY-5 one search text for two loans, a low bill and a split rent are no late payment", () => {
  const pays = (items, rows, today = "2026-12-06") => parts.outOfStep(items, rows.map(([date, amount, text]) => ({ date, amount, text })), "2026-10-20", today);
  const loan = (id, dueDay, amount = 300) => ({ id, name: id, amount, match: "kite loans", everyMonths: 1, dueDay }), two = [loan("one", 5), loan("two", 12)];
  const on = (...days) => days.map((d) => [d, 300, "kite loans"]), all = ["2026-11-05", "2026-11-12", "2026-12-05"];
  assert.deepEqual(pays(two, on(...all)), []); assert.deepEqual(pays([...two].reverse(), on(...all)), []);
  assert.deepEqual(pays(two, on("2026-11-05", "2026-11-12"), "2026-12-13").map((e) => [e.name, e.due]), [["one", "2026-12-05"], ["two", "2026-12-12"]]);
  assert.deepEqual(pays([loan("one", 5), loan("two", 5)], on("2026-11-05", "2026-11-05", "2026-12-05", "2026-12-05")), []);
  const power = [{ id: "p", name: "Power", amount: 200, match: "paper power", everyMonths: 1, dueDay: 5 }];
  assert.deepEqual(pays(power, [["2026-11-05", 200, "paper power"], ["2026-12-05", 90, "paper power"]]), []);
  assert.deepEqual(pays(power, [["2026-11-05", 200, "paper power"], ["2026-12-04", 100, "paper power"], ["2026-12-05", 100, "paper power"]]), []);
  assert.deepEqual(pays([{ ...power[0], everyMonths: 2 }], [["2026-11-05", 200, "paper power"]]), []);
});
test("ENDDAY-3 rows that come a day after their date are no unknown payments and no blame", () => {
  for (let n = 0; n < 20; n++) {
    const day = (k) => new Date(Date.UTC(2026, 11, 1 + n + k)).toISOString().slice(0, 10), spent = (k) => 40 + (n + k + 9) * 37 % 90, r = copy(set({ runway: { items: [{ ...ROOM, match: "never", dueDay: 28 }], everydayMonthly: 0 } })), d = r["finance-data"];
    let cash = 9000; for (let k = -5; k <= 7; k++) { d.transactions[`q${k}`] = row(`q${k}`, String(spent(k)), "Paper shop", day(k)); if (k > -1 && k < 7) cash -= spent(k); }
    d.transactions.q7.status = "pending"; d.accounts.a.ledger = String(cash); d.accounts.a.balanceDate = day(7);
    const step = work(r, week({ day: day(0), cash: 900000 }), new Date(`${day(7)}T18:00:00Z`)).value.moved.steps.find((s) => s.kind === "balance"); assert.equal(step?.other || 0, 0, day(0));
  }
  const [r, now] = rent("2026-12-12", "8100.00", ["2026-12-05"]), m = work(r, week({ day: "2026-12-05", cash: 900000 }), now).value.moved;
  assert.deepEqual([m.steps.map((s) => s.kind), m.steps[0].payments], [["payments"], [{ name: "Room", how: "late" }]]);
  const [r2, now2] = rent("2026-12-12", "8031.96", ["2026-12-05"]), m2 = work(r2, week({ day: "2026-12-05", cash: 900000 }), now2).value.moved;
  assert.deepEqual([m2.steps[0].kind, m2.steps[0].payments[0].name], ["payments", "Room"]);
});
test("ENDDAY-2 no payments step without a payment", () => {
  const m = work(set({ cash: "3000.00", runway: { everydayMonthly: 365 } }), week({ cash: 3000 })).value.moved; assert.deepEqual([m.from, m.steps.map((s) => s.kind)], ["2026-12-26", ["balance"]]);
});
test("ENDDAY-3 what the payments do not explain is said", () => {
  const other = (cash, rows) => work(set({ cash, rows }), week()).value.moved.steps[0].other;
  assert.equal(other("6000.00", []), 5000); assert.equal(other("600.00", [row("x", "399.00", "Paper shop", "2026-12-28")]), 0);
  // Paid four days before the kept day, so that balance had it already. Three days is how late a row may come.
  assert.equal(other("600.00", [row("x", "399.00", "Paper shop", "2026-12-19")]), -399); assert.equal(other("600.00", [row("x", "399.00", "Paper shop", "2026-12-21")]), 0);
});
test("ENDDAY-2 each step uses what it says", () => {
  // Only everyday spending changed, from 0 to 365.00 a month, and the cash is what was planned then.
  const m = work(set({ cash: "1000.00", runway: { everydayMonthly: 365 } }), week({ edits: [[["runway", "everydayMonthly"], [0]]] })).value.moved;
  assert.deepEqual([steps(m).map((s) => s[0]), m.steps[0].was, m.steps[0].now], [["everyday"], 0, 365]);
  // Everyday spending then came from the rows up to that day, not from today's.
  const rows = ["09", "10", "11"].map((n) => row(`e${n}`, "30.00", "Paper shop", `2026-${n}-10`)), r = set({ runway: { everydayMonthly: null }, rows });
  const turn = work(r, week(), new Date("2026-12-30T18:00:00Z")).value.moved; assert.ok(!turn.steps.some((s) => s.kind === "everyday"));
  const jan = copy(r); jan["finance-data"].accounts.a.balanceDate = "2027-01-03"; jan["finance-data"].transactions.b = row("b", "300.00", "Paper desk", "2026-12-26");
  const over = work(jan, week({ day: "2026-12-26", cash: 100000 }), new Date("2027-01-03T18:00:00Z")).value.moved.steps.find((s) => s.kind === "everyday"); assert.ok(over.was === 30 && over.now > 100, JSON.stringify(over));
  // Gone already: the planned balance goes on below zero.
  assert.equal(work(set({ cash: "50.00", runway: { everydayMonthly: 365 } }), week({ cash: -3000 })).value.moved.steps.find((s) => s.kind === "balance").expected, -114);
});
test("ENDDAY-2 a bill every few months without a next date moves with the month, and is named for it", () => {
  const r = copy(set({ cash: "1000.00", runway: { items: [{ ...ROOM, amount: 400, everyMonths: 3, dueDay: 20 }] } })); r["finance-data"].accounts.a.balanceDate = "2027-01-03";
  const m = work(r, week({ day: "2026-12-26" }), new Date("2027-01-03T18:00:00Z")).value.moved; assert.deepEqual(m.steps.map((s) => s.kind), ["undated"]);
});
test("ENDDAY-7 the settings of then are taken back on a copy", () => {
  const now = freeze({ runway: { monthlyIncome: 5, items: [1] }, profile: { a: 1 } }), kept = copy(now);
  const then = parts.takenBack(now, [[["runway", "monthlyIncome"], []], [["profile"], []], [["overrides", "__proto__"], ["ignore"]], [["runway", "items"], [[2, 3]]]]);
  assert.deepEqual(now, kept); assert.deepEqual(then.runway, { items: [2, 3] }); assert.ok(!("profile" in then)); assert.deepEqual(Object.keys(then.overrides), ["__proto__"]); assert.equal({}.ignore, undefined);
});
test("the page's own globals, and nothing from outside", () => {
  const page = vm.createContext({}); for (const file of ["figures.js", "plan.js", "endday.js"]) vm.runInContext(read(file), page);
  page.given = JSON.stringify([set(), OWNER, week()]);
  assert.deepEqual(JSON.parse(vm.runInContext(`(()=>{const [r,o,week]=JSON.parse(given);return JSON.stringify(FinanceEndDay.endDay(r,o,{now:new Date("${NOW.toISOString()}"),week}))})()`, page)), copy(work(set(), week())));
  assert.doesNotMatch(read("endday.js"), /\b(?:fetch|XMLHttpRequest|localStorage|Date\.now|process|setTimeout)\b/);
});
