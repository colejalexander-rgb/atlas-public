// FIN-11. Every name, amount and account here is made up. Run: node test_loans.js
"use strict";
const assert = require("node:assert/strict"), fs = require("node:fs"), path = require("node:path"), vm = require("node:vm"), { test } = require("node:test"), { spawnSync } = require("node:child_process");
const read = (name) => fs.readFileSync(path.join(__dirname, name), "utf8"), json = (name) => JSON.parse(read(name)), copy = (x) => JSON.parse(JSON.stringify(x));
const { loans, larger, claimed } = require("./loans.js"), { figures } = require("./figures.js"), { plan } = require("./plan.js"), OWNER = json("owner.sample.json"), OLDER = json("older-records.json"), NOW = new Date("2026-12-30T18:00:00Z");
const freeze = (x) => { if (x && typeof x === "object") Object.values(Object.freeze(x)).forEach(freeze); return x; };

const row = (id, amount, description, date = "2026-12-28", more = {}) => ({ id, accountId: "a", amount, date, description, counterparty: description, category: "uncategorized", status: "posted", ...more });
const account = (id, ledger, more = {}) => ({ id, name: id, institution: "Example Bank", type: "depository", subtype: "checking", currency: "USD", ledger, available: ledger, balanceDate: "2026-12-30", balanceAt: "2026-12-30T12:00:00.000Z", source: "feed", ...more });
const loan = (more = {}) => ({ id: "l", name: "Boat", lender: "Example Lender", apr: 0, startingBalance: 1000, balanceAsOf: "2026-12-20", monthlyPayment: 300, dueDay: 5, matchText: "example lender", ...more });
const item = (more = {}) => ({ id: "c", name: "Room", amount: 100, kind: "housing", everyMonths: 1, dueDay: 5, decision: "keep", match: "paper room", ...more });
const pays = (more = {}) => item({ id: "p", name: "Boat payment", amount: 300, kind: "loan", match: "example lender", ...more });
const MONTHS = ["09", "10", "11", "12"], BASE = [row("o", "1.00", "Paper shop", "2026-08-28")].concat(MONTHS.flatMap((month) => [row(`r${month}`, "100.00", "Paper room", `2026-${month}-05`), row(`s${month}`, "1.00", "Paper shop", `2026-${month}-28`)]));
// 5,000.00 of cash, a room of 100.00 on the 5th and nothing else.
const set = ({ list = [loan()], items = [item()], rows = [], ledger = "5000.00", runway = {}, base = BASE, data = {}, settings = {} } = {}) => ({
  "finance-data": { accounts: { a: account("a", ledger) }, transactions: Object.fromEntries([...base, ...rows].map((x) => [x.id, x])), manualLoans: Object.fromEntries(list.map((x, i) => [x.id ?? i, x])), lastSync: "2026-12-30T12:00:00.000Z", ...data },
  "analysis-settings": { runway: { monthlyIncome: 0, everydayMonthly: 0, items, ...runway }, ...settings }, "budget-settings": {} });
const work = (options, owner = OWNER, now = NOW) => loans(set(options), owner, { now }), first = (more, rows, now) => work({ list: [loan(more)], rows }, OWNER, now).loans.value.rows[0];
const says = (figure, pattern) => assert.ok(figure.doubts.some((text) => pattern.test(text)), `${pattern}: ${figure.doubts.join(" / ")}`);
const quiet = (figure, pattern) => assert.ok(!figure.doubts.some((text) => pattern.test(text)), `${pattern}: ${figure.doubts.join(" / ")}`);
const end = ({ payments, last, lastAmount, interest, never }) => [payments, last, lastAmount, interest, never];

