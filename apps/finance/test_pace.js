// FIN-08. Every name, amount and account here is made up. Run: node test_pace.js
"use strict";
const assert = require("node:assert/strict"), fs = require("node:fs"), path = require("node:path"), vm = require("node:vm"), { test } = require("node:test"), { spawnSync } = require("node:child_process");
const read = (name) => fs.readFileSync(path.join(__dirname, name), "utf8"), json = (name) => JSON.parse(read(name)), copy = (x) => JSON.parse(JSON.stringify(x));
const { pace, record } = require("./pace.js"), { figures } = require("./figures.js"), OWNER = json("owner.sample.json"), OLDER = json("older-records.json"), NOW = new Date("2026-12-30T18:00:00Z");
const CASES = [...json("figures-cases.json").cases.map(({ files }) => ({ files, now: json("figures-cases.json").now })), ...json("plan-cases.json").cases];
const LENDER = OWNER.words.lenders[0], ISSUER = OWNER.words.cardIssuers[0].words[0], PAY = OWNER.profile.employerMatch, GAPS = `Made-up Card (${OWNER.plan.unlistedCards[0].replace(/\*/g, "")})`;
const freeze = (x) => { if (x && typeof x === "object") Object.values(Object.freeze(x)).forEach(freeze); return x; };

const row = (id, amount, description, date = "2026-12-28", more = {}) => ({ id, accountId: "a", amount, date, description, counterparty: description, category: "uncategorized", status: "posted", ...more });
const account = (id, ledger, more = {}) => ({ id, name: id, institution: "Example Bank", type: "depository", subtype: "checking", currency: "USD", ledger, available: ledger, balanceDate: "2026-12-30", balanceAt: "2026-12-30T12:00:00.000Z", source: "feed", ...more });
const card = (id, ledger, more = {}) => account(id, ledger, { type: "credit", subtype: "credit_card", ...more });
const item = (more = {}) => ({ id: "c", name: "Room", amount: 300, kind: "housing", everyMonths: 1, dueDay: 5, decision: "keep", match: "paper room", ...more });
const MONTHS = ["07", "08", "09", "10", "11", "12"];
// 1.00 on five days of each month up to 29 December, and the room on the 5th.
const STEADY = MONTHS.flatMap((month) => ["02", "09", "16", "23", "29"].map((day) => row(`s${month}${day}`, "1.00", "Paper shop", `2026-${month}-${day}`))), ROOM = MONTHS.map((month) => row(`r${month}`, "300.00", "Paper room", `2026-${month}-05`));
const set = ({ accounts = [account("a", "1000.00")], base = [...STEADY, ...ROOM], rows = [], settings = {}, runway = {}, items = [item()], budget = { monthlySpendLimit: 1000 }, data = {}, more = {} } = {}) => ({
  "finance-data": { accounts: Object.fromEntries(accounts.map((x) => [x.id, x])), transactions: Object.fromEntries([...base, ...rows].map((x) => [x.id, x])), lastSync: "2026-12-30T12:00:00.000Z", ...data },
  "analysis-settings": { runway: { monthlyIncome: 0, items, ...runway }, ...settings }, "budget-settings": budget, ...more });
const work = (records, owner = OWNER, now = NOW) => pace(records, owner, { now });
const rate = (options, owner, now) => work(set(options), owner, now).runRate, left = (options, now) => work(set(options), OWNER, now).left;
const dayOf = (figure, date) => figure.value.days.find((day) => day.date === date);

test("PACE-1 a month's money, by a person's count", () => {
  const pays = MONTHS.map((month) => row(`p${month}`, "-2000.00", PAY, `2026-${month}-15`)), loans = MONTHS.map((month) => row(`l${month}`, "200.00", LENDER, `2026-${month}-20`));
  const f = rate({ rows: [...pays, ...loans, row("k", "40.00", "Kite club", "2026-12-10"), row("r", "-10.00", "Kite club refund", "2026-12-11", { accountId: "c" }), row("t", "7.00", "Kite club", "2026-12-30")], accounts: [account("a", "1.00"), card("c", "-1.00")], runway: { monthlyIncome: 1500 } });
  const { month, before, heading, through, months, entered } = f.value;
  assert.equal(through, "2026-12-29");   // today is not over
  assert.deepEqual(month, { from: "2026-11-28", to: "2026-12-27", out: 535, everyday: 35, bills: 300, loans: 200, in: 2000, net: 1465 });
  assert.deepEqual(before, { months: 3, out: 505, in: 2000, net: 1495 });
  assert.deepEqual(heading, { out: { change: 30, way: "up" }, in: { change: 0, way: "steady" }, net: { change: -30, way: "steady" } });
  assert.deepEqual(months.map(({ from, to }) => [from, to]), [["2026-08-28", "2026-09-27"], ["2026-09-28", "2026-10-27"], ["2026-10-28", "2026-11-27"], ["2026-11-28", "2026-12-27"]]);
  assert.equal(entered, 1500);
  assert.equal(rate({ runway: { monthlyIncome: undefined } }).value.entered, null);
});
test("PACE-1 no doubt when nothing is missing", () => {
  const f = work(set());
  assert.deepEqual([f.runRate, f.daily, f.left].map((part) => [part.complete, part.doubts, part.unknown]), Array(3).fill([true, [], []]));
});
test("PACE-1 what a debt payment is", () => {
  const out = (text, more = {}, options = {}) => { const f = rate({ accounts: [account("a", "1.00"), card("c", "-1.00")], rows: [row("x", "80.00", text, "2026-12-12", more), row("c", "1.00", "Paper shop", "2026-12-28", { accountId: "c" })], ...options }); return [f.value.month.loans, f.value.month.bills, /could be for a loan or for a card/.test(f.doubts.join())]; };
  assert.deepEqual(out(LENDER), [80, 300, false]);
  assert.deepEqual(out(`${ISSUER} payment thank you`), [0, 300, false]);
  assert.deepEqual(out("Credit card payment"), [0, 300, false]);
  assert.deepEqual(out("Boat loan payment"), [80, 300, false]);
  assert.deepEqual(rate({ rows: [row("x", "80.00", "Kite club", "2026-12-12")], settings: { overrides: { x: "debt_payment" } } }).doubts, ["Debt payments that could be for a loan or for a card are not counted: $80.00 in the month up to 2026-12-27."]);
  assert.deepEqual(out("Boat loan payment", {}, { items: [item(), item({ id: "b", name: "Boat", kind: "loan", amount: 80, dueDay: 12, match: "boat loan" })] }), [80, 300, false]);
  assert.deepEqual(out("Online transfer to landlady", {}, { items: [item(), item({ id: "b", name: "Attic", amount: 80, dueDay: 12, match: "landlady" })] }), [0, 380, false]);   // a rent paid by transfer
  assert.deepEqual(out("Online transfer to savings"), [0, 300, false]);
});
test("PACE-1 a month ends on the same day of every month, and a last day stays a last day", () => {
  const spans = (day) => rate({ base: ["2025-06-01", "2025-06-15"].map((date, i) => row(`o${i}`, "1.00", "Paper shop", date)), rows: [row("n", "1.00", "Paper shop", day)], items: [] }, OWNER, new Date(`${day}T18:00:00Z`).getTime() ? new Date(Date.parse(`${day}T18:00:00Z`) + 86400000) : NOW).value.months.map(({ from, to }) => `${from} ${to}`);
  assert.deepEqual(spans("2026-02-28"), ["2025-11-01 2025-11-30", "2025-12-01 2025-12-31", "2026-01-01 2026-01-31", "2026-02-01 2026-02-28"]);
  assert.deepEqual(spans("2026-03-30"), ["2025-11-28 2025-12-27", "2025-12-28 2026-01-27", "2026-01-28 2026-02-27", "2026-02-28 2026-03-27"]);
  assert.deepEqual(spans("2026-01-15"), ["2025-09-16 2025-10-15", "2025-10-16 2025-11-15", "2025-11-16 2025-12-15", "2025-12-16 2026-01-15"]);
});

