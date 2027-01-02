// FIN-19. Every name, amount and account here is made up. Run: node test_preview.js
"use strict";
const assert = require("node:assert/strict"), fs = require("node:fs"), path = require("node:path"), { test } = require("node:test");
const { preview, start } = require("./preview.js"), { plan } = require("./plan.js"), { loans } = require("./loans.js");
const OWNER = JSON.parse(fs.readFileSync(path.join(__dirname, "owner.sample.json"), "utf8")), NOW = new Date("2026-12-30T18:00:00Z");
const freeze = (x) => { if (x && typeof x === "object") Object.values(Object.freeze(x)).forEach(freeze); return x; };
const bill = (id, amount, dueDay, more = {}) => ({ id, name: id, amount, everyMonths: 1, dueDay, nextDate: "", decision: "keep", ...more });
// 1,000 of cash on 1 January, with 800 due on the 5th and 400 on the 12th.
const base = freeze({ today: "2027-01-01", cash: 1000, items: [bill("room", 800, 5), bill("power", 400, 12)], loanMonthly: 0, everyday: 0, income: 0 });
const tried = (choice, from = base) => preview(from, { months: 1, ...choice });
const pay = (first, amount = 1200, every = "once") => ({ income: "pay", amount, first, every });

test("WHATIF-1 the made-up case of issue 233", () => {
  const none = tried({ income: "none" }).tried;
  assert.deepEqual([none.short, none.lowest, none.end], ["2027-01-12", { date: "2027-01-12", balance: -200 }, -200]);
  const late = tried(pay("2027-01-15")).tried;
  assert.deepEqual([late.short, late.lowest.balance, late.end], ["2027-01-12", -200, 1000]);
  const soon = tried(pay("2027-01-10")).tried;
  assert.deepEqual([soon.short, soon.end], [null, 1000]);
  const gig = tried({ income: "none", extra: { amount: 250, first: "2027-01-09", every: "once" } }).tried;
  assert.deepEqual([gig.short, gig.end], [null, 50]);
});
test("WHATIF-2 a preview changes nothing it was given", () => {
  const out = tried({ ...pay("2027-01-10"), cut: 100, leaveOut: true });      // base is frozen, so a write would throw
  assert.deepEqual(out.asSaved, tried({ income: "saved" }).tried);
});
test("WHATIF-4 pay replaces the saved income unless it is kept, and a wrong or past date adds nothing", () => {
  const saved = freeze({ ...base, income: 3650 });
  assert.equal(tried(pay("2027-01-15"), saved).tried.end, 1000);
  assert.equal(tried({ ...pay("2027-01-15"), keepSaved: true }, saved).tried.end, 4720);
  for (const [choice, said] of [[pay(""), /day the first money/], [pay("2027-02-30"), /day the first money/], [{ income: "other" }, /amount a month/], [pay("2027-01-10", 0), /enter an amount/],
    [{ extra: { amount: 50, first: "2027-01-09", every: "week" } }, /last day/], [{ extra: { first: "2027-01-09", every: "once" } }, /amount/], [{ cut: -1 }, /Spend less/]]) {
    const out = tried(choice);
    assert.match(out.problems.join(" "), said); assert.equal(out.tried, undefined);
  }
  const past = tried(pay("2027-01-01"));
  assert.equal(past.tried.end, -200); assert.match(past.notes.join(" "), /in your balance already/);
});
test("WHATIF-4 how often: weekly to its last day, and monthly on the same day or the last of a shorter month", () => {
  const weekly = tried({ income: "none", extra: { amount: 10, first: "2027-01-08", every: "week", last: "2027-01-22" } });
  assert.deepEqual(weekly.events.map((e) => e.date), ["2027-01-08", "2027-01-15", "2027-01-22"]);
  const monthly = preview(freeze({ ...base, items: [] }), { months: 3, ...pay("2027-01-31", 100, "month") });
  assert.deepEqual(monthly.events.map((e) => e.date), ["2027-01-31", "2027-02-28", "2027-03-31"]);
});
test("WHATIF-5 what has to come in each month, and what a cut and a cancellation take off it", () => {
  const from = freeze({ ...base, everyday: 300, loanMonthly: 150, items: [bill("room", 800, 5), bill("yearly", 120, 1, { everyMonths: 12 }), bill("gym", 25, 2, { decision: "cancel" })] });
  assert.deepEqual(tried({ income: "saved", buffer: 100 }, from).monthly, { commitments: 835, everyday: 300, loans: 150, buffer: 100, total: 1385 });
  assert.deepEqual(tried({ income: "saved", cut: 50, leaveOut: true }, from).monthly, { commitments: 810, everyday: 250, loans: 150, buffer: 0, total: 1210 });
});
test("WHATIF-4 a loan payment that a commitment covers is counted once, and one that none covers is added", () => {
  const row = (id, amount, description, date) => ({ id, accountId: "a", amount, date, description, counterparty: description, category: "uncategorized", status: "posted" });
  const records = (items) => freeze({
    "finance-data": { accounts: { a: { id: "a", name: "a", institution: "Example Bank", type: "depository", subtype: "checking", currency: "USD", ledger: "1000.00", balanceDate: "2026-12-30", source: "simplefin" } },
      transactions: Object.fromEntries([row("r", "300.00", "Paper room", "2026-12-05"), row("s", "1.00", "Paper shop", "2026-12-29")].map((r) => [r.id, r])),
      manualLoans: { l: { id: "l", name: "Bicycle loan", lender: "Example Lender", apr: 0, startingBalance: 900, balanceAsOf: "2026-12-20", monthlyPayment: 90, dueDay: 7, matchText: "example lender" } }, lastSync: "2026-12-30T12:00:00.000Z" },
    "analysis-settings": { runway: { monthlyIncome: 0, everydayMonthly: 0, items } }, "budget-settings": {} });
  const room = bill("r", 300, 5, { match: "paper room", name: "Room", kind: "housing" }), own = bill("p", 90, 7, { match: "example lender", name: "Bicycle payment", kind: "loan" });
  for (const items of [[room], [room, own]]) {
    const given = records(items), cash = loans(given, OWNER, { now: NOW }).cash.value, from = start(plan(given, OWNER, { now: NOW }).runway.value, cash);
    const out = preview(from, { months: 3, income: "saved" });
    assert.deepEqual([out.monthly.commitments, out.monthly.loans, out.monthly.total], [300, 90, 390]);
    assert.equal(out.asSaved.end, 1000 - 3 * 390);
  }
  const plain = records([room]);
  assert.equal(start(plan(plain, OWNER, { now: NOW }).runway.value, null).loanMonthly, 0);
});
test("WHATIF-4 an old first payday is still counted to the end", () => {
  for (const first of ["2020-01-03", "1990-01-05"]) {
    const out = preview(freeze({ ...base, items: [] }), { months: 24, ...pay(first, 100, "week") });
    assert.equal(out.events.length, 104);
  }
  assert.equal(preview(freeze({ ...base, items: [] }), { months: 24, ...pay("1990-01-31", 100, "month") }).events.length, 24);
});
test("WHATIF-3 and WHATIF-4 unknown loans are said, and a cancellation that pays a loan still counts", () => {
  const runway = { today: "2027-01-01", freeCash: 1000, monthlyIncome: 0, everyday: { monthly: 0 }, items: [bill("gym", 25, 2, { decision: "cancel" }), bill("payment", 90, 7, { decision: "cancel" })] };
  const cash = { dueToday: 0, items: [runway.items[0], { amount: 90, everyMonths: 1, dueDay: 7, nextDate: "2027-01-07" }], loans: [{ payment: 90 }], leftOut: ["Bicycle loan"] };
  const out = preview(start(runway, cash), { months: 1, income: "saved", leaveOut: true });
  assert.deepEqual([out.left, out.monthly.total], [["gym"], 90]);
  assert.match(out.notes.join(" "), /payment: it pays a loan/);
  assert.deepEqual([start(runway, cash).leftOut, start(runway, null, true).loansUnknown, start(runway, null).loansUnknown], [["Bicycle loan"], true, false]);
});