test("LOAN-1 four payments, the last of 100.00", () => {
  const f = work();
  assert.deepEqual(end(f.loans.value.rows[0].value), [4, "2027-04-05", 100, 0, null]);
  assert.deepEqual([f.loans.complete, f.loans.doubts, f.loans.value.rows[0].complete, f.loans.unknown], [true, [], true, []]);
});
test("LOAN-1 interest by the day, by a person's count", () => {
  // 36.5 percent is 1.00 a day on 1,000.00. 10 days to 30 December: 10.00 and 610.00 left. 31 days: 18.91 and 228.91 left. 29 days: 6.64.
  const { value } = first({ apr: 36.5, dueDay: 30, monthlyPayment: 400 });
  assert.deepEqual([value.first, ...end(value)], ["2026-12-30", 3, "2027-02-28", 235.55, 35.55, null]);
});
test("LOAN-1 it starts from the balance of the net worth, and from the last payment", () => {
  const rows = [row("p", "300.00", "Example Lender", "2026-12-05")], records = set({ list: [loan({ apr: 36.5, balanceAsOf: "2026-11-25" })], rows }), f = loans(records, OWNER, { now: NOW });
  const { value } = f.loans.value.rows[0];   // 10 days of interest: 10.00, so 710.00 is left
  assert.deepEqual([value.balance, value.from, value.first], [710, "2026-12-05", "2027-01-05"]);
  assert.equal(value.balance, figures(records, OWNER, { now: NOW }).loans.value.total);
  // 31 days on 710.00: 22.01, 432.01 left. 31 days: 13.39, 145.40 left. 28 days: 4.07.
  assert.deepEqual(end(value), [3, "2027-03-05", 149.47, 39.47, null]);
  assert.deepEqual(f.loans.doubts, []);
});
test("LOAN-1 the last day of a shorter month", () => {
  const dates = (dueDay, now) => { const { value } = first({ dueDay, startingBalance: 600, balanceAsOf: now.slice(0, 10) }, [], new Date(now)); return [value.first, value.last]; };
  assert.deepEqual(dates(31, "2026-12-30T18:00:00Z"), ["2026-12-31", "2027-01-31"]);
  assert.deepEqual(dates(31, "2027-02-01T18:00:00Z"), ["2027-02-28", "2027-03-31"]);
  assert.deepEqual(dates(30, "2028-02-02T18:00:00Z"), ["2028-02-29", "2028-03-30"]);
});
test("LOAN-1 today counts, once", () => {
  assert.equal(first({ dueDay: 30 }).value.first, "2026-12-30");
  assert.equal(first({ dueDay: 30 }, [row("p", "300.00", "Example Lender", "2026-12-30")]).value.first, "2027-01-30");
  assert.equal(first({ dueDay: 30, balanceAsOf: "2026-12-30" }).value.first, "2027-01-30");   // a payment on the day of the balance is in it
});
test("LOAN-1 a payment shortly before its due day is that payment, and a late one is not", () => {
  const next = (dates, now = NOW, more = {}) => first({ dueDay: 1, balanceAsOf: "2026-10-20", ...more }, dates.map((date, i) => row(`p${i}`, "300.00", "Example Lender", date)), now);
  assert.equal(next(["2026-11-01", "2026-11-28", "2026-12-29"]).value.first, "2027-02-01");
  assert.equal(next(["2026-11-01", "2026-12-28"]).value.first, "2027-01-01");   // it was for 1 December
  const early = next(["2026-11-01", "2026-11-28", "2026-12-29"], new Date("2027-01-03T18:00:00Z"));
  assert.equal(early.value.first, "2027-02-01"); quiet(early, /was due/);
  assert.equal(next(["2026-11-01", "2026-11-28", "2026-12-21"]).value.first, "2027-01-01");   // 11 days before is another payment
  assert.equal(first({ dueDay: 1 }, [row("p", "50.00", "Example Lender", "2026-12-29")]).value.first, "2027-01-01");   // a small one settles nothing
});
test("LOAN-1 a due day nobody paid is not counted as paid", () => {
  const one = first({ dueDay: 25 });
  assert.deepEqual([one.value.balance, one.value.first], [1000, "2027-01-25"]);
  says(one, /^Boat was due on 2026-12-25 and no payment for it is here\. It is not counted as paid\.$/);
  says(first({ dueDay: 25, balanceAsOf: "2026-10-26" }), /^Boat was due on 2026-12-25 and 1 time\(s\) before that and no payment/);
  quiet(first({ dueDay: 25 }, [row("p", "300.00", "Example Lender", "2026-12-26")]), /was due/);
});
test("LOAN-1 what is not entered comes from the last payment, with a doubt", () => {
  const rows = [row("n", "250.00", "Example Lender", "2026-11-14"), row("p", "200.00", "Example Lender", "2026-12-14")], old = { balanceAsOf: "2026-11-01", startingBalance: 1450 };
  const one = first({ ...old, monthlyPayment: "", dueDay: null }, rows);
  assert.deepEqual([one.value.payment, one.value.dueDay, ...end(one.value)], [200, 14, 5, "2027-05-14", 200, 0, null]);
  says(one, /no monthly payment, so the last one of \$200\.00 on 2026-12-14 is used/); says(one, /no due day, so the day of its last payment is used/);
  const wrong = first({ ...old, monthlyPayment: "some", dueDay: 40 }, rows);
  says(wrong, /no monthly payment that can be right, so the last one/); says(wrong, /no due day that can be right/);
  says(first(old, rows), /^Boat is entered with \$300\.00 a month, but its last payment was \$200\.00 on 2026-12-14\.$/);
});

test("LOAN-2 a payment that does not cover the interest", () => {
  const none = (more) => first(more).value;
  assert.deepEqual(end(none({ apr: 36.5, monthlyPayment: 20 })), [null, null, null, null, "interest"]);
  assert.deepEqual(end(none({ monthlyPayment: 1, startingBalance: 601 })), [null, null, null, null, "long"]);
  assert.deepEqual(end(none({ monthlyPayment: 1, startingBalance: 600 })), [600, "2076-12-05", 1, 0, null]);
});
test("LOAN-2 a loan with nothing left is paid off", () => {
  const done = first({}, [row("p", "1000.00", "Example Lender", "2026-12-28")]);
  assert.deepEqual([done.value.paidOff, ...end(done.value)], [true, 0, null, null, 0, null]);
  assert.equal(first({ startingBalance: 0, monthlyPayment: "", apr: "" }).value.paidOff, true);
});