test("PACE-2 the heading, and what counts as steady", () => {
  const way = (amount, date = "2026-12-10") => rate({ rows: [row("x", amount, "Kite club", date)] }).value.heading.out;
  assert.deepEqual([way("25.00"), way("25.01")], [{ change: 25, way: "steady" }, { change: 25.01, way: "up" }]);
  assert.deepEqual(way("90.00", "2026-10-10"), { change: -30, way: "down" });
  const large = (amount) => rate({ items: [item({ amount: 1000 })], base: [...STEADY, ...ROOM.map((r) => ({ ...r, amount: "995.00" }))], rows: [row("x", amount, "Kite club", "2026-12-10")] }).value.heading.out.way;
  assert.deepEqual([large("50.00"), large("50.01")], ["steady", "up"]);   // 5 percent of 1,000
});
test("PACE-2 only whole months are compared, and none is said", () => {
  const months = (first) => rate({ base: [...STEADY, ...ROOM].filter((r) => r.date >= first), rows: [row("f", "1.00", "Paper shop", first)] }).value;
  assert.equal(months("2026-09-28").before.months, 2);
  assert.equal(months("2026-09-29").before.months, 1);
  const none = months("2026-11-15");
  assert.deepEqual([none.before, none.heading, none.month.out], [null, null, 305]);
});

test("PACE-3 the days add up to the month of the Spending card", () => {
  for (const { files, now } of [{ files: OLDER, now: +NOW }, ...CASES]) {
    const at = new Date(now), records = copy(files); delete records["finance-data"].manualSpendingEstimate;
    const f = work(freeze(records), OWNER, at), month = figures(records, OWNER, { now: at }).month;
    if (!f.daily.value) { assert.ok(f.daily.unknown.length); continue; }
    const sum = f.daily.value.days.filter((day) => day.date.slice(0, 7) === f.today.slice(0, 7)).reduce((n, day) => n + Math.round(day.spent * 100), 0);
    assert.equal(sum, Math.round(month.value.headline * 100));
  }
});
test("PACE-3 a day, its commitments, what is pending and what has not come", () => {
  const f = work(set({ rows: [row("k", "12.50", "Kite club", "2026-12-05"), row("b", "-2.50", "Kite club refund", "2026-12-05", { accountId: "c" }), row("w", "9.00", "Kite club", "2026-12-27", { status: "pending" }), row("m", "50.00", "Online transfer to savings", "2026-12-05")], accounts: [account("a", "1.00"), card("c", "-1.00")] })).daily;
  assert.deepEqual(dayOf(f, "2026-12-05"), { date: "2026-12-05", ids: dayOf(f, "2026-12-05").ids, waiting: false, before: false, spent: 310, everyday: 10, bills: 300, pending: 0 });
  assert.deepEqual([...dayOf(f, "2026-12-05").ids].sort(), ["b", "k", "r12"]);
  assert.deepEqual([dayOf(f, "2026-12-27").pending, dayOf(f, "2026-12-27").spent], [9, 0]);
  assert.deepEqual([dayOf(f, "2026-12-28").waiting, dayOf(f, "2026-12-29").waiting, dayOf(f, "2026-12-30").waiting], [false, false, true]);
  assert.equal(f.value.days.length, 60);
  assert.deepEqual([f.value.days[0].date, f.value.days[59].date], ["2026-11-01", "2026-12-30"]);
});
test("PACE-3 the averages end where the records do, and need all their days", () => {
  const f = work(set({ rows: [row("x", "69.00", "Kite club", "2026-12-23"), row("y", "500.00", "Kite club", "2026-12-30")] })).daily.value;
  assert.deepEqual(f.week, { from: "2026-12-23", to: "2026-12-29", perDay: 10.14 });   // 71.00 in 7 days. Today is not over
  assert.deepEqual(f.month, { from: "2026-11-30", to: "2026-12-29", perDay: 2.47 });   // 74.00 in 30 days, without the room
  const early = dayOf(work(set({ base: [row("p", "4.00", "Paper shop", "2026-12-10", { status: "pending" }), row("x", "7.00", "Paper shop", "2026-12-26")] })).daily, "2026-12-10");
  assert.deepEqual([early.spent, early.pending], [null, 4]);
  const short = work(set({ base: [row("x", "7.00", "Paper shop", "2026-12-20"), row("y", "7.00", "Paper shop", "2026-12-26")] })).daily.value;
  assert.deepEqual([short.through, short.week.perDay, short.month, short.days[0].before], ["2026-12-26", 2, null, true]);
});

