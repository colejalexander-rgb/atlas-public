// FIN-03. Every name, amount and account here is made up. Run: node test_plan.js
"use strict";
const assert = require("node:assert/strict"), fs = require("node:fs"), path = require("node:path"), vm = require("node:vm"), { test } = require("node:test"), { spawnSync } = require("node:child_process");
const read = (name) => fs.readFileSync(path.join(__dirname, name), "utf8"), json = (name) => JSON.parse(read(name)), copy = (x) => JSON.parse(JSON.stringify(x));
const { plan } = require("./plan.js"), { figures } = require("./figures.js"), OWNER = json("owner.sample.json"), CASES = json("plan-cases.json").cases, OLDER = json("older-records.json"), NOW = new Date("2026-12-30T18:00:00Z");
const LENDER = OWNER.words.lenders[0], GAPS = `Made-up Card (${OWNER.plan.unlistedCards[0].replace(/\*/g, "")})`;
const freeze = (x) => { if (x && typeof x === "object") Object.values(Object.freeze(x)).forEach(freeze); return x; };
const NAMES = ["bills", "budget", "missed", "runway"];

const row = (id, amount, description, date = "2026-12-28", more = {}) => ({ id, accountId: "a", amount, date, description, counterparty: description, category: "uncategorized", status: "posted", ...more });
const account = (id, ledger, more = {}) => ({ id, name: id, institution: "Example Bank", type: "depository", subtype: "checking", currency: "USD", ledger, available: ledger, balanceDate: "2026-12-30", balanceAt: "2026-12-30T12:00:00.000Z", source: "feed", ...more });
const card = (id, ledger, more = {}) => account(id, ledger, { type: "credit", subtype: "credit_card", ...more });
const item = (more = {}) => ({ id: "c", name: "Room", amount: 300, kind: "housing", everyMonths: 1, dueDay: 5, decision: "keep", match: "paper room", ...more });
// Rows in every month since June, so nothing is missing from the start.
const STEADY = ["06", "07", "08", "09", "10", "11", "12"].flatMap((month) => ["01", "09", "16", "23", ...(month === "12" ? ["29"] : ["30"])].map((day) => row(`s${month}${day}`, "1.00", "Paper shop", `2026-${month}-${day}`)))
  .concat(["06", "07", "08", "09", "10", "11", "12"].map((month) => row(`r${month}`, "300.00", "Paper room", `2026-${month}-05`)));
const set = ({ accounts = [account("a", "1000.00")], rows = [], steady = true, settings = {}, runway = {}, items = [item()], budget = { monthlySpendLimit: 1000 }, data = {}, more = {} } = {}) => ({
  "finance-data": { accounts: Object.fromEntries(accounts.map((x) => [x.id, x])), transactions: Object.fromEntries([...(steady ? STEADY : []), ...rows].map((x) => [x.id, x])), lastSync: "2026-12-30T12:00:00.000Z", ...data },
  "analysis-settings": { runway: { monthlyIncome: 0, items, ...runway }, ...settings }, "budget-settings": budget, ...more });
const work = (records, owner = OWNER, now = NOW) => plan(records, owner, { now });
const says = (part, records, pattern, owner) => { const got = work(records, owner)[part]; assert.equal(got.complete, false, String(pattern)); assert.match(got.doubts.join("\n"), pattern); };

test("PLAN-1 the older code's answers on made-up records", () => {
  assert.ok(CASES.length >= 7);
  for (const { now, files, want } of CASES) {
    const got = work(freeze(files), OWNER, new Date(now));   // frozen, so a change to the records would throw. PLAN-7
    const mine = copy(Object.fromEntries(NAMES.map((name) => [name, got[name].value])));
    // The case holds the number of daily balances, and every 30th of them with the last.
    for (const scenario of Object.values(mine.runway.scenarios)) { scenario.days = scenario.points.length; scenario.points = scenario.points.filter((_, i, all) => i % 30 === 0 || i === all.length - 1); }
    assert.deepEqual(mine, want);
  }
});
test("PLAN-1 figures a person can check", () => {
  const f = work(set({ rows: [row("k", "40.00", "Kite club", "2026-11-01"), row("l", "40.00", "Kite club", "2026-12-01")], settings: { manualBills: [{ id: "m", name: "Parcel box", amount: 12.5, dueDay: 13 }, { id: "n", name: "Attic", amount: 7, dueDay: 14 }, { id: "o", name: "Cellar", amount: 9, dueDay: 30 }] },
    budget: { monthlySpendLimit: 1000, safetyBuffer: 50, categoryBudgets: { groceries: 100 } }, runway: { monthlyIncome: 100, everydayMonthly: 36.5 } }));
  const kite = f.bills.value.detected.find((bill) => bill.name === "Kite club");
  assert.deepEqual([kite.amount, kite.lastDate, kite.nextDate, kite.gapDays], [40, "2026-12-01", "2026-12-31", 30]);
  assert.deepEqual(f.bills.value.due, [{ name: "Cellar", amount: 9, date: "2026-12-30" }, { name: "Kite club", amount: 40, date: "2026-12-31" }, { name: "Paper room", amount: 300, date: "2027-01-04" }, { name: "Parcel box", amount: 12.5, date: "2027-01-13" }]);   // today and the 14 days after it
  assert.equal(f.bills.value.monthlyTotal, 40 + 300 + 1 + 12.5 + 7 + 9);
  const { spent, monthlyRemaining, remainingNeedsReserve, safeDiscretionaryThisMonth } = f.budget.value;   // 5 + 300 + 40 spent, 50 kept back, 100 for groceries
  assert.deepEqual([spent, monthlyRemaining, remainingNeedsReserve, safeDiscretionaryThisMonth], [345, 605, 100, 505]);
  const { freeCash, committed, spending, burn, scenarios, upcoming } = f.runway.value;
  assert.deepEqual([freeCash, committed, spending, burn, upcoming[0].date], [1000, 300, 336.5, 236.5, "2027-01-05"]);
  assert.deepEqual([scenarios.asIs.runsOutOn, scenarios.asIs.points[6]], ["2027-05-05", { date: "2027-01-05", balance: 712.53 }]);   // 1,000 - 300 + 6 days of 63.50 a month. On 5 April 0.42 is left
  assert.equal(work(set({ items: [item({ amount: 10 })], runway: { everydayMonthly: 0 } })).runway.value.scenarios.asIs.runsOutOn, null);   // not within two years
});
test("another income gives what the same income saved would (FIN-16)", () => {
  const given = { items: [item(), item({ id: "c2", name: "Club", match: "club", amount: 40, decision: "cancel" }), item({ id: "c3", name: "Gone", match: "gone", decision: "cancelled", cancelledOn: "2026-01-01" })] };
  const held = work(set({ ...given, runway: { monthlyIncome: 100, everydayMonthly: 36.5 } })).runway.value, kept = JSON.stringify(held);
  for (const monthlyIncome of [0, 50.5, 100, 9000]) assert.deepEqual(require("./plan.js").parts.runwayWith(held, monthlyIncome), work(set({ ...given, runway: { monthlyIncome, everydayMonthly: 36.5 } })).runway.value.scenarios);
  assert.equal(JSON.stringify(held), kept);
});