test("LOAN-3 a larger payment, by a person's count", () => {
  const { value } = first({ apr: 36.5, dueDay: 30, monthlyPayment: 400 });
  // 600.00: 10.00 of interest and 410.00 left, then 12.71 and 422.71 to pay.
  assert.deepEqual(larger(value, 200), { payment: 600, never: null, payments: 2, last: "2027-01-30", lastAmount: 422.71, interest: 22.71, fewer: 1, lessInterest: 12.84 });
  assert.deepEqual(larger(value, "10000").payments, 1);
  assert.deepEqual([larger(value, 0), larger(value, -5), larger(value, "x"), larger(value, 1e9), larger(null, 5), larger(first({ startingBalance: 0 }).value, 5)], Array(6).fill(null));
});
test("LOAN-3 a loan that would never end", () => {
  const { value } = first({ apr: 36.5, monthlyPayment: 20 }), more = larger(value, 1000);
  assert.deepEqual([more.payments, more.last, more.fewer, more.lessInterest], [1, "2027-01-05", null, null]);
  assert.equal(larger(value, 1).never, "interest");
});

test("LOAN-4 a loan that no commitment pays, by a person's count", () => {
  const f = work(), { value } = f.cash;
  // 24 rooms are 2,400.00 and the loan 1,000.00. If it went on, 400.00 a month is 4,800.00 after 12 months.
  assert.deepEqual([value.from, value.until, value.withEnds, value.goingOn], [5000, "2028-12-29", { runsOutOn: null, daysLeft: null, left: 1600 }, { runsOutOn: "2028-01-05", daysLeft: 371, left: null }]);
  assert.deepEqual(value.loans, [{ name: "Boat", by: null, payment: 300, last: "2027-04-05", paidOff: false }]);
  assert.deepEqual([f.cash.complete, f.cash.doubts], [true, []]);
});
test("LOAN-4 a commitment that pays the loan stops with it, and the loan is in it once", () => {
  const f = work({ items: [item(), pays()] }).cash;
  assert.deepEqual([f.value.withEnds.left, f.value.goingOn.runsOutOn, f.value.loans[0].by], [1600, "2028-01-05", "Boat payment"]);
  assert.deepEqual(f.doubts, ["Boat payment was never seen in the records."]);
});
test("LOAN-4 the same without the loans' end is the runway, when commitments pay every loan", () => {
  const records = set({ items: [item(), pays()], ledger: "3000.00", runway: { monthlyIncome: 50, everydayMonthly: 120.5 } }), { runsOutOn, daysLeft } = plan(records, OWNER, { now: NOW }).runway.value.scenarios.asIs;
  const { goingOn, withEnds } = loans(records, OWNER, { now: NOW }).cash.value;
  assert.deepEqual([goingOn.runsOutOn, goingOn.daysLeft], [runsOutOn, daysLeft]); assert.ok(withEnds.runsOutOn > runsOutOn);
});
test("LOAN-4 a commitment on another day than the loan, and one that is paid in two halves", () => {
  const left = (...items) => work({ items: [item(), ...items] }).cash.value.withEnds.left;
  for (const dueDay of [1, 5, 9, 18, 20, 25, 30]) assert.equal(left(pays({ dueDay })), 1600, `day ${dueDay}`);
  assert.equal(left(pays({ amount: 150 }), pays({ id: "q", amount: 150, dueDay: 19 })), 1600);
});
test("LOAN-4 a loan that ends after the 24 months, or never, changes nothing", () => {
  for (const more of [{ startingBalance: 9000 }, { startingBalance: 7500 }, { apr: 36.5, startingBalance: 100000 }]) {
    for (const items of [[item()], [item(), pays()]]) { const { withEnds, goingOn } = work({ list: [loan(more)], items, ledger: "20000.00" }).cash.value; assert.deepEqual([withEnds, withEnds.left], [goingOn, 20000 - 2400 - 7200]); }
  }
  const { withEnds } = work({ list: [loan({ startingBalance: 7000 })], ledger: "20000.00" }).cash.value;   // 23 payments and 100.00
  assert.equal(withEnds.left, 20000 - 2400 - 7000);
});
test("LOAN-4 a payment due today, a paid loan and one whose commitment is cancelled", () => {
  const today = work({ list: [loan({ dueDay: 30 })] }).cash.value;
  assert.deepEqual([today.dueToday, today.withEnds.left], [300, 1600]);
  const small = work({ list: [loan({ dueDay: 30, startingBalance: 100 })] }).cash.value; assert.deepEqual([small.dueToday, small.withEnds.left], [100, 2500]);   // only what is left
  const paid = work({ list: [loan({ startingBalance: 0 })], items: [item(), pays()] }).cash.value;
  assert.deepEqual([paid.withEnds.left, paid.goingOn.runsOutOn, paid.loans[0].paidOff], [2600, "2028-01-05", true]);
  assert.deepEqual([work({ items: [item(), pays({ decision: "cancelled", cancelledOn: "2026-12-01" })] }).cash.value.withEnds.left, work({ items: [item(), pays({ decision: "cancel" })] }).cash.value.withEnds.left], [1600, 1600]);
});
test("LOAN-4 other amounts than the loan's", () => {
  const cash = (more) => work({ items: [item(), pays(more)] }).cash, f = cash({ amount: 350 });
  assert.equal(f.value.withEnds.left, 1600); says(f, /^Boat payment comes to \$350\.00 a month, but Boat is paid with \$300\.00\. The cash uses the second amount\.$/);
  quiet(cash({ amount: 303 }), /comes to/); says(cash({ amount: 320 }), /comes to \$320\.00/);
  // 55.00 is within 25.00 of 30.00 and still not that payment, and 44.00 is not the 20.00 of a loan that is over.
  const small = work({ list: [loan({ monthlyPayment: 30, startingBalance: 300 })], items: [pays({ amount: 55 })] }).cash; assert.deepEqual([small.value.withEnds.left, small.value.loans[0].by], [5000 - 300 - 24 * 55, null]);
  assert.equal(work({ list: [loan({ monthlyPayment: 20, startingBalance: 0 })], items: [pays({ amount: 24 })] }).cash.value.withEnds.left, 5000 - 24 * 24);
  // Too far off to be sure: both are counted.
  for (const amount of [200, 400]) { const both = cash({ amount, dueDay: 9 }); says(both, /^Boat payment could be a payment of Boat, but comes to \$\d00\.00 a month/); assert.equal(both.value.loans[0].by, null); assert.equal(both.value.withEnds.runsOutOn < "2028-12-29" || both.value.withEnds.left < 1600, true); }
});
test("LOAN-4 a commitment that comes less often leaves the whole loan in", () => {
  for (const more of [{ amount: 900, everyMonths: 3, nextDate: "2027-05-01" }, { amount: 3600, everyMonths: 12, nextDate: "2027-06-01" }, { amount: 900, everyMonths: 3, nextDate: "2027-03-10" }]) {
    const f = work({ items: [item(), pays(more)] }).cash; assert.deepEqual([f.value.withEnds.left, f.value.loans[0].by], [1600, "Boat payment"]); says(f, /^Boat payment comes every \d+ months, but Boat is counted each month\.$/);
  }
});