const CHRISTMAS = new Date("2026-12-21T18:00:00Z"), until = (day) => [...STEADY, ...ROOM].filter((r) => r.date <= day), FRESH = { data: { lastSync: "2026-12-21T12:00:00.000Z" }, accounts: [account("a", "1.00", { balanceDate: "2026-12-21", balanceAt: null })] };
test("PACE-4 what is left per day, by a person's count", () => {
  const f = left({ ...FRESH, base: until("2026-12-20"), rows: [row("k", "97.00", "Kite club", "2026-12-12")], settings: { manualBills: [{ id: "m", name: "Parcel box", amount: 50, dueDay: 28 }] } }, CHRISTMAS);
  assert.deepEqual(f.value, { limit: 1000, buffer: 0, spent: 400, pending: 0, held: [{ name: "Parcel box", date: "2026-12-28", amount: 50 }], heldTotal: 50, left: 550, over: 0, days: 11, until: "2026-12-31", perDay: 50, today: 0, leftToday: 50 });
  assert.equal(f.complete, true, f.doubts.join());
});
test("PACE-4 today's purchases do not shrink today's share", () => {
  const at = (rows) => { const { perDay, today, leftToday, left: room, pending } = left({ ...FRESH, base: until("2026-12-20"), rows, budget: { monthlySpendLimit: 853, safetyBuffer: 0 } }, CHRISTMAS).value; return [perDay, today, leftToday, room, pending]; };
  assert.deepEqual(at([]), [50, 0, 50, 550, 0]);
  assert.deepEqual(at([row("x", "20.00", "Kite club", "2026-12-21")]), [50, 20, 30, 530, 0]);
  assert.deepEqual(at([row("x", "20.00", "Kite club", "2026-12-21", { status: "pending" })]), [50, 20, 30, 530, 20]);
  assert.deepEqual(at([row("x", "70.00", "Kite club", "2026-12-21")]), [50, 70, -20, 480, 0]);
  assert.deepEqual(at([row("x", "11.00", "Kite club", "2026-12-19", { status: "pending" })]), [49, 0, 49, 539, 11]);
});
test("PACE-4 never rounded up, and never below nothing", () => {
  const at = (budget) => { const { perDay, left: room, over } = left({ ...FRESH, base: until("2026-12-20"), budget }, CHRISTMAS).value; return [perDay, room, over]; };
  assert.deepEqual(at({ monthlySpendLimit: 313.1 }), [0.91, 10.1, 0]);   // 10.10 over 11 days is 0.918
  assert.deepEqual(at({ monthlySpendLimit: 313.1, safetyBuffer: 10.1 }), [0, 0, 0]);
  assert.deepEqual(at({ monthlySpendLimit: 200 }), [0, 0, 103]);
});
test("PACE-4 what is still to come this month", () => {
  const held = (more, rows = [], now = CHRISTMAS) => { const f = left({ ...FRESH, base: until("2026-12-20").filter((r) => r.date < "2026-12-01" || !r.id.startsWith("r")), rows, items: [item(more)] }, now); return [f.value.heldTotal, f.value.held[0]?.date, f.doubts.join()]; };
  const paid = (amount, date, more) => row("p", amount, "Paper room", date, more);
  assert.deepEqual(held({ dueDay: 25 }), [300, "2026-12-25", ""]);
  assert.deepEqual(held({ dueDay: 31, decision: "cancel" }), [300, "2026-12-31", ""]);
  assert.deepEqual(held({ dueDay: 25, decision: "cancelled", cancelledOn: "2026-12-01" }).slice(0, 2), [0, undefined]);
  assert.deepEqual(held({ dueDay: 25 }, [paid("300.00", "2026-12-15")]), [0, undefined, ""]);   // ten days early
  assert.deepEqual(held({ dueDay: 25 }, [paid("300.00", "2026-12-14")]).slice(0, 2), [300, "2026-12-25"]);
  assert.deepEqual(held({ dueDay: 25 }, [paid("100.00", "2026-12-18")]).slice(0, 2), [200, "2026-12-25"]);   // in parts
  assert.deepEqual(held({ dueDay: 25 }, [paid("300.00", "2026-12-20", { status: "pending" })]).slice(0, 2), [0, undefined]);   // counted as pending
  assert.match(held({ dueDay: 5 })[2], /Room was due on 2026-12-05 and has not come/);
  assert.equal(held({ dueDay: 5 })[0], 300);
  assert.deepEqual(held({ dueDay: 25, nextDate: "2027-01-25" }).slice(0, 2), [0, undefined]);
  assert.deepEqual(held({ everyMonths: 3, dueDay: 25, nextDate: "2026-09-25" }).slice(0, 2), [300, "2026-12-25"]);
  assert.deepEqual(held({ everyMonths: 3, dueDay: 25, nextDate: "2026-10-25" }).slice(0, 2), [0, undefined]);
  assert.match(held({ everyMonths: 3, dueDay: 25 })[2], /no next date, so nothing is kept back/);
  assert.deepEqual(held({ dueDay: null }).slice(0, 2), [300, null]);
  assert.deepEqual(held({ kind: "loan", match: "nothing yet", dueDay: 25 })[0], 0);   // a loan payment is not in the limit
});
test("PACE-4 a bill the owner entered is not kept back twice", () => {
  const held = (bill, rows = []) => { const f = left({ ...FRESH, base: until("2026-12-20"), rows, settings: { manualBills: [{ id: "m", name: "Parcel box", amount: 50, dueDay: 28, ...bill }] } }, CHRISTMAS); return [f.value.heldTotal, f.doubts.join()]; };
  assert.deepEqual([held({}), held({ name: "room" }), held({ dueDay: 20 })], [[50, ""], [0, ""], [0, ""]]);
  assert.deepEqual(held({}, [row("p", "48.00", "Parcel Box 12", "2026-12-20")])[0], 0);
  assert.match(held({ dueDay: null })[1], /no due day, so nothing is kept back/);
  assert.equal(left({ settings: { manualBills: [{ id: "m", name: "Parcel box", amount: 50, dueDay: 31 }] } }).value.held[0].date, "2026-12-31");
});

test("PACE-5 without the settings or rows nothing is known", () => {
  for (const f of Object.values(work(set(), null)).filter((x) => x?.unknown)) assert.deepEqual([f.value, f.shown, f.complete], [null, "Not known", false]);
  const f = work(set({ base: [], rows: [row("x", "1.00", "Paper shop", "2026-12-28", { status: "pending" })] }));
  for (const name of ["runRate", "daily", "left"]) assert.match(f[name].unknown.join(), /No posted transaction is here/);
});
test("PACE-5 no limit, or old records, and what is left is not known", () => {
  for (const [budget, why] of [[{}, /No monthly limit/], [{ monthlySpendLimit: 0 }, /No monthly limit/], [{ monthlySpendLimit: "lots" }, /cannot be read/], [{ monthlySpendLimit: -5 }, /cannot be read/]]) {
    const f = work(set({ budget }));
    assert.match(f.left.unknown.join(), why); assert.equal(f.left.value, null); assert.ok(f.runRate.value && f.daily.value);
  }
  const ends = (day) => work(set({ base: until(day), rows: [row("e", "1.00", "Paper shop", day)] }));
  assert.ok(ends("2026-12-23").left.value);
  const old = ends("2026-12-22");
  assert.match(old.left.unknown.join(), /The records end on 2026-12-22/);
  assert.equal(old.runRate.value.through, "2026-12-22"); assert.match(old.runRate.doubts.join(), /newest transaction of all is from 2026-12-22/);
});
test("PACE-5 further doubts of the run rate", () => {
  const says = (options, pattern) => { const f = rate(options); assert.equal(f.complete, false, String(pattern)); assert.match(f.doubts.join("\n"), pattern); };
  const [first, ...others] = [...ROOM].reverse();
  says({ base: [...STEADY, ...others], items: [item({ nextDate: "2027-01-05" })] }, /Room is not counted/);
  says({ base: [...STEADY, ...others] }, /Room is not counted, so the money out may be too low: in the month up to 2026-12-27\./);
  says({ rows: [row("x", "300.00", "Paper room", "2026-12-26")] }, /Room is counted more than once: 2 times in the month up to 2026-12-27/);
  assert.equal(rate({ base: [...STEADY, ...others, { ...first, amount: "160.00" }], rows: [row("x", "155.00", "Paper room", "2026-12-08")] }).complete, true);   // paid in two parts
  says({ items: [item({ everyMonths: 6, nextDate: "2026-12-05" })] }, /Room comes every 6 months, and all of it is counted: /);
  says({ rows: [row("w", "90.00", "Hotel", "2026-12-10")] }, /Work expenses are left out: \$90\.00 paid and \$0\.00 repaid/);
  says({ accounts: [account("a", "1.00"), card("c", "-1.00")], rows: [row("u", "-9.00", "Kite club", "2026-12-10", { accountId: "c" })] }, /Card credits are unclassified and not counted: \$9\.00/);
  says({ accounts: [account("a", "1.00"), account("b", "1.00")], rows: [row("n", "1.00", "Paper shop", "2026-12-20", { accountId: "b" })] }, /b has rows only since 2026-12-20/);
  says({ data: { manualSpendingEstimate: { date: "2026-12-10", amount: 20 } } }, /Leaves out your own estimate of \$20\.00/);
  says({ items: [item({ match: "insurance" })], rows: [row("i", "5.00", "Beech insurance", "2026-12-01"), row("j", "5.00", "Willow insurance", "2026-12-02")] }, /fits charges of more than one merchant/);
  says({ items: [item(), { name: "" }] }, /1 commitment\(s\) could not be read/);
  says({ accounts: [account("a", "1.00"), card("g", "-500.00", { institution: GAPS })], data: { cardBalanceSnapshots: [{ accountId: "g", providerBalanceDate: "2026-10-15", rawBalance: 0 }] } }, /of charges since 2026-10-15 are in its balance/);
  const { plan, ...bare } = OWNER;
  assert.match(work(set(), bare).runRate.doubts.join(), /Which cards leave purchases out of their feed is not known/);
  assert.match(left({ budget: { monthlySpendLimit: 1000, safetyBuffer: "some" } }).doubts.join(), /safety buffer cannot be right/);
});