test("a long name that is cut at a space can be left out too (EDIT-4)", () => {
  const name = `${"kite ".repeat(23)}abcd club`, twice = [row("k", "40.00", name, "2026-11-01"), row("l", "40.00", name, "2026-12-01")];   // the 120th letter is the space
  const listed = (dismissedBills) => work(set({ rows: twice, settings: { dismissedBills } })).bills.value.detected.filter((bill) => bill.key.startsWith("kite")), [{ key }] = listed([]);
  assert.deepEqual([key.length, listed([key.trim()]).length], [120, 0]);   // Atlas stores it without the space
});
test("PLAN-1 the days a bill or commitment falls on", () => {
  const next = (dueDay, now) => work(set({ settings: { manualBills: [{ id: "m", name: "Parcel box", amount: 1, dueDay }] } }), OWNER, new Date(now)).bills.value.due.find((bill) => bill.name === "Parcel box")?.date;
  assert.deepEqual([next(31, "2026-02-20T12:00:00Z"), next(31, "2026-02-28T12:00:00Z"), next(30, "2026-01-31T12:00:00Z"), next(5, "2026-12-30T12:00:00Z"), next(31, "2028-02-29T12:00:00Z")], ["2026-02-28", "2026-02-28", undefined, "2027-01-05", "2028-02-29"]);
  const due = (more, now = NOW) => work(set({ items: [item(more)] }), OWNER, now).runway.value.items[0].nextDue;
  assert.deepEqual([due({ dueDay: 30 }), due({ dueDay: 31 }), due({ everyMonths: 3, nextDate: "2026-05-31", dueDay: null }), due({ everyMonths: 12, nextDate: "2027-06-10", dueDay: 10 }), due({ decision: "cancelled" })], ["2027-01-30", "2026-12-31", "2027-02-28", "2027-06-10", null]);
});
test("PLAN-1 a payment that stopped is missed after a week, in the attention list as well", () => {
  const paid = (...dates) => set({ rows: dates.map((date, i) => row(`p${i}`, "200.00", LENDER, date)) });
  const missed = (records, now) => work(records, OWNER, now).missed.value.map((entry) => entry.text);
  const late = paid("2026-09-20", "2026-10-20", "2026-11-20");
  assert.deepEqual([missed(late, new Date("2026-12-27T18:00:00Z")).length, missed(late, new Date("2026-12-28T18:00:00Z")).length], [0, 1]);
  assert.match(missed(late)[0], /payment seen since 2026-11-20\. Payments cover through 2026-11; the next was due around 2026-12-20/);
  assert.deepEqual([missed(paid("2026-09-20", "2026-10-20", "2026-10-21", "2026-11-20")), missed(paid("2026-11-20")), missed(paid("2026-09-20", "2026-10-20", "2026-11-20", "2026-12-20"))], [[], [], []]);
  const other = (more, text = LENDER) => missed(set({ accounts: [account("a", "1.00"), card("k", "-1.00")], rows: ["2026-09-20", "2026-10-20", "2026-11-20"].map((date, i) => row(`p${i}`, more.amounts?.[i] || "200.00", text, date, { accountId: more.accountId || "a" })) })).length;
  assert.deepEqual([other({}), other({ accountId: "k" }), other({}, `${LENDER} card payment`), other({}, `${OWNER.words.cardNames[0]} ${LENDER}`)], [1, 0, 0, 0]);   // a card is paid when it is used
  assert.deepEqual([other({ amounts: ["200.00", "200.00", "600.00"] }), other({ amounts: ["200.00", "200.00", "600.01"] })], [1, 0]);   // more than three times the usual pays a loan off
});
test("PLAN-1 purchases a card's feed left out count as spending", () => {
  const records = (more = {}) => set({ accounts: [account("a", "1000.00"), card("k", "-500.00", { institution: GAPS, ...more })], rows: [row("p", "100.00", "Made-up Card payment", "2026-12-01"), row("q", "30.00", "Paper kite", "2026-12-02", { accountId: "k" })],
    data: { cardBalanceSnapshots: [{ accountId: "k", providerBalanceDate: "2026-10-31", rawBalance: "-200.00" }] } });
  const [gap] = work(records()).runway.value.delayedCards;   // 500 owed now, 200 then, 100 paid and 30 listed
  assert.deepEqual([gap.days, gap.charges, gap.itemized, gap.missing, gap.monthly, gap.notItemized], [60, 400, 30, 370, 202.78, 202.78]);
  assert.match(work(records()).runway.value.attention.map((entry) => entry.text).join(), /^Made-up Card: about \$370 of charges since 2026-10-31/);
  assert.deepEqual(work(records({ institution: "Made-up Card" })).runway.value.delayedCards, []);
});
test("PLAN-1 the exact limits of the older rules", () => {
  const runway = (more) => work(set(more)).runway.value, kinds = (more) => runway(more).attention.map((entry) => entry.kind), alone = (more) => set({ steady: false, ...more });
  const again = (first) => work(alone({ rows: [row("k", "40.00", "Kite club", first), row("l", "40.00", "Kite club", "2026-12-25")] })).bills;
  assert.deepEqual([again("2026-12-05").value.detected.length, again("2026-12-06").value.detected.length], [1, 0]);   // 20 days apart, and 19
  assert.doesNotMatch(work(alone({ rows: [row("k", "40.00", "Kite club", "2026-11-10"), row("l", "40.00", "Kite club", "2026-12-05")] })).bills.doubts.join(), /has not come/);   // expected today
  const loan = (date) => kinds({ rows: [row("k", "40.00", "Kite boat", date)], items: [item({ name: "Boat", kind: "loan", match: "kite boat" })] });
  assert.deepEqual([loan("2026-11-20"), loan("2026-11-19")], [[], ["payment_not_seen"]]);   // 40 days, and 41
  const statement = (balanceDate, more) => kinds({ accounts: [account("a", "1.00"), account("Attic", "1.00", { source: "statements", balanceDate, ...more })] });
  assert.deepEqual([statement("2026-11-15"), statement("2026-11-14"), statement("2026-11-14", { closed: true })], [[], ["stale_account"], []]);   // 45 days, and 46
  assert.match(runway({ accounts: [account("a", "1.00"), account("Attic", "1.00", { source: "statements", balanceDate: "2026-11-14" }), account("Example Bank loft", "1.00", { source: "statements", balanceDate: "2026-11-14" })] }).attention[0].text, /Example Bank Attic \(2026-11-14\), Example Bank loft \(/);
  const cancelled = (cancelledOn) => runway({ items: [item({ decision: "cancelled", cancelledOn })] }).items[0].chargedAfterCancel;
  assert.deepEqual([cancelled("2026-12-05"), cancelled("2026-12-04")], [false, true]);
  const near = (amount, size) => Boolean(runway({ rows: [row("k", amount, "Kite boat")], items: [item({ amount: size, match: "kite boat", matchAmount: true })] }).items[0].lastCharge);
  assert.deepEqual([near("5.25", 5), near("5.26", 5), near("309.00", 300), near("309.01", 300)], [true, false, true, false]);   // 0.25, or 3 percent
  assert.equal(runway({ rows: [row("k", "5.00", "Kite boat", "2026-12-30")], items: [item({ match: "kite boat" })] }).items[0].lastCharge.date, "2026-12-30");   // today counts
  assert.deepEqual([work(set({ accounts: [account("a", "0")] })), work(set({ accounts: [account("a", "300.00")], runway: { everydayMonthly: 0 } }))].map((f) => f.runway.value.scenarios.asIs.runsOutOn), ["2026-12-30", "2027-01-05"]);   // nothing left is the end
  assert.equal(runway({ items: [item({ everyMonths: 24, nextDate: "2026-01-05" })] }).items[0].everyMonths, 24);
  assert.equal(work(alone({ rows: Array.from({ length: 10 }, (_, i) => row(`k${i}`, "40.00", `Kite${"abcdefghij"[i]} insurance`)) })).bills.value.suggestions.length, 8);
  const gap = (ledger, institution = GAPS, date = "2026-12-02") => runway({ accounts: [account("a", "1000.00"), card("k", ledger, { institution })], rows: [row("q", "30.00", "Paper kite", date, { accountId: "k" })], data: { cardBalanceSnapshots: [{ accountId: "k", providerBalanceDate: "2026-10-31", rawBalance: "-200.00" }] } }).delayedCards;
  assert.deepEqual([gap("-230.99").length, gap("-231.00").length, gap("-300.00", GAPS, "2026-10-31")[0].itemized, gap("-300.00", GAPS, "2026-12-30")[0].itemized], [0, 1, 0, 30]);   // under a dollar is left alone, and the day of the first balance does not count
  const listed = GAPS.slice(GAPS.indexOf("(") + 1, -1), older = (text) => text.replace(/\s*\(.*?\)/g, "");
  for (const text of [`Kite (${listed}) (new)`, `Kite ((${listed}) x)`, `( ${listed}`, `Kite (a\nb) ${listed} (c)`, `Kite ) ${listed} (`, `Kite  (\n(${listed}) y (z`]) assert.equal(gap("-300.00", text)[0].name, older(text), JSON.stringify(text));
});

test("PLAN-1 which rows count for the bills and the runway", () => {
  const kites = (first, last, more = {}) => set({ steady: false, rows: [row("k", "40.00", "Kite club", first), row("l", "40.00", "Kite club", last)], ...more }), found = (records, now) => work(records, OWNER, now).bills.value.detected.length;
  const evening = new Date("2026-12-31T03:00:00Z");   // still the 30th in Chicago. The older app counts back from the UTC day
  assert.deepEqual([found(kites("2026-10-29", "2026-12-01")), found(kites("2026-10-28", "2026-12-01")), found(kites("2026-10-30", "2026-12-01"), evening), found(kites("2026-10-29", "2026-12-01"), evening)], [1, 0, 1, 0]);
  const code = `process.env.TZ = "America/Winnipeg"; const { plan } = require("./plan.js"), [records, owner] = JSON.parse(process.argv[1]), f = plan(records, owner, { now: new Date("2026-12-31T03:00:00Z") }); console.log(f.today, f.bills.value.detected.length);`;
  for (const [first, count] of [["2026-10-29", 0], ["2026-10-30", 1]]) assert.equal(spawnSync(process.execPath, ["-e", code, JSON.stringify([kites(first, "2026-12-01"), OWNER])], { cwd: __dirname, encoding: "utf8" }).stdout.trim(), `2026-12-30 ${count}`);
  const away = work(kites("2026-11-01", "2026-12-01", { settings: { dismissedBills: ["  Kite  CLUB "] } }));
  assert.deepEqual([away.bills.value.detected, away.bills.value.monthlyTotal, away.runway.value.unlisted], [[], 0, []]);
  const listed = (text) => work(kites("2026-11-01", "2026-12-01", { rows: ["2026-11-01", "2026-12-01"].map((date, i) => row(`k${i}`, "40.00", text, date)) })).runway.value.unlisted.length;
  assert.deepEqual(["Kite club", "Kite ATM", "Kite epayment", "Kite interest charge"].map(listed), [1, 0, 0, 0]);
  const ahead = work(set({ rows: [row("f", "300.00", "Paper room", "2026-12-31"), row("g", "40.00", "Kite club", "2026-12-01"), row("h", "40.00", "Kite club", "2027-01-01")] })).runway.value;
  assert.deepEqual([ahead.items[0].lastCharge.date, ahead.unlisted.map((bill) => bill.name)], ["2026-12-05", ["Paper shop"]]);   // a row dated ahead was not charged yet
  const loan = (date, everyMonths) => work(set({ rows: [row("k", "40.00", "Kite boat", date)], items: [item({ name: "Boat", kind: "loan", match: "kite boat", everyMonths })] })).runway.value.attention.length;
  assert.deepEqual([loan("2026-09-01", 3), loan("2026-08-31", 3)], [0, 1]);   // 120 days, and 121
  const usual = (amount) => work(set({ rows: ["2026-08-20", "2026-09-20", "2026-10-20", "2026-11-20"].map((date, i) => row(`p${i}`, i === 3 ? amount : "200.00", LENDER, date)) })).missed.value[0].text.match(/through (\S+);/)[1];
  assert.deepEqual([usual("210.00"), usual("210.01"), usual("190.00"), usual("189.99")], ["2026-11", "2026-10", "2026-11", "2026-10"]);   // within 5 percent it is the usual payment
});

test("PLAN-2 the two lists are the owner's, and nothing else decides", () => {
  const club = { rows: [row("k", "40.00", "Kite club", "2026-11-01"), row("l", "40.00", "Kite club", "2026-12-01")] };
  const unlisted = (neverBills) => work(set(club), { ...OWNER, plan: { ...OWNER.plan, neverBills } }).runway.value.unlisted.map((bill) => bill.name);
  assert.deepEqual([unlisted(["kite club"]), unlisted([])], [["Paper shop"], ["Kite club", "Paper shop"]]);
  assert.deepEqual(figures(set(), { ...OWNER, plan: undefined }, { now: NOW }), figures(set(), OWNER, { now: NOW }));   // settings stored before stay good
});
test("PLAN-2 the owner's own words make a single charge look like a bill", () => {
  const word = OWNER.plan.billWords[0], records = set({ rows: [row("k", "40.00", `Kite ${word} 12`)] }), names = (billWords) => work(records, { ...OWNER, plan: { ...OWNER.plan, billWords } }).bills;
  assert.deepEqual([names([word]).value.suggestions.map((entry) => entry.key), names([]).value.suggestions, names([word]).complete, names([]).complete], [[`kite ${word}`], [], true, true]);
  assert.match(names(undefined).doubts.join(), /Some suggestions may be missing\. Atlas has no list of your own words that mark a bill/);
  assert.equal(names(undefined).value.monthlyTotal, names([word]).value.monthlyTotal);
});
test("PLAN-3 a mistake in plan costs only the figures that need it", () => {
  const good = work(set()), page = figures(set(), OWNER, { now: NOW });
  for (const [given, pattern, runway, bills] of [[[], /plan has to hold/, true, true], ["secretly", /plan has to hold/, true, true], [{ ...OWNER.plan, neverBill: [] }, /does not know: neverBill\.$/, true, true], [{ ...OWNER.plan, neverBills: "secretly" }, /plan\.neverBills/, true, false], [{ ...OWNER.plan, neverBills: ["ab"] }, /plan\.neverBills/, true, false],
    [{ ...OWNER.plan, unlistedCards: ["card"] }, /plan\.unlistedCards holds a word that fits everyday/, true, false], [{ ...OWNER.plan, billWords: ["loan"] }, /plan\.billWords holds/, false, true]]) {
    const owner = { ...OWNER, plan: given }, f = work(set(), owner), shown = figures(set(), owner, { now: NOW });
    assert.deepEqual([shown.refused.length, { ...shown, refused: [] }], [1, page]);   // FIN-02's figures are all there
    assert.deepEqual([f.refused, good.refused], [shown.refused, []]);
    assert.match(shown.refused[0], pattern); assert.doesNotMatch(JSON.stringify([f, shown]), /secretly/);
    assert.deepEqual([f.budget, f.missed, f.bills.value], [good.budget, good.missed, good.bills.value]);
    assert.deepEqual([f.runway.value === null, pattern.test(f.runway.unknown[0] || "")], [runway, runway]);
    assert.deepEqual([f.bills.complete, f.bills.doubts.some((text) => pattern.test(text))], [!bills, bills]);
  }
});
test("PLAN-3 what is missing is named, and the other figures are still given", () => {
  const unknown = (records, owner) => { const f = work(records, owner); return Object.fromEntries(NAMES.map((name) => [name, f[name].unknown])); }, none = { bills: [], budget: [], missed: [], runway: [] };
  assert.deepEqual(unknown(set()), none);
  for (const name of ["unlistedCards", "neverBills"]) { const owner = copy(OWNER); delete owner.plan[name]; assert.deepEqual(unknown(set(), owner), { ...none, runway: [`plan.${name}`] }); assert.deepEqual(work(set(), owner).missing, [`plan.${name}`]); }
  for (const budget of [undefined, {}, { monthlySpendLimit: 0 }, { monthlySpendLimit: "" }]) assert.deepEqual(unknown({ ...set(), "budget-settings": budget }), { ...none, budget: ["No monthly limit is set."] });
  for (const limit of ["abc", -5, 10000001, "0.001"]) assert.deepEqual(unknown(set({ budget: { monthlySpendLimit: limit } })).budget, ["The monthly limit cannot be read."]);
  for (const items of [[], undefined, "x", [item({ amount: "abc" })]]) { const records = set(); records["analysis-settings"].runway.items = items; assert.deepEqual(unknown(records), { ...none, runway: ["No commitments are entered."] }); }
  const bare = work(set(), null);
  for (const name of NAMES) assert.deepEqual([bare[name].value, bare[name].shown, bare[name].complete], [null, "Not known", false]);
  const empty = work(set({ accounts: [], steady: false }));
  for (const name of NAMES) assert.equal(empty[name].value, null);
  assert.deepEqual(work(set({ accounts: [] })).runway.unknown, ["No accounts are here."]);
});
test("PLAN-3 an everyday word is a good text as long as it finds one merchant", () => {
  const bill = (id, text, amount = "80.00", dates = ["2026-10-08", "2026-11-08", "2026-12-08"]) => dates.map((date, i) => row(`${id}${i}`, amount, text, date));
  const cover = (rows, more = {}) => work(set({ rows, items: [item(), item({ id: "d", name: "Cover", amount: 80, dueDay: 8, match: "insurance", ...more })] })).runway;
  for (const [word, texts] of Object.entries({ insurance: ["Beech insurance 123", "BEECH INSURANCE PAYMENT", "Beech Home Insurance"], mortgage: ["Beech mortgage pmt"], internet: ["Internet 0042"], electric: ["Beech Electric Co"], mobile: ["Beech mobile"] })) {
    const f = cover(texts.flatMap((text, i) => bill(`k${i}`, text, "80.00", [`2026-${12 - i}-08`])), { match: word });
    assert.deepEqual([f.value?.items[1].lastCharge.amount, f.doubts], [80, []], word);
  }
  const both = (...texts) => cover(texts.map((text, i) => row(`k${i}`, "80.00", text, `2026-${12 - i}-08`)));
  for (const word of ["payment", "withdrawal", "deposit", "pmt", "pymt", "epay", "epayment", "ach"]) assert.deepEqual([both(`Beech insurance ${word}`, "Beech home insurance").doubts, both(`Beech insurance ${word}`, "Beech home insurance").unknown], [[], []], word);
  const two = [...bill("k", "Beech insurance"), ...bill("l", "Alder insurance", "12.00")], says = "fits charges of more than one merchant";
  assert.deepEqual([cover(two).value, cover(two).unknown], [null, [`The text to find Cover by ${says}, so it would take other purchases for itself.`]]);
  assert.deepEqual(cover(two, { matchAmount: true }).doubts, []);   // the amount leaves one of them
  const same = cover([...bill("k", "Beech insurance"), ...bill("l", "Alder insurance")], { matchAmount: true });
  assert.deepEqual([same.value.committed, same.doubts], [380, [`The text to find Cover by ${says}, so some of them may not be its own.`]]);
  const gone = cover(two, { decision: "cancelled", cancelledOn: "2026-12-20" });
  assert.deepEqual([gone.value.committed, gone.doubts.length], [300, 1]);
  assert.equal(cover([...bill("k", "Beech insurance"), ...bill("l", "Alder insurance", "80.00", ["2026-08-31"])]).complete, true);   // the merchant before, out of the three months
  assert.equal(cover([...bill("k", "Beech insurance"), ...bill("l", "Alder insurance", "80.00", ["2026-09-01"])]).value, null);
  assert.equal(cover([...bill("k", "Beech insurance"), row("m", "80.00", "Insurance payment", "2026-12-09")]).value, null);   // no name says whose it is
});
test("PLAN-3 an amount that cannot be read is not 0 in silence", () => {
  says("runway", set({ runway: { monthlyIncome: undefined } }), /No monthly income is entered, so it counts as 0/);
  for (const monthlyIncome of ["abc", -5]) says("runway", set({ runway: { monthlyIncome } }), /income cannot be read and counts as 0/);
  for (const everydayMonthly of ["abc", -5]) says("runway", set({ runway: { everydayMonthly } }), /everyday spending cannot be read/);
  says("budget", set({ budget: { monthlySpendLimit: 1000, safetyBuffer: "abc" } }), /safety buffer cannot be right/);
  says("budget", set({ budget: { monthlySpendLimit: 1000, categoryBudgets: { dining: "abc" } } }), /limit for Dining cannot be right/);
  says("budget", set({ budget: { monthlySpendLimit: 1000, categoryBudgets: { gone: 5 } } }), /1 limit\(s\) belong to a category that is not here/);
  says("budget", set({ budget: { monthlySpendLimit: 1000, categoryBudgets: "x" } }), /limits per category cannot be read/);
});

test("PLAN-4 full and fresh records give no doubt", () => assert.deepEqual(NAMES.map((name) => work(set())[name].doubts), [[], [], [], []]));
test("PLAN-4 old, failed or missing data is a doubt for every figure", () => {
  for (const [more, pattern] of [[{ data: { lastSync: "2026-12-27T12:00:00.000Z" } }, /3 days ago/], [{ data: { lastSyncAttempt: { status: "failed" } } }, /update failed/], [{ rows: [row("x", "5.00", "Kite", "2026-12-28", { status: "pending" })] }, /1 pending/], [{ rows: [row("x", null, "Kite")] }, /no amount/],
    [{ rows: [row("x", "5.00", "Kite", "2026-02-31")] }, /no real date/], [{ rows: [row("x", "5.00", "Kite", "2027-01-02")] }, /dated in the future/], [{ rows: [row("x", "5.00", "Kite", "2026-12-28", { status: "held" })] }, /neither pending nor posted/], [{ accounts: [account("a", "1.00"), account("b", "1.00")] }, /b has no transactions/], [{ accounts: [account("a", "1.00", { balanceDate: "2026-12-20", balanceAt: null })] }, /10 days old/]])
    for (const name of NAMES) says(name, set(more), pattern);
  const short = (start) => ({ ...set({ steady: false, rows: STEADY.filter((entry) => entry.date >= start) }) });
  assert.deepEqual(NAMES.map((name) => /records start on/.test(work(short("2026-10-05"))[name].doubts.join())), [false, false, true, true]);
});
test("PLAN-4 a recurring charge that did not come, and bills that cannot be used", () => {
  const club = (last) => set({ rows: [row("k", "40.00", "Kite club", "2026-11-01"), row("l", "40.00", "Kite club", last)] });
  says("bills", club("2026-11-30"), /Kite club was expected on 2026-12-29 and has not come/);
  assert.equal(work(club("2026-12-01")).bills.complete, true);
  assert.match(work({ ...club("2026-11-30") }).bills.value.due.map((bill) => bill.name).join(), /^(?!.*Kite)/);
  says("bills", set({ settings: { manualBills: [{ name: "Attic", amount: 7 }] } }), /Attic has no due day/);
  says("bills", set({ settings: { manualBills: [{ name: "Attic", amount: "abc", dueDay: 1 }, { name: "", amount: 5, dueDay: 1 }] } }), /2 bill\(s\) could not be read/);
  says("bills", set({ settings: { manualBills: { name: "Attic" } } }), /The bills cannot be read/);
});
test("PLAN-4 a commitment that cannot be trusted", () => {
  for (const [more, pattern] of [[{ dueDay: null }, /Room has no due day, so it counts on the first/], [{ match: "kite mast" }, /Room was never seen/], [{ match: "" }, /no text to find it by/], [{ nextDate: "soon" }, /next date that does not exist/], [{ nextDate: "2027-02-31" }, /next date that does not exist/], [{ everyMonths: 3 }, /no next date/],
    [{ everyMonths: 40 }, /number of months that cannot be right, and counts every month/], [{ decision: "perhaps" }, /not known and is counted as kept/], [{ decision: "cancelled" }, /cancelled without a real date/]]) says("runway", set({ items: [item(more)] }), pattern);
  says("runway", set({ items: [item(), item({ id: "d", amount: "abc" }), item()] }), /2 commitment\(s\) could not be read/);   // the last one has an ID that is already used
});
const RENT = { accounts: [account("a", "10000.00")], runway: { everydayMonthly: 200 } }, rent = (more) => item({ name: "Rent", amount: 1000, ...more });
const rents = (amount, ...dates) => ["06", "07", "08", "09", "10", "11", "12"].map((month) => `2026-${month}-05`).concat(dates).map((date, i) => row(`w${i}`, amount, "Willow Court", date));
const lease = (more, rows = rents("1000.00")) => work(set({ ...RENT, rows, items: [rent({ match: "willow court", ...more })] })).runway;
test("PLAN-4 a commitment whose next date is far off", () => {
  assert.deepEqual([lease().doubts, lease().value.scenarios.asIs.runsOutOn], [[], "2027-09-05"]);
  for (const nextDate of ["2032-01-05", "2126-01-05", "2028-12-30"]) { const f = lease({ nextDate, dueDay: null }); assert.equal(f.value.scenarios.asIs.runsOutOn, null); assert.match(f.doubts.join(), /Rent has no date in the next 730 days, so it counts as nothing/); }
  for (const [more, late] of [[{ nextDate: "2027-01-30", dueDay: 30 }, false], [{ nextDate: "2027-01-31", dueDay: 31 }, true], [{ nextDate: "2027-04-02", dueDay: 2, everyMonths: 3 }, false], [{ nextDate: "2027-04-05", dueDay: 5, everyMonths: 3 }, true], [{ nextDate: "2028-12-29", dueDay: 29 }, true]])
    assert.equal(/Rent is first counted on \S+, more than one payment from now/.test(lease(more).doubts.join()), late, JSON.stringify(more));   // 31 days a month, and one more
  assert.deepEqual(lease({ nextDate: "2126-01-05", decision: "cancelled", cancelledOn: "2026-12-10" }).doubts, []);
});
test("PLAN-4 a commitment that is charged at another amount", () => {
  assert.match(lease({}, rents("1500.00")).doubts.join(), /Rent is entered as \$1,000\.00, but its last charge was \$1,500\.00 on 2026-12-05/);
  const differs = (entered, charged) => /its last charge was/.test(lease({ amount: entered }, rents(charged)).doubts.join());
  assert.deepEqual([["1050.00", 1000], ["1050.01", 1000], ["950.00", 1000], ["949.99", 1000], ["105.00", 80], ["105.01", 80], ["55.00", 80], ["54.99", 80]].map(([charged, entered]) => differs(entered, charged)), [false, true, false, true, false, true, false, true]);
});
test("PLAN-4 a commitment that was due and not seen is left out as if paid", () => {
  const late = (more, rows, now = NOW) => work(set({ ...RENT, rows, items: [rent({ match: "willow court", ...more })], data: { lastSync: now.toISOString() } }), OWNER, now).runway.doubts.filter((text) => text.startsWith("Rent")).join();
  const until = (last) => rents("1000.00").filter((entry) => entry.date <= last);
  assert.match(late({}, until("2026-11-30")), /Rent was due on 2026-12-05 and was last seen on 2026-11-05\. The runway leaves that payment out, as if it were paid/);
  assert.match(late({}, until("2026-08-30")), /Rent was due on 2026-12-05 and was last seen on 2026-08-05/);   // no loan, and gone for months
  assert.match(late({ dueDay: 30 }, until("2026-12-31")), /was due on 2026-12-30/);   // today
  assert.equal(late({ dueDay: 31 }, [...until("2026-11-10"), row("x", "1000.00", "Willow Court", "2026-11-30")]), "");   // tomorrow
  const seen = (date) => late({}, [...until("2026-11-10"), row("x", "1000.00", "Willow Court", date)]);
  assert.deepEqual([seen("2026-11-25"), Boolean(seen("2026-11-24"))], ["", true]);   // ten days early, and eleven
  const quarter = (nextDate, last) => late({ everyMonths: 3, nextDate, dueDay: null }, [row("x", "1000.00", "Willow Court", last)]);
  assert.deepEqual([quarter("2027-02-28", "2026-11-28"), quarter("2025-02-28", "2026-11-28"), Boolean(quarter("2027-02-28", "2026-08-28")), Boolean(quarter("2026-05-31", "2026-08-31"))], ["", "", true, true]);
  assert.match(quarter("2026-05-31", "2026-08-31"), /was due on 2026-11-30/);
});
test("PLAN-4 a commitment that was due: every few months, and without a next date", () => {
  const due = (more, last) => lease({ everyMonths: 3, dueDay: null, ...more }, [row("x", "1000.00", "Willow Court", last)]).doubts.filter((text) => /was due on/.test(text)).join();
  assert.equal(due({ nextDate: "2026-12-31" }, "2026-09-30"), "");   // due tomorrow, and three months before that
  assert.match(due({ nextDate: "2026-12-31" }, "2026-09-19"), /was due on 2026-09-30/);
  assert.equal(due({ dueDay: 5 }, "2026-10-05"), "");   // nobody said in which month
});
test("PLAN-4 a commitment that is charged more often than entered", () => {
  const often = (more, rows) => lease(more, rows).doubts.some((text) => /Rent is entered as every \d+ months, but its charges come more often/.test(text)), on = (...dates) => dates.map((date, i) => row(`x${i}`, "1000.00", "Willow Court", date));
  for (const everyMonths of [2, 3, 6, 12]) for (const nextDate of ["2027-01-05", "2027-02-05"]) assert.equal(often({ everyMonths, nextDate }), true, `${everyMonths} ${nextDate}`);
  const two = { everyMonths: 2, nextDate: "2027-02-05" };
  assert.deepEqual(lease(two, on("2026-08-05", "2026-10-05", "2026-12-05")).doubts, []);
  assert.deepEqual([often(two, on("2026-10-17", "2026-12-05")), often(two, on("2026-10-16", "2026-12-05"))], [true, false]);   // 49 days, and 50
  assert.equal(often(two, on("2026-08-05", "2026-09-05", "2026-12-05")), false);   // it was monthly once
  assert.equal(often(two, on("2026-06-05", "2026-08-05", "2026-09-05", "2026-10-05")), true);   // only the last three
  assert.deepEqual([often(two, on("2026-10-05", "2026-10-15", "2026-11-25")), often(two, on("2026-10-05", "2026-10-16", "2026-11-25"))], [false, true]);   // 10 days apart is one payment
  const half = (amount) => often(two, [...on("2026-10-05", "2026-12-05"), row("h", amount, "Willow Court", "2026-11-05")]);
  assert.deepEqual([half("500.00"), half("500.01")], [false, true]);
  assert.equal(often({}, on("2026-11-05", "2026-11-20", "2026-12-05")), false);   // once a month, with one more
  assert.deepEqual(lease({ everyMonths: 2, nextDate: "2027-02-05", decision: "cancelled", cancelledOn: "2026-12-10" }).doubts, []);
});
test("PLAN-4 a commitment that takes more than its schedule explains", () => {
  const took = (extra, more = {}, entered = "1000.00") => lease(more, [...rents(entered), ...extra]).doubts.filter((text) => /in the last three whole months/.test(text)).join();
  const other = (text, amount = "1000.00") => ["2026-09-20", "2026-10-20", "2026-11-20"].map((date, i) => row(`o${i}`, amount, text, date, { counterparty: "Willow Court" }));
  assert.equal(took(other("Willow Court garage")), "Rent took $6,000.00 in the last three whole months, which is more than $1,000.00 every month explains.");   // one name extends the other
  assert.ok(took(other("Kite mast")));   // only the counterparty is the same
  const cover = work(set({ ...RENT, rows: [...other("Insurance"), ...other("Insurance payment").map((entry, i) => ({ ...entry, id: `q${i}` }))], items: [rent({ match: "insurance" })] })).runway;
  assert.match(cover.doubts.join(), /Rent took \$6,000\.00/);   // both names are everyday words only
  const one = (amount, date = "2026-11-20", more) => Boolean(took([row("o", amount, "Willow Court", date)], more));
  assert.deepEqual([one("1200.00"), one("1200.01"), one("1200.01", "2026-08-31"), one("1200.01", "2026-12-01"), one("1200.01", "2026-09-01")], [false, true, false, false, true]);   // 4 x 1,050
  assert.deepEqual([["180.00", false], ["180.01", true]].map(([amount]) => Boolean(took([row("o", amount, "Willow Court", "2026-11-20")], { amount: 80 }, "80.00"))), [false, true]);   // 4 x 105
  const months = (nextDate, amount, everyMonths = 2) => Boolean(lease({ everyMonths, nextDate, dueDay: null }, [row("o", amount, "Willow Court", "2026-10-05")]).doubts.some((text) => /whole months/.test(text)));
  assert.deepEqual([months("2027-02-05", "2100.00"), months("2027-02-05", "2100.01"), months("2027-01-05", "3150.00"), months("2027-01-05", "3150.01"), months("2020-09-05", "3150.00"), months("2020-09-05", "3150.01"), months("2027-06-05", "1050.01", 12), months(null, "3150.00"), months(null, "3150.01")], [false, true, false, true, false, true, true, false, true]);
  assert.deepEqual(lease({ decision: "cancelled", cancelledOn: "2026-12-10" }, [...rents("1000.00"), ...other("Willow Court garage")]).doubts, []);
});
test("PLAN-4 money that is not there, and spending that is not seen yet", () => {
  assert.match(lease({ decision: "cancelled", cancelledOn: "2027-03-01" }).doubts.join(), /Rent is cancelled from 2027-03-01 on, but already counts as nothing/);
  assert.deepEqual(lease({ decision: "cancelled", cancelledOn: "2026-12-30" }).doubts, []);
  const closed = (ledger, more) => work(set({ accounts: [account("a", "10000.00"), account("Attic", ledger, { closed: true, source: "statements", ...more })], rows: [row("z", "-1.00", "Interest", "2026-08-01", { accountId: "Attic" })] })).runway.doubts.filter((text) => /is closed/.test(text)).join();
  assert.equal(closed("700.00"), "Attic is closed, but its last balance of $700.00 still counts.");
  assert.deepEqual([closed("0.00"), closed("5.00", { type: "other", subtype: "other" }), Boolean(closed("-5.00", { type: "credit", subtype: "credit_card" }))], ["", "", true]);
  const newer = (date, text = "Paper kite", more = {}) => work(set({ accounts: [account("a", "10000.00"), card("Blue", "-50.00")], rows: [row("y", "20.00", text, date, { accountId: "Blue" }), row("x", "20.00", text, "2026-12-27", { accountId: "Blue" })], ...more })).runway.doubts.join();
  assert.match(newer("2026-12-02"), /Blue has rows only since 2026-12-02, so the average for everyday spending can be too low/);
  assert.deepEqual([Boolean(newer("2026-10-01")), newer("2026-09-30"), newer("2026-12-02", "Card payment"), newer("2026-12-02", "Paper kite", { runway: { everydayMonthly: 5 } })], [true, "", "", ""]);
});
test("PLAN-4 an unsafe balance is a doubt on the runway too", () => {
  for (const [more, pattern] of [[{ ledger: null }, /available amount is used/], [{ ledger: "n/a" }, /cannot be read and is counted as 0/], [{ currency: "EUR" }, /not in dollars/]]) says("runway", set({ accounts: [account("a", "1000.00", more)] }), pattern);
  says("runway", set({ accounts: [account("a", "1000.00"), card("Blue", "12.50")] }), /Blue was paid too much/);
  const gap = (ledger, rawBalance) => work(set({ accounts: [account("a", "1000.00"), card("k", ledger, { institution: GAPS })], rows: [row("p", "30.00", "Paper kite", "2026-09-20", { accountId: "k" }), row("q", "30.00", "Paper kite", "2026-12-20", { accountId: "k" })], data: { cardBalanceSnapshots: [{ accountId: "k", providerBalanceDate: "2026-10-31", rawBalance }] } })).runway.doubts.filter((text) => /too few balances/.test(text)).length;
  assert.deepEqual([gap("-500.00", "-200.00"), gap("-500.00", "n/a"), gap("-500.00", null), gap("n/a", "-200.00")], [0, 1, 1, 1]);
});
test("PLAN-4 an ordinary owner has no doubt, on any day of a year", () => {
  const every = { rent: [5, 1000, "Willow Court", "willow court"], cover: [12, 85, "Beech Insurance", "insurance"], web: [18, 45, "Fernlight Internet 0042", "internet"], boat: [22, 210, "Alder Boats loan pmt", "alder boats"], club: [28, 12.99, "Kite Club", "kite club"] }, start = Date.UTC(2026, 0, 1), rows = [];
  for (let i = 0; i < 800; i += 1) {
    const at = new Date(start + i * 86400000), date = at.toISOString().slice(0, 10), day = at.getUTCDate();
    if (i % 2) rows.push(row(`g${i}`, String(10 + i % 37), "Paper shop", date, { accountId: "k" }));
    if (day === 1 || day === 15) rows.push(row(`e${i}`, "-1200.00", `${OWNER.profile.employerMatch} pay`, date));
    if (day === 25) rows.push(row(`c${i}`, "400.00", "Card payment", date), row(`d${i}`, "-400.00", "Card payment", date, { accountId: "k" }));
    for (const [id, [due, amount, text]] of Object.entries(every)) if (day === due) rows.push(row(`${id}${i}`, String(amount), text, date));
  }
  const items = Object.entries(every).map(([id, [dueDay, amount, , match]]) => item({ id, name: id, amount, dueDay, match, kind: id === "boat" ? "loan" : "bill" }));
  for (let i = 400; i < 765; i += 1) {
    const now = new Date(start + i * 86400000 + 64800000), today = now.toISOString().slice(0, 10), fresh = { balanceDate: today, balanceAt: now.toISOString() };
    const f = work(set({ steady: false, rows: rows.filter((entry) => entry.date <= today), items, runway: { monthlyIncome: 2400 }, accounts: [account("a", "9000.00", fresh), card("k", "-300.00", fresh)], data: { lastSync: now.toISOString() } }), OWNER, now);
    assert.deepEqual([f.runway.complete, f.runway.doubts], [true, []], today);
  }
});
test("PLAN-4 an average with a hole in it, and a card with too few balances", () => {
  says("runway", set({ steady: false, rows: STEADY.filter((entry) => !entry.date.startsWith("2026-10")) }), /No posted transaction is in 2026-10, so the average/);
  assert.equal(work(set({ runway: { everydayMonthly: 5 } })).runway.complete, true);
  says("runway", set({ steady: false, rows: STEADY.filter((entry) => entry.date > "2027") .concat(row("x", "5.00", "Paper room", "2027-01-01")) }), /No whole month is here yet/);
  const balances = (...dates) => set({ accounts: [account("a", "1000.00"), card("k", "-500.00", { institution: GAPS })], rows: [row("q", "30.00", "Paper kite", "2026-12-02", { accountId: "k" })], data: { cardBalanceSnapshots: dates.map((providerBalanceDate) => ({ accountId: "k", providerBalanceDate, rawBalance: "-1.00" })) } });
  for (const dates of [[], ["2026-11-16"], ["2026-09-20"]]) says("runway", balances(...dates), /k has too few balances/);   // 44 days, and 101
  assert.doesNotMatch(work(balances("2026-11-15")).runway.doubts.join(), /too few/);
});

test("PLAN-5 the places where the older arithmetic can move a figure", () => {
  const monthly = (amount, everyMonths) => work(set({ items: [item({ amount, everyMonths, nextDate: "2027-01-05" })] })).runway.value.items[0].monthly;
  assert.deepEqual([monthly(0.29, 2), monthly(0.31, 2)], [0.14, 0.16]);   // both are half a cent, 0.145 and 0.155
  const half = work(set({ budget: { monthlySpendLimit: 0.29 } }), OWNER, new Date("2026-11-15T12:00:00Z")).budget.value;
  assert.equal(half.plannedToDate, 0.14);   // 15 of 30 days
  const alike = (a, b) => work(set({ rows: [row("k", a, "Kite club", "2026-11-01"), row("l", b, "Kite club", "2026-12-01")] })).bills.value.detected.some((bill) => bill.name === "Kite club");
  assert.deepEqual([alike("40.08", "50.10"), alike("40.09", "50.10"), alike("60.00", "75.00")], [false, true, true]);   // the first and the last are 20 percent apart exactly
  const lasts = (cash) => work(set({ accounts: [account("a", cash)], items: [item({ nextDate: "2028-01-05" })], runway: { everydayMonthly: 36.5 } })).runway.value.scenarios.asIs.daysLeft;
  assert.deepEqual([lasts("12.00"), lasts("120.00")], [11, 100]);   // at 1.20 a day both end on a whole day, 10 and 100
  const text = read("../../docs/ai/apps/PLAN.md");
  for (const place of ["0.29", "40.08", "12.00"]) assert.ok(text.includes(place), place);
});

// A slow computer makes a clock limit fail, so this looks at growth instead: twice the text may take about three times as long at most.
// Linear work doubles and work that grows with the square takes four times as long. A loaded computer can spoil one reading, so a
// suspect is measured twice more and the best of each counts. The 100 ms keeps tiny times, which are mostly noise, out of it.
function steeper(run, n) {
  const took = (size) => { const at = performance.now(); run(size); return performance.now() - at; };
  run(1000); run(1000);      // the first uses of a pattern compile it, which would pass for slowness
  let one = took(n), two = took(2 * n);
  for (let again = 0; again < 2 && two > 3 * one + 100; again++) { one = Math.min(one, took(n)); two = Math.min(two, took(2 * n)); }
  return two > 3 * one + 100 ? [Math.round(one), Math.round(two)] : null;
}
test("PLAN-6 the growth check catches a pattern that grows with the square", () => {
  // One pause of the computer while the short text is read hides the growth, so catching it once in three tries is enough.
  assert.ok([1, 2, 3].some(() => steeper((n) => /\s+$/.test(" ".repeat(n) + "x"), 30000)));      // the classic slow trim
  assert.equal(steeper((n) => /x/.test(" ".repeat(n)), 30000), null);
});
test("PLAN-6 hostile text is quick", () => {
  const code = `const { plan } = require("./plan.js"), owner = require("./owner.sample.json"), gap = owner.plan.unlistedCards[0].slice(1, -1);
    ${steeper}
    const shapes = ["1", " ", "\\t \\n", "a ", "-", "x*", "(", ")", "( ", " (", "(\\n", "()", "loan ", "loan  pmt", "e payment ", "pymt", "card payment", gap, gap + " (", owner.words.banks[0] + " ", owner.words.lenders[0] + " ", "$,", "\\u0130"];
    const given = (text, match) => { const card = { id: "c", name: text, institution: gap + text, type: "credit", subtype: "credit_card", ledger: "-900", balanceDate: "2026-12-29", currency: "USD" };
      const t = (id, accountId, amount, date) => ({ id, accountId, amount, date, description: text, counterparty: text, category: text, status: "posted" }), one = (id, match) => ({ id, name: text, amount: 5, match, paidFrom: text, note: text, nextDate: "0001-01-01", everyMonths: 2, kind: "loan" });
      const records = { "finance-data": { accounts: { c: card, b: { id: "b", type: "depository", subtype: "checking", ledger: "1000000" }, s: { id: "s", name: text, institution: text, source: "statements", type: "depository", subtype: "checking", ledger: "1", balanceDate: "2026-01-01" } }, transactions: { x: t("x", "b", "5", "2026-12-20"), y: t("y", "b", "5", "2026-11-20"), z: t("z", "c", "5", "2026-10-20") }, cardBalanceSnapshots: [{ accountId: "c", providerBalanceDate: "2026-10-20", rawBalance: "-1" }] },
        "analysis-settings": { manualBills: [{ name: text, amount: text }], dismissedBills: [text], runway: { items: [one("k", text), one("l", "made up " + text)], checks: [{ text }] } }, "budget-settings": { monthlySpendLimit: 5, categoryBudgets: { [text]: 5 } } };
      records["analysis-settings"].runway.items[0].match = match; return records; };
    for (const shape of shapes) for (const before of ["", "made up "]) {
      const made = {}, run = (n) => { const text = shape.repeat(Math.ceil(n / shape.length)).slice(0, n); plan(made[n] ||= given(text, before + text), owner, { now: new Date("2026-12-30T18:00:00Z") }); };
      const found = steeper(run, 50000);
      if (found) { console.error(JSON.stringify(shape), "took", found[0], "ms, and", found[1], "ms for twice as much"); process.exit(1); } }`;
  const ran = spawnSync(process.execPath, ["-e", code], { cwd: __dirname, timeout: 120000, encoding: "utf8" });
  assert.equal(ran.status, 0, ran.stderr || "It never finished");
});
test("PLAN-6 20,000 rows of one merchant are quick", () => {
  for (const amount of [() => "5.00", (i) => String(20 * 1.3 ** (i % 40)), (i) => String((1 + i) * 100)]) {
    const rows = Array.from({ length: 20000 }, (_, i) => row(`t${i}`, amount(i), LENDER, new Date(Date.UTC(2026, 11, 30 - (i % 60))).toISOString().slice(0, 10)));
    const started = performance.now(), f = work(set({ rows, items: Array.from({ length: 100 }, (_, i) => item({ id: `c${i}`, match: `${LENDER} ${i}` })) }));
    assert.ok(f.runway.value && f.bills.value);
    assert.ok(performance.now() - started < 10000);
  }
});

test("PLAN-7 it loads in a page after figures.js and reaches nothing", () => {
  const page = vm.createContext({}, { codeGeneration: { strings: false } });
  vm.runInContext("Date.now = () => { throw new Error('the clock') }", page);
  for (const name of ["figures.js", "plan.js"]) vm.runInContext(read(name), page);
  const run = vm.runInContext("(r,o,t)=>FinancePlan.plan(JSON.parse(r),JSON.parse(o),{now:new Date(t)})", page);
  for (const { now, files } of [{ now: +NOW, files: OLDER }, ...CASES]) assert.deepEqual(copy(run(JSON.stringify(files), JSON.stringify(OWNER), now)), copy(work(files, OWNER, new Date(now))));
  assert.doesNotMatch(read("plan.js").replace('factory(require("./figures.js"))', ""), /new Date\(\)|Date\.now|require\(|fetch|XMLHttp|import\(|process\.|localStorage/);
  assert.throws(() => plan(set(), OWNER), /time/);
});

test("PLAN-8 missed payments stand in the attention list, in the older app's place", () => {
  const records = set({ rows: ["2026-09-20", "2026-10-20", "2026-11-20"].map((date, i) => row(`p${i}`, "200.00", LENDER, date)), data: { lastSync: "2026-12-20T12:00:00.000Z" }, accounts: [account("a", "1.00", { balanceDate: "2026-12-01", balanceAt: null })] });
  const { items, notChecked } = figures(records, OWNER, { now: NOW }).attention;
  assert.deepEqual(items.map((entry) => entry.kind), ["missed_payment", "stale_sync", "stale_account"]);
  assert.deepEqual(items[0].ids, ["p0", "p1", "p2"]);
  assert.deepEqual(copy(items[0]), copy(work(records).missed.value[0]));
  assert.deepEqual(notChecked, ["work trips and repayments", "the ledger by month", "late bills, budget and runway"]);
  const bare = figures(records, null, { now: NOW }).attention;
  assert.deepEqual([bare.items.some((entry) => entry.kind === "missed_payment"), bare.notChecked[0]], [false, "missed payments"]);
});
test("FIN-02 SUM-1 a payment due on a day its month lacks is due on the month's last day", () => {
  const late = set({ rows: ["2026-08-31", "2026-09-30", "2026-10-31"].map((date, i) => row(`p${i}`, "200.00", LENDER, date)) });
  assert.match(work(late, OWNER, new Date("2026-12-15T18:00:00Z")).missed.value[0].text, /the next was due around 2026-11-30\./);
});