const TWO = [loan(), loan({ id: "m", name: "Barn", dueDay: 20, monthlyPayment: 200, startingBalance: 400 })];
test("LOAN-5 two loans of one lender are told apart by the amount", () => {
  const by = (list, ...items) => { const f = work({ list, items: [item(), ...items] }).cash; return [f.value.withEnds.left, f.value.loans.map((one) => [one.name, one.by])]; }, all = 5000 - 2400 - 1000 - 400;
  assert.deepEqual(by(TWO, pays()), [all, [["Barn", null], ["Boat", "Boat payment"]]]);
  const barn = pays({ id: "q", name: "Barn payment", amount: 200, dueDay: 20 });
  assert.deepEqual(by(TWO, pays(), barn), [all, [["Barn", "Barn payment"], ["Boat", "Boat payment"]]]); assert.deepEqual(by(TWO, barn, pays()), by(TWO, pays(), barn));
  // The same amount twice: it does not matter which one it is, both loans are in it once. A second commitment does not hide the only loan.
  assert.deepEqual(by([loan(), loan({ id: "m", name: "Barn" })], pays()), [5000 - 2400 - 2000, [["Barn", "Boat payment"], ["Boat", null]]]);
  const twice = work({ items: [item(), pays(), pays({ id: "q", name: "Other loan" })], ledger: "20000.00" }).cash; assert.equal(twice.value.withEnds.left, 20000 - 2400 - 1000 - 24 * 300); says(twice, /^Other loan is entered as a loan, but fits no loan here that is still without its commitment/);
});
test("LOAN-5 a rent, an insurance or a part of a word is no loan payment", () => {
  const all = { ledger: "40000.00" }, left = (more, list) => { const f = work({ ...all, ...(list ? { list } : {}), items: [item(more)] }).cash; assert.equal(f.value.loans[0].by, null); return [f.value.withEnds.left, f]; };
  const [rent, f] = left({ amount: 1200, match: "example" }); assert.equal(rent, 40000 - 28800 - 1000); says(f, /^Room could be a payment of Boat, but comes to \$1,200\.00 a month and not to the loan's payment\. Both are counted, which may be too much\.$/);
  // 80.00 of insurance is within 25.00 of a loan of 100.00, and still another bill. So is a small one beside the loan's own.
  says({ doubts: left({ name: "Insurance", kind: "bill", amount: 80, match: "example lender insurance" }, [loan({ monthlyPayment: 100 })])[1].doubts }, /^Insurance could be a payment of Boat/);
  const beside = work({ ...all, items: [pays(), item({ kind: "bill", amount: 20, match: "example lender insurance" })] }).cash; assert.deepEqual([beside.value.withEnds.left, beside.value.loans[0].by], [40000 - 480 - 1000, "Boat payment"]); quiet(beside, /could be/);
  assert.equal(left({ amount: 17, match: "max" }, [loan({ matchText: "carmax", lender: "" })])[0], 40000 - 24 * 17 - 1000); quiet(left({ amount: 300, match: "max" }, [loan({ matchText: "carmax", lender: "" })])[1], /Boat, because|could be/);
  quiet(left({ amount: 300, match: "payment" }, [loan({ matchText: "boat payment", lender: "" })])[1], /could be|because/);   // an everyday bank word
  // The same amount to the cent: taken for it, and said.
  const same = work({ ...all, items: [item({ amount: 300, match: "example lender" })] }).cash; assert.equal(same.value.loans[0].by, "Room"); says(same, /^Room is not entered as a loan, but is taken for the payment of Boat, because it names it and has its amount\.$/);
});
test("LOAN-5 a charge the records matched settles it", () => {
  // 300.00 on the 5th is the boat, though the text of the commitment is in neither loan.
  const rows = [row("p", "300.00", "Kite Example Lender", "2026-12-05")], list = TWO.map((one) => ({ ...one, balanceAsOf: "2026-12-10", lender: "" }));
  const f = work({ list, rows, items: [item(), pays({ match: "kite" })] }).cash;
  assert.deepEqual(f.value.loans.map(({ name, by, last }) => [name, by, last]), [["Barn", null, "2027-02-20"], ["Boat", "Boat payment", "2027-04-05"]]);
  assert.equal(f.value.withEnds.left, 5000 - 2400 - 1000 - 400); quiet(f, /by its (?:name|text)/);
});
test("LOAN-5 a text that is only in the lender, or a charge without any text", () => {
  assert.equal(work({ list: [loan({ matchText: "" })], items: [item(), pays()] }).cash.value.loans[0].by, "Boat payment");
  assert.equal(work({ list: [loan({ matchText: "", lender: "Example-Lender, Inc." })], items: [item(), pays()] }).cash.value.loans[0].by, "Boat payment");
  const rows = [row("p", "300.00", "Kite boat", "2026-12-22", { loanId: "l" })];   // the owner put this row to the loan
  assert.equal(work({ list: [loan({ matchText: "", lender: "" })], rows, items: [item(), pays({ match: "kite boat" })] }).cash.value.loans[0].by, "Boat payment");
  assert.equal(work({ list: [loan({ matchText: "", lender: "Broomfield" })] }).cash.value.loans[0].by, null);   // "room" is no word of it
});
test("LOAN-5 a commitment called a loan that fits none by its text", () => {
  const alike = work({ items: [item(), pays({ match: "" })] }).cash; says(alike, /^Boat payment is taken for the payment of Boat by its name or amount only\./); assert.equal(alike.value.withEnds.left, 1600);
  says(work({ items: [item(), pays({ match: "", name: "Boat", amount: 350 })] }).cash, /^Boat could be a payment of Boat, but comes to/);
  const other = work({ items: [item(), pays({ amount: 40, match: "kite boat" })] }).cash;
  says(other, /is entered as a loan, but fits no loan here/); assert.deepEqual([other.value.loans[0].by, other.value.withEnds.left], [null, 5000 - 2400 - 1000 - 960]);
});
test("LOAN-5 a loan with about the same amount is not this one", () => {
  // The other loan is seen every month under a name of its own, so it stays, also when the loan here is over.
  const rows = MONTHS.map((month) => row(`k${month}`, "310.00", "Kite auto", `2026-${month}-09`)), car = pays({ name: "Car loan", amount: 310, dueDay: 9, match: "kite auto" });
  const live = work({ ledger: "20000.00", rows, items: [item(), car] }).cash; assert.deepEqual([live.value.withEnds.left, live.value.loans[0].by], [20000 - 2400 - 1000 - 24 * 310, null]); says(live, /^Car loan is entered as a loan, but fits no loan here/);
  for (const more of [{}, { match: "" }]) assert.equal(work({ ledger: "20000.00", rows, list: [loan({ startingBalance: 0 })], items: [item(), { ...car, ...more }] }).cash.value.withEnds.left, 20000 - 2400 - 24 * 310);
  says(work({ items: [pays({ match: "" })] }).cash, /If it is another loan, it is missing in the cash\.$/);
});
test("LOAN-5 which of several commitments it is", () => {
  const by = (items, more = {}) => work({ items, ...more }).cash.value.loans[0].by;
  assert.equal(by([item({ amount: 300, match: "example lender" }), pays()]), "Boat payment");   // the kind loan comes first
  assert.equal(by([pays({ id: "q", name: "Other", amount: 310 }), pays()]), "Boat payment");     // then the closest amount
  const rows = [row("p", "300.00", "Kite boat", "2026-12-22", { loanId: "l" })];
  assert.equal(by([pays({ id: "q", name: "Other" }), pays({ amount: 305, match: "kite boat" })], { rows }), "Boat payment");   // but a charge is worth more
  assert.equal(by([item({ amount: 306, match: "example lender" })]), null);                       // another kind has to be closer
  assert.equal(by([pays({ name: "Boat", amount: 150, match: "" }), pays({ id: "q", name: "Boat", amount: 150, match: "" })]), null);   // two halves have to name it
});
test("LOAN-6 two entries with one ID", () => {
  const f = work({ data: { manualLoans: { x: loan(), y: loan({ apr: "", startingBalance: 500 }) } } }).loans; assert.equal(f.value.rows.length, 1); assert.equal(f.value.rows[0].value.balance, 1000); says(f, /1 loan\(s\) could not be read/);
});
test("LOAN-5 a text that fits while its charges never did", () => {
  const rows = MONTHS.map((month) => row(`q${month}`, "300.00", "Example Lender", `2026-${month}-05`)), f = work({ list: [loan({ accountId: "b" })], rows, items: [item(), pays()] });
  assert.equal(f.loans.value.rows[0].value.balance, 1000); says(f.cash, /^Boat payment is taken for the payment of Boat by its text, but the records matched none of its charges to that loan\.$/);
});

test("LOAN-6 a loan that lacks something is Not known by itself", () => {
  const why = (more) => { const f = work({ list: [loan(more), loan({ id: "m", name: "Barn", matchText: "barn lender", lender: "" })] }), [barn, boat] = f.loans.value.rows; assert.equal(barn.value.payments, 4); assert.deepEqual([boat.value, boat.shown, f.loans.complete], [null, "Not known", false]); assert.ok(f.cash.value); says(f.loans, /^Boat has/); return [...boat.unknown, ...f.cash.value.leftOut.map((name) => `${name} out`), ...f.cash.value.openEnds.map((name) => `${name} open`)]; };
  for (const startingBalance of ["", undefined, "some", -5]) assert.deepEqual(why({ startingBalance }), ["Boat has no balance that can be read.", "Boat open"]);
  for (const balanceAsOf of ["", undefined, "2026-02-30", "soon"]) assert.deepEqual(why({ balanceAsOf }), ["Boat has no date for its balance.", "Boat open"]);
  assert.deepEqual(why({ balanceAsOf: "2026-12-31" }), ["Boat has a balance dated in the future.", "Boat open"]);
  for (const apr of ["", undefined, "some", -1, 101]) assert.deepEqual(why({ apr }), ["Boat has no interest rate that can be right.", "Boat open"]);
  assert.deepEqual(why({ monthlyPayment: "" }), ["Boat has no monthly payment, and no payment was seen.", "Boat out"]);
  assert.deepEqual(why({ monthlyPayment: -300 }), ["Boat has no monthly payment that can be right, and no payment was seen.", "Boat out"]);
  assert.deepEqual(why({ dueDay: "" }), ["Boat has no due day, and no payment was seen to take it from.", "Boat open"]);
});
test("LOAN-6 a commitment of a loan whose end is not known goes on", () => {
  const f = work({ list: [loan({ apr: "" })], items: [item(), pays()] }).cash;
  assert.equal(f.value.withEnds.runsOutOn, "2028-01-05"); says(f, /^When Boat is paid off is not known, so its \$300\.00 a month is counted for all 24 months, which may be too long\.$/);
  // The larger amount of the two, and today's payment too.
  const less = work({ list: [loan({ apr: "", dueDay: 30 })], items: [pays({ amount: 230, dueDay: 30 })], ledger: "9000.00" }).cash; assert.deepEqual([less.value.dueToday, less.value.withEnds.left], [300, 9000 - 24 * 300]); says(less, /comes to \$230\.00 a month, but Boat is paid with \$300\.00/);
});
test("LOAN-6 a loan whose end is not known is not dropped from the cash", () => {
  const f = work({ list: [loan({ apr: "" })] }).cash;
  assert.deepEqual([f.value.withEnds, f.value.goingOn.runsOutOn, f.value.loans[0].unknown], [f.value.goingOn, "2028-01-05", true]); says(f, /^When Boat is paid off is not known, so its \$300\.00 a month is counted for all 24 months, which may be too long\.$/);
  assert.equal(work({ list: [loan({ apr: "", dueDay: 30 })] }).cash.value.dueToday, 300);
  says(work({ list: [loan({ monthlyPayment: "" })] }).cash, /^Boat is not counted in the cash, because its payments are not known\.$/);
  const day = work({ list: [loan({ dueDay: "" })] }).cash; says(day, /Its day is not known either, so the 1st is used\.$/); assert.equal(day.value.withEnds.runsOutOn, "2028-01-01");
  assert.deepEqual(work({ list: [loan({ startingBalance: 0, balanceAsOf: "" })] }).cash.value.leftOut, []);   // nothing was owed
});
test("LOAN-6 more paid than was left is no quiet end", () => {
  const list = [loan({ startingBalance: 600, balanceAsOf: "2026-08-20" })], rows = MONTHS.map((month) => row(`q${month}`, "300.00", "Example Lender", `2026-${month}-05`)), f = work({ list, rows, items: [item(), pays()] });
  assert.equal(f.loans.value.rows[0].value.paidOff, true); for (const part of [f.loans, f.cash]) says(part, /^More was paid to Boat than was left of it\. Its balance may be wrong, or it is not paid off yet\.$/);
  says(f.cash, /^Boat payment is still counted, because Boat may not be paid off\.$/); assert.deepEqual([f.cash.value.withEnds.runsOutOn, f.cash.value.loans[0].still], ["2028-01-05", true]);
  says(work({ list: [loan({ startingBalance: 600 })], rows: [row("p", "1000.00", "Example Lender", "2026-12-28")] }).loans, /^More was paid/);
  // A few dollars more is only the lender's way of counting. And a loan that ended long ago is not quiet.
  quiet(work({ list: [loan({ startingBalance: 290 })], rows: [row("p", "300.00", "Example Lender", "2026-12-28")] }).loans, /More was paid/);
  assert.deepEqual(work({ list: [loan({ startingBalance: 0, apr: "", balanceAsOf: "2025-01-01" })] }).loans.doubts, []);
});
test("LOAN-6 the warnings of the runway stay", () => {
  const f = work({ items: [item({ dueDay: 25 }), pays({ decision: "cancelled", cancelledOn: "2026-12-01" })], rows: [row("p", "300.00", "Example Lender", "2026-12-15")] }).cash;
  says(f, /Room was due on 2026-12-25/); assert.ok(f.doubts.some((text) => /Boat payment.*(?:cancel|charged)/i.test(text)), f.doubts.join(" / "));
  const old = work({ data: { lastSync: "2026-12-20T12:00:00.000Z" } }); for (const part of [old.loans, old.cash]) assert.ok(part.doubts.length, "old records");
});
test("LOAN-6 when nothing is known", () => {
  const f = work({}, null); assert.deepEqual([f.loans.value, f.cash.value], [null, null]); assert.ok(f.loans.unknown.includes("words.cardNames") && f.cash.unknown.includes("plan.unlistedCards"));
  const known = (options, wanted) => { const { cash, loans: owed } = work(options); assert.equal(cash.value, null); assert.ok(cash.unknown.includes(wanted), cash.unknown.join()); return owed.value; };
  assert.ok(known({ items: [] }, "No commitments are entered."));
  assert.ok(known({ data: { accounts: {} } }, "No accounts are here."));
  assert.ok(known({ base: BASE.filter((one) => one.date < "2026-12-10") }, "The records end on 2026-12-05."));
  assert.equal(known({ list: [] }, "No loans are here."), null);
  assert.equal(known({ list: [{ id: "l" }] }, "1 loan(s) could not be read."), null);
  assert.deepEqual([work({ list: [] }).count, work({ list: [{ id: "l" }] }).count], [0, 1]);
});
test("LOAN-6 the doubts of the loans and of the runway", () => {
  const f = work({ list: [loan({ balanceAsOf: "2026-11-01", dueDay: 31 }), { id: "x" }], items: [item({ dueDay: null })], runway: { monthlyIncome: "" } });
  for (const part of [f.loans, f.cash]) { says(part, /Boat has had no payment or new balance for 59 days/); says(part, /1 loan\(s\) could not be read/); }
  says(f.cash, /No monthly income is entered/); says(f.cash, /Room has no due day/); quiet(f.loans, /income/);
  says(work({ list: TWO, rows: [row("z", "17.00", "Example Lender", "2026-12-28")] }).loans, /1 payment\(s\) fit more than one loan/);
  const spent = work({ list: [loan({ balanceAsOf: "2026-11-01" })], rows: [row("p", "300.00", "Example Lender", "2026-12-05")], runway: { everydayMonthly: null }, settings: { overrides: { p: "expense" } } });
  says(spent.cash, /Payments of Boat count as spending/);
});

test("LOAN-8 it changes nothing it is given, and a plan at hand gives the same", () => {
  for (const records of [OLDER, set({ list: TWO, items: [item(), pays()] })]) {
    const files = freeze(copy(records)), alone = loans(files, OWNER, { now: NOW });
    assert.deepEqual(loans(files, OWNER, { now: NOW, plan: plan(files, OWNER, { now: NOW }) }), alone);
    assert.deepEqual(files, records);
  }
  assert.throws(() => loans(set(), OWNER), /Say what the time is/); assert.throws(() => loans({}, OWNER, { now: NOW }), /not the finance records/);
});
test("LOAN-8 it loads in a page without a network, a file or a clock", () => {
  const page = vm.createContext({}); for (const file of ["figures.js", "plan.js", "pace.js", "loans.js"]) vm.runInContext(read(file), page);
  page.given = { records: set(), owner: OWNER, now: +NOW };
  assert.equal(vm.runInContext("JSON.stringify(FinanceLoans.loans(given.records,given.owner,{now:new Date(given.now)}))", page), JSON.stringify(work()));
  assert.doesNotMatch(read("loans.js"), /\b(?:fetch|XMLHttpRequest|localStorage|Date\.now|new Date|process|setTimeout)\b/);
});
test("LOAN-8 the same answers in every time zone", () => {
  const code = `const {loans}=require("./loans.js");process.stdout.write(JSON.stringify(loans(JSON.parse(process.env.GIVEN),${JSON.stringify(OWNER)},{now:new Date(2026,11,30,12)})))`;
  const [one, ...rest] = ["Pacific/Kiritimati", "America/Los_Angeles", "UTC"].map((TZ) => { const done = spawnSync(process.execPath, ["-e", code], { cwd: __dirname, encoding: "utf8", env: { PATH: process.env.PATH, TZ, GIVEN: JSON.stringify(set({ list: TWO })) } }); assert.equal(done.status, 0, done.stderr); return JSON.parse(done.stdout); });
  for (const other of rest) assert.deepEqual([other.loans.value, other.cash.value], [one.loans.value, one.cash.value]);
});
test("LOAN-8 100 loans over 20,000 rows", () => {
  const rows = Array.from({ length: 20000 }, (_, i) => row(`v${i}`, "300.00", `Lender ${i % 200} harbour`, `${2025 + i % 2}-${MONTHS[i % 4]}-${String(1 + i % 28).padStart(2, "0")}`));
  const list = Array.from({ length: 100 }, (_, i) => loan({ id: `l${i}`, name: `Loan ${i}`, matchText: `lender ${i} harbour`, lender: "", apr: 5, startingBalance: 90000 })), items = Array.from({ length: 100 }, (_, i) => item({ id: `i${i}`, name: `Item ${i}`, match: `lender ${i} harbour` }));
  const files = freeze(set({ rows, list, items })), at = Date.now(), f = loans(files, OWNER, { now: NOW });
  console.log(`${Date.now() - at} ms`); assert.ok(f.loans.value && f.cash.value); assert.ok(Date.now() - at < 10000, `${Date.now() - at} ms`);
});

test("LOANEDIT-3 what a loan would get is what the figures give it", () => {
  const rows = [row("x1", "100.00", "Example Lender", "2026-12-10"), row("x2", "100.00", "Example Lender", "2026-12-22"), row("x3", "100.00", "Example Lender", "2026-12-28")], draft = loan({ id: "new" });
  const ask = (options, more) => claimed(set({ list: [], rows, ...options }), OWNER, { now: NOW, loan: { ...draft, ...more } });
  assert.deepEqual(ask(), { holds: 3, taken: 3, after: 2, spending: 0, shared: 0, other: 0 });
  assert.deepEqual(ask({}, { accountId: "b" }), { holds: 3, taken: 0, after: 0, spending: 0, shared: 0, other: 3 });
  assert.deepEqual(ask({ list: [loan({ monthlyPayment: 0 })] }), { holds: 3, taken: 0, after: 0, spending: 0, shared: 3, other: 0 });
  assert.deepEqual(ask({ list: [loan({ id: "new" })] }).taken, 3);
  assert.equal(ask({ settings: { overrides: { x2: "expense" } } }).spending, 1);
  assert.deepEqual(ask({ rows: rows.map((x) => ({ ...x, loanId: "l" })), list: [loan({ matchText: "" })] }), { holds: 3, taken: 0, after: 0, spending: 0, shared: 0, other: 3 });
  assert.deepEqual(ask({ data: { accounts: { a: account("a", "5000.00", { type: "credit", subtype: "credit_card" }) } } }), { holds: 3, taken: 0, after: 0, spending: 0, shared: 0, other: 3 });
  const stored = work({ list: [loan({ monthlyPayment: 100 })], rows }).loans.value.rows[0].value; assert.equal(stored.balance, 800);
  assert.equal(claimed(set({ rows }), null, { now: NOW, loan: draft }), null); assert.equal(ask({}, { name: "" }), null);
});
test("LOANEDIT-1 a monthly payment of 0 is one that was not entered", () => {
  const f = first({ monthlyPayment: 0 }, []); assert.ok(f.unknown.some((text) => /has no monthly payment, and no payment was seen/.test(text)), f.unknown.join());
});