// Found by the independent review of version 1. Each gave a wrong figure without a doubt.
const both = [account("a", "1.00"), card("c", "-1.00")], bought = row("c", "1.00", "Paper shop", "2026-12-28", { accountId: "c" });
test("PACE-1 a loan and a card at one bank", () => {
  const each = (text, amount, more = {}) => MONTHS.map((month) => row(`${text}${month}`, amount, text, `2026-${month}-12`, more)), loanItem = item({ id: "b", name: "Boat", kind: "loan", amount: 210, dueDay: 12, match: ISSUER });
  const of = (rows, items = [item(), loanItem], more = {}) => { const f = rate({ accounts: both, items, rows: [bought, ...rows], settings: { overrides: Object.fromEntries(rows.filter(({ id }) => id.includes("boat")).map(({ id }) => [id, "debt_payment"])) }, ...more }); return [f.value.month.loans, f.value.month.out, /could be for a loan or for a card/.test(f.doubts.join())]; };
  assert.deepEqual(of(each(`${ISSUER} credit card payment`, "200.00")), [0, 305, false]);
  assert.deepEqual(of([...each(`${ISSUER} credit card payment`, "200.00"), ...each(`${ISSUER} boat pmt`, "210.00")]), [210, 515, false]);
  assert.deepEqual(of(each(`${ISSUER} boat pmt`, "500.00")), [0, 305, true]);
  assert.deepEqual(of(each(`${OWNER.words.lenders[2]}`, "300.00"), [item(), { ...loanItem, match: OWNER.words.lenders[2] }]), [300, 605, false]);   // paid more than entered
  const halves = [...each(OWNER.words.lenders[2], "105.00"), ...each(OWNER.words.lenders[2], "105.00").map((r) => ({ ...r, id: `${r.id}b` }))];
  assert.deepEqual(of(halves, [item(), { ...loanItem, match: OWNER.words.lenders[2] }]), [210, 515, false]);
  assert.deepEqual(of(each(`${OWNER.words.banks[0]} autopay payment`, "200.00"), [item()]), [0, 305, true]);   // a lender that also has cards
  assert.deepEqual(of(each(`${OWNER.words.banks[0]} payment`, "200.00"), [item()]), [0, 305, true]);
  assert.deepEqual(of(each(`${ISSUER} auto loan payment`, "210.00"), [item()]), [210, 515, false]);
  assert.deepEqual(of(each(`${OWNER.words.lenders[2]} e-payment`, "210.00"), [item()]), [0, 305, true]);
  assert.deepEqual(of(each(`${OWNER.words.lenders[2]} e-payment`, "210.00"), [item(), { ...loanItem, match: OWNER.words.lenders[2] }]), [210, 515, false]);
  assert.deepEqual(of(each(LENDER, "80.00", { accountId: "c" }), [item()]), [0, 305, true]);   // a lender paid with a card
  const pair = of([row("x", "50.00", `${ISSUER} loan payment`, "2026-12-12"), row("y", "-50.00", "Mobile payment", "2026-12-12", { accountId: "k" })], [item()], { accounts: [...both, card("k", "-1.00", { institution: ISSUER })], more: { "card-payment-decisions": { d: { checkingId: "x", cardId: "y", decision: "confirmed" } } } });
  assert.deepEqual(pair, [0, 305, false]);
  assert.match(rate({ rows: [row("x", "80.00", "Credit card payment", "2026-12-12")] }).doubts.join(), /Payments to a card that is not here are not counted, and nor are its purchases: \$80\.00/);
  const paid = (institution) => rate({ accounts: [account("a", "1.00"), card("c", "-1.00", { institution })], rows: [bought, row("x", "80.00", `${ISSUER} credit card payment`, "2026-12-12")] }).doubts.join();
  assert.match(paid("Other Bank"), /Payments to a card that is not here/); assert.doesNotMatch(paid(ISSUER), /Payments to a card/);
});
test("PACE-1 a loan known to the records, and pending rows", () => {
  const f = rate({ data: { manualLoans: { l: { id: "l", name: "Kayak", lender: "Kite club", apr: 0, startingBalance: 5000, balanceAsOf: "2026-12-01", monthlyPayment: 80, matchText: "kite club" } } }, rows: [row("x", "80.00", "Kite club", "2026-12-12"), row("p", "9.00", "Paper shop", "2026-12-12", { status: "pending" }), row("u", "9.00", "Paper shop", "2026-12-31")] });
  assert.deepEqual([f.value.month.loans, f.value.month.out], [80, 385]);
});
test("PACE-1 money that came back", () => {
  const f = work(set({ accounts: both, rows: [bought, row("l", "200.00", LENDER, "2026-12-10"), row("m", "-200.00", LENDER, "2026-12-12"), row("n", "200.00", LENDER, "2026-12-14")] }));
  assert.deepEqual([f.runRate.value.month.loans, f.runRate.value.month.in], [200, 0]);
  const back = work(set({ rows: [row("b", "-300.00", "Paper room", "2026-12-07")] }));
  assert.match(back.runRate.doubts.join(), /Room seems to have come back, and that is counted as money in: \$300\.00/);
  assert.match(back.left.doubts.join(), /Room coming back is counted as money in, so it still counts as spent/);
  assert.doesNotMatch(work(set({ rows: [row("b", "-1.20", "Paper room interest", "2026-12-07")] })).left.doubts.join(), /coming back/);
  const moved = rate({ base: STEADY, items: [item({ match: "landlady" })], rows: [["t", "300.00", "05"], ["u", "-300.00", "07"], ["v", "300.00", "09"]].map(([id, amount, day]) => row(id, amount, "Online transfer to landlady", `2026-12-${day}`)) });
  assert.deepEqual([moved.value.month.bills, moved.value.month.out], [300, 305]);
});
test("PACE-1 pay and rent on the last day of a month are in every month once", () => {
  const ends = ["2026-07-31", "2026-08-31", "2026-09-30", "2026-10-31", "2026-11-30"], rows = ends.flatMap((date, i) => [row(`p${i}`, "-2000.00", PAY, date), row(`q${i}`, "300.00", "Paper room", date)]);
  const f = rate({ base: [...STEADY, row("z", "1.00", "Paper shop", "2026-12-30")], rows, items: [item({ dueDay: 31 })] }, OWNER, new Date("2026-12-31T18:00:00Z"));
  assert.equal(f.value.through, "2026-12-30");
  assert.deepEqual(f.value.months.map((month) => [month.in, month.bills]), Array(4).fill([2000, 300]));
  assert.deepEqual([f.value.heading.in.way, f.complete], ["steady", true]);
});
test("PACE-1 the owner's words for a card payment, and work repayments", () => {
  const of = (text) => { const f = rate({ accounts: both, rows: [bought, row("x", "80.00", text, "2026-12-12")] }); return [f.value.month.out, /Debt payments that/.test(f.doubts.join())]; };
  assert.deepEqual([of(OWNER.words.payments[0]), of(OWNER.words.paymentCodes[0])], [[305, false], [305, false]]);
  assert.match(rate({ rows: [row("w", "-40.00", PAY, "2026-12-12")] }).doubts.join(), /\$0\.00 paid and \$40\.00 repaid/);
});
test("PACE-1 a loan whose own account is here", () => {
  const accounts = [account("a", "1.00"), account("l", "-900.00", { type: "loan", subtype: "loan" })], far = (text) => rate({ accounts, rows: MONTHS.flatMap((month) => [row(`o${month}`, "210.00", `${LENDER} loan payment`, `2026-${month}-12`), row(`i${month}`, "-210.00", text, `2026-${month}-13`, { accountId: "l" })]) }).value.month;
  for (const text of ["Loan payment", "Payment received"]) assert.deepEqual([far(text).loans, far(text).out, far(text).in], [210, 515, 0], text);
});
test("PACE-1 a commitment paid twice within days", () => {
  assert.match(rate({ rows: [row("x", "300.00", "Paper room", "2026-12-08")] }).doubts.join(), /Room is counted more than once/);
});
test("PACE-2 a doubtful month before the latest is said", () => {
  const says = (options, pattern) => { const f = rate(options); assert.equal(f.complete, false); assert.match(f.doubts.join("\n"), pattern); };
  says({ items: [item(), item({ id: "h", name: "Roof", amount: 600, everyMonths: 6, nextDate: "2027-04-10", match: "roof club" })], rows: [row("x", "600.00", "Roof club", "2026-10-10")] }, /Roof comes every 6 months, and all of it is counted: in the month up to 2026-10-27/);
  says({ rows: [row("x", "500.00", "Kite club", "2026-10-10")], settings: { overrides: { x: "debt_payment" } } }, /not counted: \$500\.00 in the month up to 2026-10-27/);
  says({ settings: { overrides: { r12: "ignore" } } }, /Room is not counted, .* up to 2026-12-27/);
  assert.equal(rate({ items: [item({ decision: "cancelled", cancelledOn: "2026-12-01" })], base: [...STEADY, ...ROOM.slice(0, 5)] }).complete, true);
});
test("PACE-2 clean records with parts, a later start or a cause in every month", () => {
  const halves = ROOM.flatMap((r) => [{ ...r, id: `${r.id}x`, amount: "150.00" }, { ...r, id: `${r.id}y`, amount: "150.00" }]);
  const f = rate({ base: [...STEADY, ...halves] });
  assert.deepEqual([f.value.month.bills, f.doubts], [300, []]);
  assert.deepEqual(rate({ items: [item(), item({ id: "g", name: "Gym", nextDate: "2027-02-01", match: "gym club" })] }).doubts, []);
  const hotel = rate({ rows: MONTHS.map((month) => row(`h${month}`, "90.00", "Hotel", `2026-${month}-10`)) }).doubts;
  assert.equal(hotel.length, 1); assert.equal(hotel[0].match(/in the month up to/g).length, 4);
});
test("PACE-3 the averages of old records are their own", () => {
  const base = Array.from({ length: 80 }, (_, i) => row(`d${i}`, "10.00", "Kite club", new Date(Date.parse("2026-10-20") - i * 86400000).toISOString().slice(0, 10)));
  const { week, month, days } = work(set({ base })).daily.value;
  assert.deepEqual([week.perDay, month.perDay, days[59].spent, days[0].spent, days[0].waiting], [10, 10, null, null, true]);
});
test("PACE-4 one charge pays one commitment", () => {
  const two = [item({ id: "x", name: "Boat cover", amount: 100, dueDay: 30, match: "beech cover" }), item({ id: "y", name: "Attic cover", amount: 100, dueDay: 31, match: "beech cover" })];
  const held = (...rows) => left({ items: [item(), ...two], rows }).value.heldTotal, paid = (id, amount = "100.00") => row(id, amount, "Beech cover", "2026-12-24");
  assert.deepEqual([held(), held(paid("p")), held(paid("p"), paid("q"))], [200, 100, 0]);
  const larger = left({ items: [two[0], { ...two[1], amount: 250 }], rows: [paid("p", "240.00")] }).value.held;
  assert.deepEqual(larger.map((entry) => entry.name), ["Boat cover"]);
  assert.match(rate({ items: [item(), ...two], rows: [paid("p")] }).doubts.join(), /Attic cover is not counted/);
});
test("PACE-4 two commitments with one text, after both prices rose or on two due days", () => {
  const pair = (one, two) => [item({ id: "x", name: "Boat cover", match: "beech cover", ...one }), item({ id: "y", name: "Attic cover", match: "beech cover", ...two })];
  const paid = (amount, day, month = "12") => row(`p${month}${day}`, amount, "Beech cover", `2026-${month}-${day}`), at = (items, rows, now = CHRISTMAS) => { const f = left({ ...FRESH, base: until(new Date(now).toISOString().slice(0, 10)), items, rows }, now); return [f.value.heldTotal, f.doubts.filter((text) => /has not come/.test(text))]; };
  assert.deepEqual(at(pair({ amount: 100, dueDay: 10 }, { amount: 120, dueDay: 20 }), [paid("115.00", "10"), paid("130.00", "20")]), [0, []]);
  const twice = pair({ amount: 100, dueDay: 20 }, { amount: 100, dueDay: 5 });
  assert.deepEqual(at(twice, [paid("100.00", "20", "10"), paid("100.00", "05", "11"), paid("100.00", "20", "11"), paid("100.00", "05")], new Date("2026-12-11T18:00:00Z")), [100, []]);
});
test("PACE-4 a card payment with the same text settles nothing", () => {
  const f = left({ accounts: both, items: [item(), item({ id: "f", name: "Card fee", amount: 20, dueDay: 31, match: ISSUER })], rows: [bought, row("f", "20.00", `${ISSUER} plan`, "2026-11-30"), row("x", "80.00", `${ISSUER} credit card payment`, "2026-12-25")] }).value;
  assert.deepEqual(f.held, [{ name: "Card fee", date: "2026-12-31", amount: 20 }]);
});
test("PACE-4 a commitment nothing can find, one that ends later, and one paid by transfer", () => {
  const at = (more, rows = []) => { const f = left({ items: [item(more)], rows }); return [f.value.heldTotal, f.doubts.join()]; };
  assert.deepEqual(at({ match: "", dueDay: null }), [0, "Room has no text to find it by, so nothing is kept back for it."]);
  assert.equal(at({ match: "" })[0], 0);
  assert.deepEqual(at({ match: "", dueDay: 31 }), [300, "Room has no text to find it by, so it is kept back even if it was paid early."]);
  assert.equal(at({ match: "", dueDay: 31, kind: "loan" })[0], 0);
  assert.equal(at({ dueDay: 31, match: "attic" }, [row("f", "300.00", "Attic", "2026-12-31")])[0], 300);   // dated ahead, so it has not come
  assert.deepEqual([at({ match: "", dueDay: 31, decision: "cancelled", cancelledOn: "2026-12-31" }), at({ match: "", kind: "loan" }), at({ match: "", everyMonths: 12, dueDay: 5, nextDate: "2027-05-05" })], Array(3).fill([0, ""]));
  const ends = (cancelledOn) => at({ match: "attic", amount: 90, dueDay: 31, decision: "cancelled", cancelledOn })[0];
  assert.deepEqual([ends("2027-01-15"), ends("2026-12-31"), ends("2026-12-01"), ends("")], [90, 0, 0, 0]);
  assert.equal(at({ match: "landlady", dueDay: 31 }, [row("t", "300.00", "Online transfer to landlady", "2026-11-30")])[0], 0);
});
test("PACE-4 over the limit today is 0 per day, and what else counts as today", () => {
  const f = left({ rows: [row("x", "720.00", "Kite club", "2026-12-30")] }).value;
  assert.deepEqual([f.perDay, f.leftToday, f.left, f.over], [0, 0, 0, 25]);
  assert.equal(left({ items: [item({ dueDay: 30 })], base: STEADY, rows: [row("x", "300.00", "Paper room", "2026-12-30")] }).value.today, 0);   // a commitment is no everyday purchase
  assert.equal(left({ rows: [row("x", "9.00", "Kite club", "2026-11-30", { status: "pending" })] }).value.pending, 0);
  const gas = (text) => left({ settings: { manualBills: [{ id: "m", name: "Gas", amount: 80, dueDay: 31 }] }, rows: [row("g", "60.00", text, "2026-12-27")] }).value.heldTotal;
  assert.deepEqual([gas("Gasoline station"), gas("City gas")], [80, 0]);
});
test("PACE-5 doubts reach the days and what is left", () => {
  const f = work(set({ accounts: [account("a", "1.00"), card("g", "-500.00", { institution: GAPS })], data: { cardBalanceSnapshots: [{ accountId: "g", providerBalanceDate: "2026-10-15", rawBalance: 0 }] } }));
  for (const name of ["runRate", "daily", "left"]) assert.match(f[name].doubts.join(), /of charges since 2026-10-15 are in its balance/, name);
  const away = work(set({ accounts: [account("a", "1.00"), card("c", "-1.00")], rows: [bought, row("x", "400.00", `${ISSUER} credit card payment`, "2026-12-12")] }));
  for (const name of ["runRate", "daily", "left"]) assert.match(away[name].doubts.join(), /card that is not here/, name);
  const odd = work(set({ rows: [row("s", "1.00", "Paper shop", "2026-12-28", { status: "lost" })], data: { manualSpendingEstimate: { date: "2026-12-10", amount: 20 } } }));
  for (const name of ["runRate", "daily", "left"]) assert.match(odd[name].doubts.join(), /neither pending nor posted/, name);
  assert.deepEqual([odd.left.value.spent, odd.daily.value.days.some((day) => day.spent === 20)], [325, false]);
  assert.match(odd.left.doubts.join(), /Includes your own estimate/);
});

