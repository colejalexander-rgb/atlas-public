// FIN-08. Every name, amount and account here is made up. Run: node test_pace.js
"use strict";
const assert = require("node:assert/strict"), fs = require("node:fs"), path = require("node:path"), vm = require("node:vm"), { test } = require("node:test"), { spawnSync } = require("node:child_process");
const read = (name) => fs.readFileSync(path.join(__dirname, name), "utf8"), json = (name) => JSON.parse(read(name)), copy = (x) => JSON.parse(JSON.stringify(x));
const { pace } = require("./pace.js"), { figures } = require("./figures.js"), OWNER = json("owner.sample.json"), OLDER = json("older-records.json"), NOW = new Date("2026-12-30T18:00:00Z");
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
  assert.deepEqual(month, { from: "2026-11-30", to: "2026-12-29", out: 535, everyday: 35, bills: 300, loans: 200, in: 2000, net: 1465 });
  assert.deepEqual(before, { months: 3, out: 505, in: 2000, net: 1495 });
  assert.deepEqual(heading, { out: { change: 30, way: "up" }, in: { change: 0, way: "steady" }, net: { change: -30, way: "steady" } });
  assert.deepEqual(months.map(({ from, to }) => [from, to]), [["2026-08-30", "2026-09-29"], ["2026-09-30", "2026-10-29"], ["2026-10-30", "2026-11-29"], ["2026-11-30", "2026-12-29"]]);
  assert.equal(entered, 1500);
  assert.equal(rate({ runway: { monthlyIncome: undefined } }).value.entered, null);
});
test("PACE-1 no doubt when nothing is missing", () => {
  const f = work(set());
  assert.deepEqual([f.runRate, f.daily, f.left].map((part) => [part.complete, part.doubts, part.unknown]), Array(3).fill([true, [], []]));
});
test("PACE-1 what a debt payment is", () => {
  const out = (text, more = {}, options = {}) => { const f = rate({ accounts: [account("a", "1.00"), card("c", "-1.00")], rows: [row("x", "80.00", text, "2026-12-12", more), row("c", "1.00", "Paper shop", "2026-12-28", { accountId: "c" })], ...options }); return [f.value.month.loans, f.value.month.bills, /neither a loan nor a card payment/.test(f.doubts.join())]; };
  assert.deepEqual(out(LENDER), [80, 300, false]);
  assert.deepEqual(out(`${ISSUER} payment thank you`), [0, 300, false]);
  assert.deepEqual(out("Credit card payment"), [0, 300, false]);
  assert.deepEqual(out("Boat loan payment"), [80, 300, false]);
  assert.deepEqual(rate({ rows: [row("x", "80.00", "Kite club", "2026-12-12")], settings: { overrides: { x: "debt_payment" } } }).doubts, ["Debt payments of $80.00 look like neither a loan nor a card payment and are not counted."]);
  assert.deepEqual(out("Boat loan payment", {}, { items: [item(), item({ id: "b", name: "Boat", kind: "loan", amount: 80, dueDay: 12, match: "boat loan" })] }), [80, 300, false]);
  assert.deepEqual(out("Online transfer to landlady", {}, { items: [item(), item({ id: "b", name: "Attic", amount: 80, dueDay: 12, match: "landlady" })] }), [0, 380, false]);   // a rent paid by transfer
  assert.deepEqual(out("Online transfer to savings"), [0, 300, false]);
});
test("PACE-1 a month ends on the same day of every month, and a last day stays a last day", () => {
  const spans = (day) => rate({ base: ["2025-06-01", "2025-06-15"].map((date, i) => row(`o${i}`, "1.00", "Paper shop", date)), rows: [row("n", "1.00", "Paper shop", day)], items: [] }, OWNER, new Date(`${day}T18:00:00Z`).getTime() ? new Date(Date.parse(`${day}T18:00:00Z`) + 86400000) : NOW).value.months.map(({ from, to }) => `${from} ${to}`);
  assert.deepEqual(spans("2026-02-28"), ["2025-11-01 2025-11-30", "2025-12-01 2025-12-31", "2026-01-01 2026-01-31", "2026-02-01 2026-02-28"]);
  assert.deepEqual(spans("2026-03-30"), ["2025-12-01 2025-12-30", "2025-12-31 2026-01-30", "2026-01-31 2026-02-28", "2026-03-01 2026-03-30"]);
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
  assert.equal(months("2026-09-30").before.months, 2);
  assert.equal(months("2026-10-01").before.months, 1);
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
  says({ base: [...STEADY, ...others] }, /Room is not in this month, so the money out may be too low/);
  says({ rows: [row("x", "300.00", "Paper room", "2026-12-28")] }, /Room is in this month 2 times/);
  assert.equal(rate({ base: [...STEADY, ...others, { ...first, amount: "160.00" }], rows: [row("x", "155.00", "Paper room", "2026-12-08")] }).complete, true);   // paid in two parts
  says({ items: [item({ everyMonths: 6, nextDate: "2026-12-05" })] }, /comes every 6 months, and all of it is in this month/);
  says({ rows: [row("w", "90.00", "Hotel", "2026-12-10")] }, /Work expenses of \$90\.00 and repayments of \$0\.00 are left out/);
  says({ accounts: [account("a", "1.00"), card("c", "-1.00")], rows: [row("u", "-9.00", "Kite club", "2026-12-10", { accountId: "c" })] }, /Card credits of \$9\.00 are unclassified/);
  says({ accounts: [account("a", "1.00"), account("b", "1.00")], rows: [row("n", "1.00", "Paper shop", "2026-12-20", { accountId: "b" })] }, /b has rows only since 2026-12-20/);
  says({ data: { manualSpendingEstimate: { date: "2026-12-10", amount: 20 } } }, /Leaves out your own estimate of \$20\.00/);
  says({ items: [item({ match: "insurance" })], rows: [row("i", "5.00", "Beech insurance", "2026-12-01"), row("j", "5.00", "Willow insurance", "2026-12-02")] }, /fits charges of more than one merchant/);
  says({ items: [item(), { name: "" }] }, /1 commitment\(s\) could not be read/);
  says({ accounts: [account("a", "1.00"), card("g", "-500.00", { institution: GAPS })], data: { cardBalanceSnapshots: [{ accountId: "g", providerBalanceDate: "2026-10-15", rawBalance: 0 }] } }, /of charges since 2026-10-15 are in its balance/);
  const { plan, ...bare } = OWNER;
  assert.match(work(set(), bare).runRate.doubts.join(), /Which cards leave purchases out of their feed is not known/);
  assert.match(left({ budget: { monthlySpendLimit: 1000, safetyBuffer: "some" } }).doubts.join(), /safety buffer cannot be right/);
});

test("PACE-6 sums are whole cents", () => {
  const f = work(set({ rows: Array.from({ length: 30 }, (_, i) => row(`t${i}`, "0.10", "Kite club", "2026-12-28")).concat(row("z", "0.20", "Kite club", "2026-12-28")) }));
  assert.deepEqual([dayOf(f.daily, "2026-12-28").spent, f.runRate.value.month.everyday], [3.2, 8.2]);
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
