// SUBS-01. Every name, amount and account here is made up. Run: node test_subscriptions.js
"use strict";
const assert = require("node:assert/strict"), fs = require("node:fs"), path = require("node:path"), vm = require("node:vm"), { test } = require("node:test");
const read = (name) => fs.readFileSync(path.join(__dirname, name), "utf8"), json = (name) => JSON.parse(read(name)), copy = (x) => JSON.parse(JSON.stringify(x));
const { subscriptions } = require("./subscriptions.js"), OWNER = json("owner.sample.json"), OLDER = json("older-records.json"), NOW = new Date("2026-12-30T18:00:00Z");
const C = Object.fromEntries(Object.entries(OWNER.words.categories).map(([k, l]) => [k, l[0]?.replace(/\*/g, "")]));   // the sample's words
const freeze = (x) => { if (x && typeof x === "object") Object.values(Object.freeze(x)).forEach(freeze); return x; };

let made = 0;
const row = (date, amount, name, more = {}) => ({ id: `t${++made}`, accountId: "a", amount: String(amount), date, description: name, counterparty: name, category: "uncategorized", status: "posted", ...more });
const account = (id, more = {}) => ({ id, name: id, institution: "Example Bank", type: "depository", subtype: "checking", currency: "USD", ledger: "100.00", available: "100.00", balanceDate: "2026-12-30", balanceAt: "2026-12-30T12:00:00.000Z", source: "feed", ...more });
const card = (id, more = {}) => account(id, { type: "credit", subtype: "credit_card", ledger: "-10.00", ...more });
const day = (from, n) => new Date(Date.parse(from) + n * 86400000).toISOString().slice(0, 10);
// The same day of each month up to the last one given, newest last.
const monthly = (last, prices, name, more) => prices.map((price, i) => { const d = new Date(`${last}T00:00:00Z`); d.setUTCMonth(d.getUTCMonth() - (prices.length - 1 - i)); return row(d.toISOString().slice(0, 10), price, name, more); });
const every = (last, days, prices, name, more) => prices.map((price, i) => row(day(last, -days * (prices.length - 1 - i)), price, name, more));
const times = (n, price) => Array(n).fill(price);
// Records that reach back two years, up to yesterday, with a shop so that no day is empty of life.
const BASE = () => [row("2024-12-01", "3.21", "Paper"), row("2026-12-29", "4.32", "Paper")];
const set = ({ rows = [], accounts = [account("a")], items = [], settings = {}, base = BASE() } = {}) => ({
  "finance-data": { accounts: Object.fromEntries(accounts.map((x) => [x.id, x])), transactions: Object.fromEntries([...base, ...rows].map((x) => [x.id, x])), lastSync: "2026-12-30T12:00:00.000Z" },
  "analysis-settings": { runway: { items }, ...settings } });
const work = (given, owner = OWNER, now = NOW) => subscriptions(freeze(set(given)), owner, { now }).subscriptions;
const list = (...rows) => work({ rows: rows.flat() }).value;
const brief = (one) => [one.name, one.every, one.amount, one.times, one.perYear];
const kinds = (one) => one.reasons.map((reason) => reason.kind);