test("PACE-6 sums are whole cents", () => {
  const f = work(set({ rows: Array.from({ length: 30 }, (_, i) => row(`t${i}`, "0.10", "Kite club", "2026-12-28")).concat(row("z", "0.20", "Kite club", "2026-12-28")) }));
  assert.deepEqual([dayOf(f.daily, "2026-12-28").spent, f.daily.value.month.perDay], [3.2, 0.27]);
});
test("PACE-6 the day is the day where it runs", () => {
  const code = `process.env.TZ = "America/Winnipeg"; const { pace } = require("./pace.js"), [records, owner] = JSON.parse(process.argv[1]), f = pace(records, owner, { now: new Date("2026-12-31T03:00:00Z") }); console.log(f.today, f.runRate.value.through, f.left.value.days);`;
  const ran = spawnSync(process.execPath, ["-e", code, JSON.stringify([set(), OWNER])], { cwd: __dirname, encoding: "utf8" });
  assert.equal(ran.stdout.trim(), "2026-12-30 2026-12-29 2", ran.stderr);
});

test("PACE-7 many rows and commitments", () => {
  const rows = Array.from({ length: 20000 }, (_, i) => row(`v${i}`, "1.00", `Kite club ${"(".repeat(i % 50)} insurance`, `2026-${MONTHS[i % 6]}-${String(1 + i % 28).padStart(2, "0")}`)), items = Array.from({ length: 100 }, (_, i) => item({ id: `i${i}`, name: `Item ${i}`, match: i % 2 ? "insurance" : `kite club ${i}` }));
  const started = performance.now();
  assert.ok(work(set({ rows, items })).left.value);
  assert.ok(performance.now() - started < 10000);
});
test("PACE-7 it loads in a page after the other two, reaches nothing and changes nothing", () => {
  const page = vm.createContext({}, { codeGeneration: { strings: false } });
  vm.runInContext("Date.now = () => { throw new Error('the clock') }", page);
  for (const name of ["figures.js", "plan.js", "pace.js"]) vm.runInContext(read(name), page);
  const run = vm.runInContext("(r,o,t)=>FinancePace.pace(JSON.parse(r),JSON.parse(o),{now:new Date(t)})", page);
  for (const { now, files } of [{ now: +NOW, files: OLDER }, ...CASES]) assert.deepEqual(copy(run(JSON.stringify(files), JSON.stringify(OWNER), now)), copy(work(freeze(copy(files)), OWNER, new Date(now))));
  assert.doesNotMatch(read("pace.js").replace('factory(require("./figures.js"), require("./plan.js"))', ""), /new Date\(\)|Date\.now|require\(|fetch|XMLHttp|import\(|process\.|localStorage/);
  assert.throws(() => pace(set(), OWNER), /time/);
});

const monthly = (options, owner = OWNER, now = NOW) => record(set(options), owner, { now }).record;
const PAID = MONTHS.map((month) => row(`p${month}`, "-2000.00", PAY, `2026-${month}-15`)), START = row("o", "1.00", "Paper shop", "2026-07-01");
test("RECORD-1, 2 and 3 whole months, what was kept, and the month so far", () => {
  const f = monthly({ rows: [...PAID, row("l", "200.00", LENDER, "2026-10-20"), row("j", "1.00", "Paper shop", "2026-06-20"), row("x", "2500.00", "Kite club", "2026-09-10")] }), { months, soFar, together, starts } = f.value;
  assert.deepEqual(months.map(({ month, in: came, out, kept, rate: share }) => [month, came, out, kept, share]), [["2026-07", 2000, 305, 1695, 84.8], ["2026-08", 2000, 305, 1695, 84.8], ["2026-09", 2000, 2805, -805, -40.3], ["2026-10", 2000, 505, 1495, 74.8], ["2026-11", 2000, 305, 1695, 84.8]]);
  assert.equal(starts, "2026-06-20");   // June is left out
  assert.deepEqual(soFar, { month: "2026-12", from: "2026-12-01", to: "2026-12-29", in: 2000, out: 305, kept: 1695 });
  assert.deepEqual(together, { months: 5, from: "2026-07-01", in: 10000, out: 4225, kept: 5775, rate: 57.8 });
});
test("RECORD-1 which month is whole", () => {
  const spans = (dates, now) => { const v = monthly({ base: dates.map((date, i) => row(`d${i}`, "1.00", "Paper shop", date)), items: [] }, OWNER, new Date(`${now}T18:00:00Z`)).value; return v && [v.months.map((one) => one.month), v.soFar?.month ?? null]; };
  assert.deepEqual(spans(["2026-10-01", "2026-11-05", "2026-11-30"], "2026-12-01"), [["2026-10", "2026-11"], null]);
  assert.deepEqual(spans(["2026-10-01", "2026-11-05", "2026-11-30"], "2026-11-30"), [["2026-10"], "2026-11"]);   // the last day is not over
  assert.deepEqual(spans(["2026-10-01", "2026-11-05", "2026-11-29"], "2026-12-02"), [["2026-10"], "2026-11"]);
  assert.deepEqual(spans(["2026-10-02", "2026-11-05", "2026-12-01"], "2026-12-02"), [["2026-11"], "2026-12"]);
  assert.equal(spans(["2026-11-02", "2026-11-30"], "2026-11-30"), null);
  assert.equal(monthly({ base: Array.from({ length: 40 }, (_, i) => row(`y${i}`, "1.00", "Paper shop", `${2023 + Math.floor(i / 12)}-${String(1 + i % 12).padStart(2, "0")}-01`)), items: [] }, OWNER, new Date("2026-04-02T18:00:00Z")).value.months.length, 24);
});
test("RECORD-3 a month without money in has no rate, and a hole in the records is no month of 0", () => {
  const f = monthly({ base: [...STEADY, ...ROOM].filter((one) => !one.date.startsWith("2026-09")), rows: [START, ...PAID.filter((one) => one.id === "p10")] });
  assert.deepEqual(f.value.months.map((one) => one.rate), [null, null, null, null, null]);
  assert.deepEqual(f.value.months.map((one) => one.why), ["", "beside", "empty", "beside", ""]);
  assert.deepEqual([f.value.months[2].in, f.value.months[2].out, f.value.together.months], [null, null, 2]);
  assert.ok(f.doubts.includes("No posted transaction is in 2026-09. The months beside are not counted as whole."));
});
test("RECORD-4 what is missing is said", () => {
  const none = record(set(), null, { now: NOW });
  assert.equal(none.record.value, null); assert.ok(none.record.unknown.length && none.missing.length);
  assert.deepEqual(monthly({ base: [] }).unknown, ["No transactions are here."]);
  assert.match(monthly({ base: [row("n", "1.00", "Paper shop", "2026-12-20")] }).unknown[0], /start on 2026-12-20 and hold no whole month/);
  assert.deepEqual(monthly({ rows: [START] }).doubts, []);
  // The room is missing in four months of five: three are named. In the month so far it may still come.
  assert.deepEqual(monthly({ base: STEADY, rows: [START, ROOM[0]] }).doubts, ["Room is not counted, so the money out may be too low: in 2026-11, in 2026-10, in 2026-09 and in 1 more."]);
  // A doubt of this month is still a doubt.
  assert.deepEqual(monthly({ rows: [START, row("w", "80.00", "Kite club", "2026-12-12")], settings: { overrides: { w: "debt_payment" } } }).doubts, ["Debt payments that could be for a loan or for a card are not counted: $80.00 in 2026-12."]);
});
test("RECORD-2 the run rate and this record count the same money", () => {
  const day = new Date("2026-12-01T18:00:00Z"), early = (one) => one.date <= "2026-11-29";   // through 30 November: calendar months on both sides
  const records = set({ base: [...STEADY, ...ROOM].filter(early), rows: [START, ...PAID.filter(early), row("end", "4.00", "Paper shop", "2026-11-30")] });
  const a = pace(records, OWNER, { now: day }).runRate.value.months, b = record(records, OWNER, { now: day }).record.value.months.slice(-4);
  assert.deepEqual(a.map((one) => [one.from, one.to, one.in, one.out, one.net]), b.map((one) => [one.from, one.to, one.in, one.out, one.kept]));
});
test("RECORD-6 many rows", () => {
  const rows = Array.from({ length: 20000 }, (_, i) => row(`v${i}`, "1.00", `Kite club ${"(".repeat(i % 50)} insurance`, `${2025 + i % 2}-${MONTHS[i % 6]}-${String(1 + i % 28).padStart(2, "0")}`)), items = Array.from({ length: 100 }, (_, i) => item({ id: `i${i}`, name: `Item ${i}`, match: i % 2 ? "kite club" : `thing ${i}` }));
  const files = freeze(set({ rows, items })), at = Date.now();
  record(files, OWNER, { now: NOW });
  assert.ok(Date.now() - at < 10000, `${Date.now() - at} ms`);
});
test("RECORD-1 months whose money in is not here, and a hole inside a month", () => {
  // The purchases are on a card since July. The account with the pay has rows only since 15 October.
  const cards = [...STEADY, ...ROOM].map((one) => ({ ...one, accountId: "c" })), accounts = [account("a", "1.00"), card("c", "-1.00")];
  const f = monthly({ accounts, base: cards, rows: [{ ...START, accountId: "c" }, ...PAID.filter((one) => one.date > "2026-10")] });
  assert.deepEqual(f.value.months.map((one) => [one.why, one.in, one.rate]), [["unpaid", null, null], ["unpaid", null, null], ["unpaid", null, null], ["unpaid", null, null], ["", 2000, 84.8]]);   // October may have had pay before the 15th
  assert.deepEqual([f.value.together.months, f.value.together.rate], [1, 84.8]);
  assert.ok(f.doubts.some((text) => /^a has rows only since 2026-10-15, so money in and money out before that can be missing/.test(text)));
  const run = monthly({ base: [...STEADY, ...ROOM].filter((one) => one.date <= "2026-08-05" || one.date >= "2026-08-29"), rows: [START, ...PAID.filter((one) => !one.date.startsWith("2026-08"))] });
  assert.ok(run.doubts.includes("No posted transaction is here from 2026-08-06 to 2026-08-28."));
  assert.match(monthly({ base: [row("n", "1.00", "Paper shop", "2026-07-20"), row("m", "1.00", "Paper shop", "2026-12-28")] }).unknown[0], /hold no whole month/);
  // Interest of 0.10 in another account does not stand in for the pay.
  const saved = MONTHS.map((month) => row(`i${month}`, "-0.10", "Interest", `2026-${month}-03`, { accountId: "s" }));
  const small = monthly({ accounts: [...accounts, account("s", "9.00", { subtype: "savings" })], base: cards, rows: [{ ...START, accountId: "c" }, ...saved, ...PAID.filter((one) => one.date > "2026-10")] });
  assert.deepEqual(small.value.months.map((one) => one.why), ["unpaid", "unpaid", "unpaid", "unpaid", ""]);
  const none = monthly({ accounts, base: cards, rows: [{ ...START, accountId: "c" }, ...PAID.filter((one) => one.date > "2026-12")] });
  assert.deepEqual(none.unknown, ["The records start on 2026-07-01, and in every month since then a part can be missing."]);
});
test("RECORD-2 and PACE-1 borrowed money is not kept money", () => {
  for (const text of [`${LENDER} loan disbursement`, "Boat loan proceeds"]) {
    const options = { rows: [START, ...PAID, row("b", "-9000.00", text, "2026-11-18")] }, f = monthly(options), now = rate(options, OWNER, new Date("2026-11-30T18:00:00Z"));
    assert.deepEqual([f.value.together.in, f.value.together.out, f.value.months[4].rate], [10000, 1526, 84.8], text);
    assert.ok(f.doubts.includes("Money that came in from a lender, borrowed or paid back, is not counted: $9,000.00 in 2026-11."), f.doubts.join());
    assert.deepEqual([now.value.month.in, now.value.month.loans], [2000, 0]); assert.ok(now.doubts.some((entry) => entry.startsWith("Money that came in from a lender")));
  }
  // The amount of a payment made shortly before is that payment coming back.
  const back = monthly({ rows: [START, ...PAID, row("l", "200.00", LENDER, "2026-11-10"), row("m", "-200.00", LENDER, "2026-11-20")] });
  assert.deepEqual([back.value.months[4].out, back.doubts], [305, []]);
});
test("RECORD-3 twelve months, and RECORD-4 one line for each cause, also this month's", () => {
  const long = Array.from({ length: 40 }, (_, i) => [`${2023 + Math.floor(i / 12)}-${String(1 + i % 12).padStart(2, "0")}`, i]);   // to April 2026
  const f = monthly({ base: long.flatMap(([month, i]) => [row(`o${i}`, i < 27 ? "1800.00" : "200.00", "Paper shop", `${month}-01`), row(`i${i}`, "-2000.00", PAY, `${month}-15`)]), items: [] }, OWNER, new Date("2026-04-16T18:00:00Z"));
  assert.deepEqual([f.value.months.length, f.value.cut, f.value.together.months, f.value.together.from, f.value.together.rate], [24, true, 12, "2025-04-01", 90]);
  const debts = ["10", "11", "12"].map((month) => row(`w${month}`, "80.00", "Kite club", `2026-${month}-12`)), overrides = Object.fromEntries(debts.map((one) => [one.id, "debt_payment"]));
  assert.deepEqual(monthly({ rows: [START, ...debts], settings: { overrides } }).doubts, ["Debt payments that could be for a loan or for a card are not counted: $80.00 in 2026-12, $80.00 in 2026-11, $80.00 in 2026-10."]);
  assert.deepEqual(monthly({ rows: [START, row("again", "300.00", "Paper room", "2026-12-28")] }).doubts, ["Room is counted more than once: 2 times in 2026-12."]);
});
test("RECORD-4 the doubts of the records themselves", () => {
  const says = (options, wanted) => { const { doubts } = monthly(options); assert.ok(doubts.some((text) => wanted.test(text)), `${wanted}: ${doubts.join(" / ")}`); };
  says({ rows: [START, row("n", "", "Paper shop", "2026-10-10")] }, /have no amount/);
  says({ rows: [START], items: [item(), { id: "bad" }] }, /commitment/);
});
test("RECORD-1 a card connected later", () => {
  const accounts = [account("a", "1.00"), card("c", "-1.00", { institution: ISSUER })], buys = MONTHS.map((month) => row(`b${month}`, "900.00", "Kite club", `2026-${month}-22`, { accountId: "c" })), pays = MONTHS.map((month) => row(`k${month}`, "900.00", `${ISSUER} payment thank you`, `2026-${month}-25`));
  const why = (rows) => monthly({ accounts, rows: [START, ...PAID, ...rows] }).value.months.map((one) => [one.why, one.out, one.rate]);
  assert.deepEqual(why([...pays, ...buys.filter((one) => one.date > "2026-10")]), [["unbought", null, null], ["unbought", null, null], ["unbought", null, null], ["", 1205, 39.8], ["", 1205, 39.8]]);
  // A new card that nothing was paid to before is no gap.
  assert.deepEqual(why(buys.filter((one) => one.date > "2026-10")).map(([gap]) => gap), ["", "", "", "", ""]);
});
test("RECORD-2 what the owner or the employer says about a row stands, and what else has the word loan is said", () => {
  const into = (text, options = {}) => { const f = monthly({ rows: [START, ...PAID, row("b", "-3000.00", text, "2026-11-18")], ...options }); return [f.value.months[4].in, f.doubts]; };
  assert.deepEqual(into("Kite loan advance", { settings: { overrides: { b: "income" } } }), [5000, []]);
  assert.deepEqual(into(`${PAY} loan funding payroll`), [5000, []]);
  assert.deepEqual(into("Kite loan advance")[0], 2000);
  assert.deepEqual(into("Boat loan deposit"), [5000, ["Money in with the word loan in its text is counted as income: $3,000.00 in 2026-11."]]);
});
test("RECORD-4 a card whose feed leaves purchases out, and a text that fits everything", () => {
  const gap = { ...card("k", "-500.00"), name: "Gap card", institution: GAPS }, records = { accounts: [account("a", "1.00"), gap], rows: [START, row("q", "30.00", "Paper kite", "2026-12-02", { accountId: "k" })], data: { cardBalanceSnapshots: [{ accountId: "k", providerBalanceDate: "2026-10-31", rawBalance: "-200.00" }] } };
  assert.ok(monthly(records).doubts.some((text) => text.startsWith("Made-up Card: ")), monthly(records).doubts.join());
  const wide = monthly({ rows: [START, row("z", "300.00", "Purchase harbour", "2026-10-05"), row("y", "300.00", "Purchase lamp", "2026-11-05")], items: [item({ match: "purchase" })] });
  assert.ok(wide.doubts.some((text) => /more than one merchant/.test(text)), wide.doubts.join());
});
test("RECORD-1 good months stay whole beside a gift, a new account or work expenses on a card", () => {
  const gift = (date) => monthly({ accounts: [account("a", "1.00"), account("s", "9.00", { subtype: "savings" })], rows: [START, ...PAID, row("g", "-9000.00", "Harbour gift", date, { accountId: "s" })] }).value.months.map((one) => one.why);
  for (const date of ["2026-11-28", "2026-12-05"]) assert.deepEqual(gift(date), ["", "", "", "", ""], date);
  const accounts = [account("a", "1.00"), card("c", "-1.00", { institution: ISSUER }), card("n", "-1.00")];
  const works = MONTHS.map((month) => row(`w${month}`, "675.00", "Kite club", `2026-${month}-22`, { accountId: "c" })), buys = MONTHS.map((month) => row(`b${month}`, "225.00", "Lamp shop", `2026-${month}-21`, { accountId: "c" })), pays = MONTHS.map((month) => row(`k${month}`, "900.00", `${ISSUER} payment thank you`, `2026-${month}-25`));
  const f = monthly({ accounts, rows: [START, { ...START, id: "o2", accountId: "c" }, ...PAID, ...works, ...buys, ...pays, row("n", "20.00", "Lamp shop", "2026-11-09", { accountId: "n" })], settings: { overrides: Object.fromEntries(works.map((one) => [one.id, "reimbursable"])) } });
  assert.deepEqual(f.value.months.map((one) => one.why), ["", "", "", "", ""]);
});