test("SUBS-1 the example of the spec", () => {
  const { listed: [one], totals } = list(monthly("2026-12-05", times(3, 12), "Kite Weekly"));
  assert.deepEqual([one.every, one.next, one.perYear, one.perMonth, one.times, one.onlyTwice, one.kind], ["month", "2027-01-05", 144, 12, 3, false, "subscription"]);
  assert.deepEqual(totals, { all: { count: 1, perYear: 144, perMonth: 12 }, subscriptions: { count: 1, perYear: 144, perMonth: 12 }, bills: { count: 0, perYear: 0, perMonth: 0 } });
});
test("SUBS-1 every pace, and what it costs a year", () => {
  for (const [days, n, id, perYear] of [[7, 5, "week", 520], [14, 5, "two_weeks", 260], [28, 5, "four_weeks", 130], [61, 3, "two_months", 60], [91, 3, "quarter", 40], [182, 3, "half_year", 20], [365, 2, "year", 10]]) {
    const { listed } = list(every("2026-12-20", days, times(n, 10), "Kite Weekly"));
    assert.deepEqual(listed.map(brief), [["Kite Weekly", id, 10, n, perYear]]);
  }
});
test("SUBS-1 a day that moves with weekends, a short month and one missing payment", () => {
  assert.equal(list(["2026-08-31", "2026-09-30", "2026-10-30", "2026-11-30"].map((d) => row(d, 9, "Kite"))).listed[0].next, "2026-12-31");
  assert.equal(list(["2026-10-15", "2026-11-15", "2026-12-15"].map((d) => row(d, 9, "Kite"))).listed[0].next, "2027-01-15");
  assert.equal(work({ rows: ["2026-11-30", "2026-12-30", "2027-01-30", "2027-02-28"].map((d) => row(d, 9, "Kite")) }, OWNER, new Date("2027-03-02T18:00:00Z")).value.listed[0].next, "2027-03-30");
  assert.equal(list(["2026-10-31", "2026-11-30", "2026-12-28"].map((d) => row(d, 9, "Kite"))).listed[0].every, "month");
  const gap = ["2026-06-05", "2026-07-05", "2026-08-05", "2026-10-05", "2026-11-05", "2026-12-05"].map((d) => row(d, 9, "Kite"));
  assert.deepEqual(list(gap).listed.map((one) => [one.every, one.times]), [["month", 6]]);
  assert.deepEqual(list(gap, row("2026-06-20", 70, "Kite"), row("2026-09-28", 80, "Kite")).listed.map((one) => [one.every, one.times]), [["month", 6]]);
});
test("SUBS-1 two charges are enough only when nothing else says otherwise", () => {
  assert.equal(list(monthly("2026-12-05", [9, 9], "Kite")).listed[0].onlyTwice, true);
  assert.equal(list(monthly("2026-12-05", [9, 12], "Kite")).listed.length, 0);
  assert.equal(list(monthly("2026-12-05", [9, 9], "Kite"), row("2026-12-11", 31, "Kite")).listed.length, 0);
  assert.equal(list(every("2026-12-20", 7, times(3, 9), "Kite")).listed.length, 0);
  assert.equal(list(every("2026-12-20", 61, times(2, 9), "Kite")).listed.length, 0);
});
test("SUBS-2 everyday shopping is not listed", () => {
  const shop = Array.from({ length: 60 }, (_, i) => row(day("2026-12-28", -i * 5), 20 + (i * 37) % 60, C.groceries));
  const coffee = Array.from({ length: 200 }, (_, i) => row(day("2026-12-28", -i), 4.5, "Corner Beans"));
  const lunch = every("2026-12-27", 7, times(20, 11), C.dining), busy = Array.from({ length: 80 }, (_, i) => row(day("2026-12-28", -i * 4), 5 + (i * i * 7) % 90, "Everything Store"));
  assert.deepEqual(list(shop, coffee, lunch, busy).listed.map(brief), []);
});
test("SUBS-2 a few purchases a year in a shop are not a subscription, unless they are filed as one", () => {
  const busy = [40, 100, 163, 290].map((n, i) => row(day("2026-12-28", -n), 31 + i * 9, "Rope Store")), more = { category: "subscriptions" };
  assert.deepEqual(list(busy, every("2026-12-10", 182, times(4, 20), "Rope Store")).listed.map(brief), []);
  assert.deepEqual(list(busy, every("2026-12-10", 182, times(4, 20), "Rope Store", more)).listed.map(brief), [["Rope Store", "half_year", 20, 4, 40]]);
  assert.deepEqual(list(busy, every("2026-12-10", 365, times(2, 20), "Rope Store", more)).listed.map(brief), [["Rope Store", "year", 20, 2, 20]]);
  assert.equal(list(["2026-10-02", "2026-11-05", "2026-12-10"].map((d) => row(d, 20, "Rope"))).listed.length, 1);
  assert.equal(list(["2026-10-02", "2026-11-07", "2026-12-12"].map((d) => row(d, 20, "Rope"))).listed.length, 1);
  assert.equal(list(["2026-10-01", "2026-11-06", "2026-12-12"].map((d) => row(d, 20, "Rope"))).listed.length, 0);   // drifts, near no one day
});
test("SUBS-2 a subscription inside a busy shop is found", () => {
  const busy = Array.from({ length: 80 }, (_, i) => row(day("2026-12-28", -i * 4), 5 + (i * i * 7) % 90, "Everything Store"));
  assert.deepEqual(list(busy, monthly("2026-12-09", times(8, 14.99), "Everything Store")).listed.map(brief), [["Everything Store", "month", 14.99, 8, 179.88]]);
});
test("SUBS-2 two at one merchant are two, and a stopped one does not turn into the other", () => {
  const app = list(monthly("2026-12-05", times(9, 2.99), "App Shop"), monthly("2026-12-18", times(7, 9.99), "App Shop"));
  assert.deepEqual(app.listed.map(brief), [["App Shop", "month", 9.99, 7, 119.88], ["App Shop", "month", 2.99, 9, 35.88]]);
  const one = list(monthly("2026-08-05", times(6, 9.99), "App Shop"), monthly("2026-12-08", times(9, 14.99), "App Shop"));
  assert.deepEqual([one.listed.map(brief), one.stopped.map(brief), one.rises], [[["App Shop", "month", 14.99, 9, 179.88]], [["App Shop", "month", 9.99, 6, 119.88]], []]);
  for (const other of ["2026-12-18", "2026-12-05", "2026-12-27"]) {
    const twice = list(monthly("2026-12-05", times(6, 8), "Kite"), monthly(other, times(6, 8), "Kite"));
    assert.deepEqual(twice.listed.map((x) => [x.times, kinds(x)]), [[6, ["twice"]], [6, ["twice"]]], other);
  }
});
test("SUBS-2 a refund in full, and what the owner said is not a bill", () => {
  const rows = [...monthly("2026-12-05", times(4, 9), "Kite")];
  assert.equal(list(rows, row("2026-12-09", -9, "Kite")).stopped[0].times, 3);
  assert.equal(list(rows, row("2026-12-09", -4, "Kite")).listed[0].times, 4);
  const yearly = every("2026-12-01", 365, [50, 50], "Kite");
  assert.equal(list(yearly, row("2026-12-03", -50, "Kite")).listed.length, 0);
  assert.equal(work({ rows, settings: { dismissedBills: ["kite"] } }).value.listed.length, 0);
  assert.equal(list(monthly("2026-12-05", times(4, 9), "Interest charge")).listed.length, 0);
  assert.equal(list(monthly("2026-12-05", times(4, 9), OWNER.plan.neverBills[0])).listed.length, 0);
});
test("SUBS-2 only posted purchases up to today", () => {
  const rows = monthly("2026-12-05", times(3, 9), "Kite");
  assert.equal(work({ rows: [...rows.slice(0, 2), { ...rows[2], status: "pending" }] }).value.stopped[0].times, 2);
  assert.equal(list(rows, row("2027-01-05", 9, "Kite")).listed[0].times, 3);
  assert.equal(list(monthly("2026-12-05", times(5, 300), OWNER.words.lenders[0] + " loan payment")).listed.length, 0);
});
test("SUBS-3 the example of the spec", () => {
  const value = list(monthly("2026-12-05", [...times(8, 10), 12.5, 12.5], "Kite")), [one] = value.listed;
  assert.deepEqual(one.rise, { from: 10, to: 12.5, since: "2026-11-05", percent: 25, perYear: 30 });
  assert.deepEqual([one.amount, one.changes, value.rises], [12.5, [{ date: "2026-11-05", from: 10, to: 12.5 }], [one.id]]);
});
test("SUBS-3 a rise at the last charge, one beside another subscription, and a yearly one", () => {
  assert.equal(list(monthly("2026-12-05", [...times(5, 10), 13], "Kite")).listed[0].rise.since, "2026-12-05");
  const both = list(monthly("2026-12-05", [...times(8, 10), 13], "Kite"), monthly("2026-12-19", times(8, 4), "Kite"));
  assert.deepEqual(both.listed.map((x) => [x.amount, x.times, x.rise?.from ?? null]), [[13, 9, 10], [4, 8, null]]);
  for (const days of [363, 365, 368]) assert.deepEqual(list(every("2026-12-05", days, [100, 120], "Kite")).listed[0].rise, { from: 100, to: 120, since: "2026-12-05", percent: 20, perYear: 20 });
});
test("SUBS-3 what is no rise now: long ago, a fall, a rounding, and a bill that changes most times", () => {
  assert.equal(list(monthly("2026-12-05", [...times(3, 10), ...times(14, 13)], "Kite")).listed[0].rise, null);
  assert.equal(list(monthly("2026-12-05", [...times(5, 13), 10], "Kite")).listed[0].rise, null);
  assert.equal(list(monthly("2026-12-05", [...times(5, 100), 100.4], "Kite")).listed[0].rise, null);
  const [power] = list(monthly("2026-12-05", [80, 95, 60, 72, 110, 93], C.utilities)).listed;
  assert.deepEqual([power.rise, power.changes, power.varies, power.amount, power.kind, power.perYear], [null, [], { low: 60, high: 110 }, 85, "bill", 1020]);
});
test("SUBS-3 small steps within a year add up", () => {
  const { rise } = list(monthly("2026-12-05", [100, 100.9, 101.8, 102.7, 103.6, 104.5], "Kite")).listed[0];
  assert.deepEqual([rise.from, rise.to, rise.percent], [100, 104.5, 4.5]);
});
const item = (more) => ({ id: "i", name: "Kite club", amount: 9, kind: "subscription", everyMonths: 1, dueDay: 5, decision: "keep", match: "kite", ...more });
test("SUBS-4 charged after it was cancelled", () => {
  const rows = monthly("2026-12-05", times(6, 9), "Kite"), said = (more) => kinds(work({ rows, items: [item(more)] }).value.listed[0]);
  assert.deepEqual(said({ decision: "cancelled", cancelledOn: "2026-11-20" }), ["after_cancel"]);
  assert.deepEqual(said({ decision: "cancelled", cancelledOn: "2026-12-20" }), []);
  assert.deepEqual(said({}), []);
});
test("SUBS-4 the only thing on a card", () => {
  const accounts = [account("a"), card("Drawer card")], rows = monthly("2026-12-05", times(4, 40), "Kite", { accountId: "Drawer card" });
  assert.deepEqual(kinds(work({ rows, accounts }).value.listed[0]), ["lone_card"]);
  assert.deepEqual(kinds(work({ rows: [...rows, row("2026-12-10", 5, "Bread", { accountId: "Drawer card" })], accounts }).value.listed[0]), []);
  assert.deepEqual(kinds(work({ rows, accounts, items: [item({})] }).value.listed[0]), []);
  assert.deepEqual(kinds(work({ rows: monthly("2026-12-05", times(4, 40), "Kite") }).value.listed[0]), []);   // not a card
});
test("SUBS-4 rare or small, only when it was entered nowhere", () => {
  const rare = every("2026-06-05", 365, [50, 50], "Kite"), small = monthly("2026-12-05", times(8, 9), "Kite");
  assert.deepEqual(kinds(list(rare).listed[0]), ["rare"]);
  assert.deepEqual(kinds(list(small).listed[0]), ["small"]);
  assert.deepEqual(kinds(list(small.slice(3)).listed[0]), []);
  for (const rows of [rare, small]) {
    assert.deepEqual(kinds(work({ rows, items: [item({})] }).value.listed[0]), []);
    const { value } = work({ rows, settings: { manualBills: [{ id: "b", name: "Kite", amount: 9, dueDay: 5 }] } });
    assert.deepEqual([kinds(value.listed[0]), value.listed[0].entered.name, value.forgotten], [[], "Kite", []]);
  }
  assert.deepEqual(kinds(list(monthly("2026-12-05", times(8, 9), C.utilities)).listed[0]), []);
});
test("SUBS-4 what was entered finds its charges under another name, with its kind", () => {
  const rows = [...monthly("2026-09-05", times(3, 9), "KITE CLUB 0042"), ...monthly("2026-12-05", times(3, 9), "Kite Co")];
  const { value } = work({ rows, items: [item({ kind: "bill" })] });
  assert.deepEqual(value.listed.map((x) => [x.name, x.times, x.kind, x.entered.amount]), [["Kite club", 6, "bill", 9]]);
  const rent = monthly("2026-12-01", times(4, 700), "Kite transfer", { category: "transfer" });
  assert.ok(work({ rows: rent, items: [item({ kind: "housing", amount: 700 })] }).value.listed.length === 1);
});
test("SUBS-2 two that take turns are two, and one every two weeks is one", () => {
  const both = (a, b, more = {}) => work({ rows: [...monthly("2026-12-05", a, "Kite"), ...monthly("2026-12-20", b, "Kite")], ...more }).value;
  assert.deepEqual(both(times(6, 8), times(6, 10)).listed.map(brief), [["Kite", "month", 10, 6, 120], ["Kite", "month", 8, 6, 96]]);
  const up = both(times(6, 8), [...times(4, 10), 12, 12]);
  assert.deepEqual([up.listed.map((x) => x.amount), up.listed[0].rise.percent, up.totals.all.perYear], [[12, 8], 20, 240]);
  assert.equal(list(monthly("2026-12-01", times(6, 500), "Kite"), monthly("2026-12-16", times(6, 500), "Kite")).totals.all.perYear, 12000);
  assert.deepEqual(list(every("2026-12-20", 14, times(12, 9), "Kite")).listed.map((x) => x.every), ["two_weeks"]);
  assert.deepEqual(list(every("2026-06-01", 365, times(2, 50), "Kite"), every("2026-12-01", 365, times(2, 90), "Kite")).listed.map((x) => [x.every, x.amount]), [["year", 90], ["year", 50]]);
});
test("SUBS-3 a price that rises every time, and one that more than doubles", () => {
  const of = (rows) => list(rows).listed.map((x) => [x.amount, x.rise?.from ?? null, x.varies]);
  for (const prices of [[100, 110, 120], [100, 110, 120, 130]]) assert.deepEqual(of(every("2026-12-01", 365, prices, "Kite").slice(-3)), [[prices.at(-1), prices.at(-2), null]]);
  assert.deepEqual(of(every("2026-12-01", 91, [30, 33, 36], "Kite")), [[36, 30, null]]);
  assert.deepEqual(of(monthly("2026-12-05", [10, 10, 11, 11, 12, 12], "Kite")), [[12, 10, null]]);
  assert.deepEqual(of(monthly("2026-12-05", [...times(8, 5), 10.5], "Kite")), [[10.5, 5, null]]);
  const heat = list(monthly("2026-12-05", [120, 110, 60, 28, 25, 24, 25, 26, 30, 70, 110], C.utilities)).listed[0];
  assert.deepEqual([heat.varies, heat.rise], [{ low: 24, high: 120 }, null]);
  assert.equal(list(monthly("2026-12-05", [31, 48, 27, 44], "Rope store")).listed.length, 0);
});
test("SUBS-3 the day of a rise is not before the price it is compared with", () => {
  const { rise } = list(monthly("2026-12-05", [...times(3, 110), ...times(6, 120), 120.7, 121.4, 122.1, 122.7, 122.7, 122.7, 122.7, 122.7, 122.7, 122.7, 122.7], "Kite")).listed[0];
  assert.ok(!rise || rise.since > "2025-12-05");
});
test("SUBS-4 several entries, and a loan", () => {
  const pro = monthly("2026-12-05", times(4, 9), "Kite Pro"), cancelled = { decision: "cancelled", cancelledOn: "2026-10-20" };
  assert.deepEqual(kinds(work({ rows: pro, items: [item({}), item({ id: "p", name: "Pro", match: "kite pro", ...cancelled })] }).value.listed[0]), ["after_cancel"]);
  const two = work({ rows: [...monthly("2026-12-05", times(4, 9), "Kite"), ...monthly("2026-12-18", times(4, 20), "Kite")], items: [item(cancelled), item({ id: "b", name: "Big", amount: 20 })] }).value;
  assert.deepEqual(two.listed.map((x) => [x.name, kinds(x)]), [["Big", []], ["Kite club", ["after_cancel"]]]);
  assert.equal(work({ rows: monthly("2026-12-05", times(4, 300), "Kite Motors"), items: [item({ kind: "loan", match: "kite motors", amount: 300 })] }).value.listed.length, 0);
  const beside = work({ rows: [...monthly("2026-12-05", times(6, 2), "Kite One"), ...monthly("2026-12-09", [38, 61, 40, 55, 44, 50], "Kite Phone")], items: [item({ amount: 2, matchAmount: true })] }).value;
  assert.deepEqual(beside.listed.map((x) => [x.name, x.entered?.amount ?? null]), [["Kite Phone", null], ["Kite club", 2]]);
  assert.equal(work({ rows: monthly("2026-12-05", times(4, 9), "Amazon Thing"), items: [item({ match: "on" })] }).value.listed[0].entered, null);
  assert.deepEqual(kinds(work({ rows: monthly("2026-12-05", times(8, 9), "Kite club"), items: [item({ match: "" })] }).value.listed[0]), []);
});
test("SUBS-5 one that paused and came back is one", () => {
  for (const n of [2, 3]) {
    const value = list(monthly("2026-08-05", times(6, 9), "Kite"), monthly("2026-12-08", times(n, 9), "Kite"));
    assert.deepEqual([value.listed.map((x) => x.times), value.stopped.length], [[6 + n], 0]);
  }
});
test("SUBS-2 one price on irregular days is shopping", () => {
  let seed = 7;
  const random = () => (seed = seed * 48271 % 2147483647) / 2147483647, on = (days) => list(days.map((n) => row(day("2026-12-29", -n), 10, "Kiosk"))).listed.length;
  assert.equal(on(Array.from({ length: 30 }, (_, i) => (7 * i * i + 5 * i) % 365)), 0);
  for (const n of [30, 16]) {
    const found = Array.from({ length: 100 }, () => on(Array.from({ length: n }, () => Math.floor(random() * 365)))).filter(Boolean).length;
    if (process.env.SHOW) console.log(n, found);
    assert.ok(found <= 5, `${found} of 100 with ${n}`);
  }
});
test("SUBS-2 what the second review found", () => {
  const on = (...days) => days.map((d) => row(d, 10, "Kite"));
  assert.equal(list(on("2026-07-03", "2026-07-10", "2026-12-18", "2026-12-25")).listed.length, 0);
  assert.equal(list(on("2026-02-05", "2026-03-07", "2026-11-03", "2026-12-06")).listed.length, 0);
  for (const [n, late] of [[20, [7, 12]], [8, [3, 4]]]) {
    const rows = Array.from({ length: n }, (_, i) => row(day("2026-12-20", -14 * (n - 1 - i) + (late.includes(i) ? 2 : 0)), 10, "Kite"));
    assert.deepEqual(list(rows).listed.map((x) => [x.every, x.times, x.perYear, kinds(x).includes("twice")]), [["two_weeks", n, 260, false]]);
  }
  assert.equal(list(every("2026-12-05", 91, [20, 60, 250], "Rope")).listed.length, 0);
  assert.equal(list(monthly("2026-12-05", [10, 10, 45], "Rope")).listed.length, 0);
});
test("SUBS-4 an entry whose amount has to fit, under another name and after a rise", () => {
  const named = work({ rows: [...monthly("2026-09-05", times(6, 9), "KITE CLUB 0042"), ...monthly("2026-12-05", times(3, 9), "Kite Co")], items: [item({ matchAmount: true })] }).value;
  assert.deepEqual([named.listed.map((x) => x.times), named.stopped.length], [[9], 0]);
  const rose = work({ rows: monthly("2026-12-05", [...times(5, 7), 9, 9], "Kite Co"), items: [item({ matchAmount: true })] }).value;
  assert.deepEqual(rose.listed.map((x) => [x.name, x.times, x.rise.from]), [["Kite club", 7, 7]]);
});
test("SUBS-2 twice a month, moved from weekends to Monday, is two monthly charges", () => {
  const monday = (date) => { const d = new Date(`${date}T00:00:00Z`).getUTCDay(); return day(date, d === 6 ? 2 : d === 0 ? 1 : 0); };
  for (const days of [["05", "20"], ["04", "19"], ["01", "16"], ["15", "30"]]) {
    const rows = ["07", "08", "09", "10", "11", "12"].flatMap((m) => days.map((d) => monday(`2026-${m}-${d}`))).filter((d) => d <= "2026-12-30").map((d) => row(d, 100, "Kite"));
    for (const more of [[], [row("2026-08-11", 31, "Kite"), row("2026-10-13", 77, "Kite")]]) {
      const value = list(rows, more);
      assert.deepEqual([value.totals.all.perYear, value.listed.map((x) => x.every), value.stopped.length], [2400, ["month", "month"], 0], `${days} ${more.length}`);
    }
  }
});
test("SUBS-4 an entry whose amount has to fit hides no other merchant", () => {
  const rows = [...monthly("2026-12-05", times(6, 45), "Kite Gym"), ...monthly("2026-12-17", [40, 52, 38, 61, 45, 50], "Kite Phone")];
  assert.deepEqual(work({ rows, items: [item({ amount: 45, matchAmount: true })] }).value.listed.map((x) => [x.every, x.times]), [["month", 6], ["month", 6]]);
});
test("SUBS-2 what is left out is left out under every name, also a very long one", () => {
  const rows = [...monthly("2026-09-05", times(5, 9), "Kite Old"), ...monthly("2026-12-05", times(3, 9), "Kite New")], long = `${"kite ".repeat(24)}more`;
  for (const matchAmount of [false, true]) {
    const value = work({ rows, settings: { dismissedBills: ["kite new"], runway: { items: [item({ matchAmount })] } } }).value;
    assert.deepEqual([value.listed.length, value.stopped.length], [0, 0]);
  }
  const both = [...monthly("2026-12-05", times(4, 9), "Kite Music"), ...monthly("2026-12-18", times(4, 20), "Kite Storage")];
  assert.deepEqual(work({ rows: both, settings: { dismissedBills: ["kite music"], runway: { items: [item({})] } } }).value.listed.map((x) => x.amount), [20]);
  const { key } = list(monthly("2026-12-05", times(3, 9), long)).listed[0];
  assert.equal(work({ rows: monthly("2026-12-05", times(3, 9), long), settings: { dismissedBills: [key] } }).value.listed.length, 0);
});
test("SUBS-6 rows that cannot be right", () => {
  const value = list(monthly("2026-12-05", times(3, 9), "Kite"), monthly("2026-12-05", times(3, "1e307"), "Huge"), monthly("2026-12-05", times(3, 7), "Rope", { counterparty: " " }));
  assert.deepEqual([value.listed.map((x) => x.name), value.totals.all.perYear], [["Kite", "Rope"], 192]);
});
test("SUBS-5 stopped, counted to the newest record", () => {
  const rows = monthly("2026-10-05", times(5, 9), "Kite"), value = list(rows);
  assert.deepEqual([value.listed.length, value.stopped.map((x) => x.last), value.totals.all.perYear], [0, ["2026-10-05"], 0]);
  assert.equal(work({ rows, base: [row("2024-12-01", 3, "Paper"), row("2026-10-20", 3, "Paper")] }).value.listed.length, 1);
  assert.equal(list(monthly("2025-10-05", times(5, 9), "Kite")).stopped.length, 0);
});
test("SUBS-5 what began in the last weeks", () => {
  const value = list(monthly("2026-12-20", times(2, 9), "Kite"), monthly("2026-12-05", times(6, 9), "Rope"));
  assert.deepEqual(value.started, [value.listed.find((x) => x.name === "Kite").id]);
});
test("SUBS-6 missing, short or old is said", () => {
  const rows = monthly("2026-12-05", times(3, 9), "Kite"), full = work({ rows });
  assert.deepEqual([full.complete, full.doubts], [true, []]);
  const none = work({ rows }, null);
  assert.deepEqual([none.value, none.shown, none.complete], [null, "Not known", false]);
  assert.match(work({ rows, base: [row("2026-09-01", 3, "Paper")] }).doubts.join(), /once a year cannot be recognised/);
  const owner = copy(OWNER); delete owner.plan;
  assert.match(work({ rows }, owner).doubts.join(), /repeating charges are not bills.*leave purchases out/);
  const gap = card("Gap card", { institution: `Made-up ${OWNER.plan.unlistedCards[0].replace(/\*/g, "")}` });
  assert.match(work({ rows, accounts: [account("a"), gap] }).doubts.join(), /Gap card can leave purchases out/);
  assert.match(work({ rows: [...rows, row("2026-12-01", 5, "")] }).doubts.join(), /1 purchase\(s\) have no name/);
  assert.match(work({ rows: [...rows, { ...rows[0], id: "p", status: "pending", date: "2026-12-29" }] }).doubts.join(), /pending/);
});
test("SUBS-7 it loads in a page, changes nothing and reaches nothing", () => {
  const page = vm.createContext({});
  for (const file of ["figures.js", "plan.js", "subscriptions.js"]) vm.runInContext(read(file), page);
  assert.equal(typeof page.FinanceSubscriptions.subscriptions, "function");
  assert.doesNotMatch(read("subscriptions.js"), /\bfetch\b|XMLHttp|Date\.now|new Date\(\)|process\.|innerHTML/);
  assert.ok(subscriptions(freeze(copy(OLDER)), OWNER, { now: NOW }).subscriptions.value);
});
test("SUBS-7 volume", () => {
  const some = (n, make) => Array.from({ length: n }, (_, i) => make(i));
  const shapes = {
    onePrice: some(20000, (i) => row(day("2026-12-28", -(i % 700)), 9, "Kite")),
    sparse: some(20000, (i) => row(day("2026-12-28", -i * 2), 9, "Kite")),
    twins: some(20000, (i) => row(day("2026-12-28", -(i % 2) * 30 - (i % 600)), 1 + Math.floor(i / 2) / 100, "Kite")),
    merchants: some(20000, (i) => row(day("2026-12-28", -(i % 4) * 30), 9, `Kite ${String.fromCharCode(97 + i % 26)}${Math.floor(i / 4).toString(36)}x`)),
    prices: some(20000, (i) => row(day("2026-12-28", -(i % 700)), 1 + (i * 7919) % 9000 / 100, "Kite")),
  };
  for (const [name, rows] of Object.entries(shapes)) {
    const start = process.hrtime.bigint();
    work({ rows, items: some(100, (i) => item({ id: `i${i}`, match: `rope ${i}` })) });
    const seconds = Number(process.hrtime.bigint() - start) / 1e9;
    if (process.env.SHOW) console.log(name, seconds);
    assert.ok(seconds < 10, `${name} took ${seconds}`);
  }
});
