// FIN-02. Every name, amount and account here is made up. Run: node test_figures.js
"use strict";
const assert = require("node:assert/strict"), fs = require("node:fs"), path = require("node:path"), vm = require("node:vm"), { test } = require("node:test"), { spawnSync } = require("node:child_process");
const read = (name) => fs.readFileSync(path.join(__dirname, name), "utf8"), json = (name) => JSON.parse(read(name)), copy = (x) => JSON.parse(JSON.stringify(x));
const { figures } = require("./figures.js"), OWNER = json("owner.sample.json"), CASES = json("figures-cases.json"), OLDER = json("older-records.json"), NOW = new Date(CASES.now);
const W = OWNER.words, C = Object.fromEntries(Object.entries(W.categories).map(([k, l]) => [k, l[0]?.replace(/\*/g, "")])), ISSUER = W.cardIssuers.map((x) => x.words[0]), PAY = OWNER.profile.employerMatch;   // the sample's words, so no name is written here
const freeze = (x) => { if (x && typeof x === "object") Object.values(Object.freeze(x)).forEach(freeze); return x; };

// Doubts and attention items the older app did not have. Everything else has to be its own, in its order.
const ADDED = new Set("missing_settings failed_sync bad_sync no_balance other_currency future_balance excluded_account unread_loan ambiguous_payment card_credit undated_loan quiet_loan loan_rate retirement".split(" "));
const asOlder = (f) => copy({ accounts: f.accounts.value, loans: f.loans.value?.rows.map(({ name, balance }) => ({ name, balance })), netWorth: f.netWorth.value, spending: f.spending.value,
  month: f.month.value, attention: f.attention.items.filter((item) => !ADDED.has(item.kind)) });

const row = (id, amount, description, more = {}) => ({ id, accountId: "a", amount, date: "2026-12-28", description, counterparty: description, category: "uncategorized", status: "posted", ...more });
const account = (id, ledger, more = {}) => ({ id, name: id, institution: "Example Bank", type: "depository", subtype: "checking", currency: "USD", ledger, available: ledger, balanceDate: "2026-12-30", balanceAt: "2026-12-30T12:00:00.000Z", source: "feed", ...more });
const card = (id, ledger, more = {}) => account(id, ledger, { type: "credit", subtype: "credit_card", ...more });
const loan = (more = {}) => ({ id: "l", name: "Loan", lender: "Example Lender", apr: 0, startingBalance: 5000, balanceAsOf: "2026-12-01", monthlyPayment: 400, matchText: "example lender", ...more });
const set = ({ accounts = [account("a", "100.00")], rows = [row("old", "1.00", "Paper", { date: "2026-10-01" }), row("t", "5.00", "Grocery")], loans = [], settings = {}, data = {}, more = {} } = {}) => ({
  "finance-data": { accounts: Object.fromEntries(accounts.map((x) => [x.id, x])), transactions: Object.fromEntries(rows.map((x) => [x.id, x])),
    manualLoans: Object.fromEntries(loans.map((x, i) => [x.id ?? i, x])), lastSync: "2026-12-30T12:00:00.000Z", ...data }, "analysis-settings": settings, ...more });
const work = (records, owner = OWNER, now = NOW) => figures(records, owner, { now });
const without = (...keys) => { const o = copy(OWNER); for (const key of keys) { const parts = key.split("."), last = parts.pop(); delete parts.reduce((x, p) => x[p], o)[last]; } return o; };

test("SUM-1 the older code's answers on its own recorded file", () => assert.deepEqual(asOlder(work(OLDER)), CASES.olderRecords));
test("SUM-1 the older code's answers on random records", () => {
  assert.ok(CASES.cases.length >= 8);
  for (const { files, want } of CASES.cases) {
    const got = asOlder(work(freeze(files)));   // frozen, so a change to the records would throw. SUM-7
    assert.deepEqual(got, want);
    assert.deepEqual(Object.keys(got.spending.categories), Object.keys(want.spending.categories));
  }
});
test("SUM-1 figures a person can check", () => {
  const f = work(set({ accounts: [account("a", "2100.10"), account("b", "4000.50"), card("c", "-310.86")], loans: [loan()],
    rows: [row("old", "1.00", "Paper", { date: "2026-10-01" }), row("p", "400.00", "Example Lender"), row("b", "1.00", "x", { accountId: "b" }),
      row("g", "30.10", `${C.groceries} 0042`, { accountId: "c" }), row("r", "-10.05", `${C.groceries} refund`, { accountId: "c" }), row("h", "12.00", C.dining), row("w", "90.00", W.workTravel[0]), row("e", "-149.99", PAY), row("s", "-150.00", PAY)] }));
  assert.deepEqual([f.accounts.value.cash, f.accounts.value.cardDebt, f.loans.value.total, f.netWorth.value.netWorth], [6100.6, 310.86, 4600, 1189.74]);
  assert.deepEqual(copy(f.spending.value.categories), { groceries: 20.05, dining: 12, uncategorized: 1 });
  const { spending, income, reimbursable, reimbursementsReceived, debtPayments } = f.spending.value.totals;
  assert.deepEqual([spending, income, reimbursable, reimbursementsReceived, debtPayments], [33.05, 150, 90, 149.99, 400]);
  assert.equal(f.month.value.calculation.status, "match");
  assert.deepEqual([f.accounts, f.loans, f.netWorth, f.spending, f.month].map((x) => [x.complete, x.doubts]), Array(5).fill([true, []]));
});
test("SUM-1 a confirmed card payment counts only while both rows still fit", () => {
  const pair = (bank = {}, other = {}) => work(set({ accounts: [account("a", "1.00"), card(ISSUER[0], "-1.00")], rows: [row("o", "1.00", "Paper", { date: "2026-10-01" }),
    row("x", "50.00", `${ISSUER[0]} autopay`, bank), row("y", "-50.00", "Mobile payment", { accountId: ISSUER[0], ...other })],
    more: { "card-payment-decisions": { d: { checkingId: "x", cardId: "y", decision: "confirmed" } } } })).spending.value.totals.debtPayments;
  assert.equal(pair(), 50);
  for (const [bank, other] of [[{ amount: "50.01" }], [{ date: "2026-12-01" }, { date: "2026-12-30", amount: "-50.02" }], [{ description: `${ISSUER[1]} autopay`, counterparty: "" }], [{ provisional: true }], [{}, { description: "Payment refund", counterparty: "" }], [{}, { status: "pending" }]]) assert.equal(pair(bank, other), 0);
});
test("SUM-1 the two halves of a card payment lie at most 30 days apart", () => {
  const paid = (date) => work(set({ accounts: [account("a", "1.00"), card(ISSUER[0], "-1.00")], settings: { rollingDays: 365 }, rows: [row("x", "50.00", `${ISSUER[0]} pmt`, { date }), row("y", "-50.00", "Mobile payment", { accountId: ISSUER[0], date: "2026-12-30" })],
    more: { "card-payment-decisions": { d: { checkingId: "x", cardId: "y", decision: "confirmed" } } } })).spending.value.totals.debtPayments;
  assert.deepEqual([paid("2026-11-30"), paid("2026-11-29")], [50, 0]);
});
const OLD = row("old", "1.00", "Paper", { date: "2026-10-01" });
test("SUM-1 a bank's own charge pays no loan, even when it names the lender", () => {
  const owed = (text) => work(set({ loans: [loan()], rows: [OLD, row("p", "400.00", text)] })).loans.value.total;
  assert.equal(owed("Example Lender"), 4600);
  for (const charge of ["service fee", "monthly fee", "overdraft fee", "ATM fee", "annual fee", "late fee", "interest charge", "purchase"]) assert.equal(owed(`Example Lender ${charge}`), 5000, charge);
});
test("SUM-1 the day a balance is from does not count, and the last day of a period does", () => {
  const paidOn = (date) => work(set({ loans: [loan()], rows: [OLD, row("p", "400.00", "Example Lender", { date })] })).loans.value.total;
  assert.deepEqual([paidOn("2026-12-01"), paidOn("2026-12-02")], [5000, 4600]);
  const paychecks = (date) => work(set({ settings: { profile: { retirementAsOf: "2026-12-01", retirementBalance: 1000, retirementPerPaycheck: 50 } }, rows: [OLD, row("p", "-500.00", PAY, { date })] })).netWorth.value.retirement.paychecks;
  assert.deepEqual([paychecks("2026-12-01"), paychecks("2026-12-02")], [0, 1]);
  const guess = (date) => { const { totals, expectedReimbursements } = work(set({ rows: [OLD], data: { manualSpendingEstimate: { date, amount: 20 }, expectedReimbursements: { e: { date, amount: 5 } } } })).spending.value; return [totals.spending, expectedReimbursements]; };
  assert.deepEqual([guess("2026-12-30"), guess("2026-12-31")], [[20, 5], [0, 0]]);
});
test("SUM-1 rows after today count nowhere", () => {
  const f = work(set({ loans: [loan()], settings: { profile: { retirementAsOf: "2026-12-01", retirementBalance: 1000, retirementPerPaycheck: 50 } },
    rows: [OLD, row("t", "5.00", "Grocery"), row("u", "7.00", "Grocery", { date: "2026-12-31" }), row("p", "-500.00", PAY), row("q", "-500.00", PAY, { date: "2026-12-31" }), row("l", "400.00", "Example Lender", { date: "2026-12-31" })] }));
  assert.deepEqual([f.month.value.headline, f.spending.value.totals.spending, f.spending.value.totals.income, f.loans.value.total], [5, 5, 500, 5000]);
  assert.deepEqual([f.month.value.components.total, f.month.value.records.purchaseIds, f.month.value.calculation.status], [5, ["t"], "match"]);
  assert.deepEqual([f.netWorth.value.retirement.paychecks, f.netWorth.value.netWorth], [1, 100 + 1050 - 5000]);
});
test("SUM-1 the day is the day where it runs", () => {
  const code = `process.env.TZ = process.argv[1]; const { figures } = require("./figures.js"), owner = require("./owner.sample.json"), t = { x: { id: "x", accountId: "a", amount: "1", date: "2026-10-01", description: "x", status: "posted" } };
    console.log(JSON.stringify(process.argv.slice(2).map((now) => { const f = figures({ "finance-data": { accounts: {}, transactions: t } }, owner, { now: new Date(now) }); return [f.today, f.spending.value.range.end, f.month.value.range.start, f.month.value.range.today]; })))`;
  const run = (...args) => { const ran = spawnSync(process.execPath, ["-e", code, ...args], { cwd: __dirname, encoding: "utf8" }); assert.equal(ran.status, 0, ran.stderr); return JSON.parse(ran.stdout); };
  assert.deepEqual(run("America/Winnipeg", "2026-12-31T03:00:00Z", "2026-12-01T03:00:00Z"), [["2026-12-30", "2026-12-30", "2026-12-01", "2026-12-30"], ["2026-11-30", "2026-11-30", "2026-11-01", "2026-11-30"]]);
  assert.deepEqual(run("Asia/Tokyo", "2026-12-30T18:00:00Z", "2026-11-30T18:00:00Z"), [["2026-12-31", "2026-12-31", "2026-12-01", "2026-12-31"], ["2026-12-01", "2026-12-01", "2026-12-01", "2026-12-01"]]);
});
test("SUM-1 which rows pay which loan", () => {
  const total = (loans, rows, settings) => work(set({ accounts: [account("a", "1.00"), account("b", "1.00")], loans, rows: [OLD, ...rows], settings })).loans.value.rows.map((x) => x.balance);
  const pay = (more) => row("p", "400.00", "Example Lender", more);
  assert.deepEqual(total([loan()], [pay()]), [4600]);
  assert.deepEqual(total([loan()], [pay(), row("q", "-400.00", "x", { accountId: "b" })], { transferPairs: [{ outId: "p", inId: "q", decision: "confirmed" }] }), [5000]);   // money between own accounts
  assert.deepEqual([total([loan({ accountId: "b" })], [pay()]), total([loan({ accountId: "b" })], [pay({ accountId: "b" })])], [[5000], [4600]]);
  const two = [loan({ name: "A", dueDay: 10 }), loan({ id: "m", name: "B", dueDay: 20 })];
  for (const [day, want] of [["06", [5000, 5000]], ["07", [4600, 5000]], ["13", [4600, 5000]], ["14", [5000, 5000]], ["16", [5000, 5000]], ["17", [5000, 4600]], ["23", [5000, 4600]]]) assert.deepEqual(total(two, [pay({ date: `2026-12-${day}` })]), want, day);
  const named = work(set({ loans: [loan({ matchText: "", lender: W.loanNames[0] })], rows: [OLD, row("p", "400.00", `${W.loanNames[0]} pmt`)] }));
  assert.deepEqual([named.loans.value.total, named.spending.value.totals.debtPayments], [4600, 400]);
});
test("SUM-1 deposits from any listed employer are pay, on a card as well", () => {
  const rows = [OLD, row("p", "-20.00", "Garden Centre"), row("c", "-30.00", "Garden Centre", { accountId: "c" })], accounts = [account("a", "1.00"), card("c", "-1.00")];
  const income = (profile) => work(set({ accounts, rows, settings: { profile } })).spending.value.totals.income;
  assert.deepEqual([income({ pastEmployers: ["garden centre"] }), income({})], [50, 20]);
});
test("SUM-1 a merchant's category is learned from the owner's own choices", () => {
  const rows = [OLD, ...["a1", "a2", "a3", "b1", "b2"].map((id, i) => row(id, "1.00", i < 3 ? `Paper Shop ${100 + i}` : "Other Place"))];
  const f = work(set({ rows, settings: { expenseCategoryOverrides: { a1: "shopping", b1: "travel", b2: "dining" } } }));
  assert.deepEqual({ ...f.spending.value.categories }, { shopping: 3, travel: 1, dining: 1 });
  const even = work(set({ rows: [...rows, row("b3", "1.00", "Other Place")], settings: { expenseCategoryOverrides: { b1: "travel", b2: "dining" } } }));
  assert.equal(even.transactions.find((t) => t.id === "b3").category, "uncategorized");   // as many for one as for the other
});

test("SUM-2 the private file stays out of Git, and the records come before it", () => {
  if (fs.existsSync(path.join(__dirname, "../../.gitignore"))) assert.match(read("../../.gitignore"), /^\/apps\/finance\/owner\.json$/m);   // verify.py copies the folders only
  const f = work(set({ settings: { profile: { employerMatch: "paper mill", reimbursementBelow: 10, autoWorkTravel: false } },
    rows: [row("p", "-20.00", "Paper Mill"), row("q", "-20.00", PAY), row("h", "9.00", "Hotel")] }));
  assert.deepEqual([f.spending.value.totals.income, f.spending.value.totals.reimbursable, f.spending.value.totals.spending], [40, 0, 9]);   // the records' own setting comes first
});

test("SUM-3 each setting that is missing is named, and the figure is not known", () => {
  const names = ["profile.employerMatch", "profile.reimbursementBelow", "profile.autoWorkTravel", ...Object.keys(OWNER.words).filter((k) => k !== "categories").map((k) => `words.${k}`), ...Object.keys(OWNER.words.categories).map((k) => `words.categories.${k}`)];
  assert.equal(names.length, 32);
  for (const name of names) {
    const f = work(set({ loans: [loan()] }), without(name));
    assert.deepEqual(f.missing, [name]);
    for (const part of [f.spending, f.month]) assert.deepEqual([part.value, part.shown, part.unknown, part.complete], [null, "Not known", [name], false]);
    assert.equal(f.accounts.value.cash, 100);
    assert.equal(f.netWorth.value === null, ["words.cardNames", "words.loanNames"].includes(name), name);
    assert.equal(f.loans.value === null, ["words.cardNames", "words.loanNames"].includes(name), name);
    assert.ok(f.attention.items.some((item) => item.kind === "missing_settings"));
  }
  const none = work(set({ settings: { profile: { retirementAsOf: "2026-01-01", retirementBalance: 5, retirementPerPaycheck: 1 } } }), null);
  assert.equal(none.missing.length, 31);   // no employer, so no threshold is asked for yet
  assert.deepEqual([none.accounts.value.cash, none.netWorth.value, none.spending.value], [100, null, null]);
  assert.equal(work(set(), { ...OWNER, profile: { employerMatch: "", autoWorkTravel: false } }).missing.length, 0);
  assert.match(work(set({ accounts: [card("c", "-1.00")] }), without("words.monthlyCards")).accounts.doubts.join(), /once a month is not known/);
});
test("SUM-3 a setting of the wrong kind is refused, and its value is not repeated", () => {
  for (const [key, value, says] of [["profile", { ...OWNER.profile, reimbursementBelow: "secretly" }, /profile\.reimbursementBelow has to be a number/], ["profile", { ...OWNER.profile, reimbursementBelow: -1 }, /number/], ["profile", { ...OWNER.profile, autoWorkTravel: "secretly" }, /boolean/],
    ["profile", [], /profile/], ["words", [], /words/], ...[["needs", "secretly"], ["needs", ["x"]], ["needs", ["*"]], ["needs", ["a*secretly"]], ["needs", [5]], ["needs", ["secretly".repeat(20)]], ["needs", Array(501).fill("secretly")], ["monthlyCards", ["secretly"]], ["monthlyCards", [[]]], ["cardIssuers", ["secretly"]], ["cardIssuers", [{ name: "secretly" }]], ["categories", []]]
      .map(([k, v]) => ["words", { ...OWNER.words, [k]: v }, new RegExp(`words\\.${k}`)])]) {
    assert.throws(() => work(set(), { ...OWNER, [key]: value }), (e) => e instanceof TypeError && says.test(e.message) && !e.message.includes("secretly"), JSON.stringify(value));
  }
  const words = (more) => ({ ...OWNER, words: { ...OWNER.words, ...more } }), profile = (more) => ({ ...OWNER, profile: { ...OWNER.profile, ...more } });
  for (const text of ["e", "er", "ent", "pay", "Trans", "the", " - "]) for (const more of [{ employerMatch: text }, { pastEmployers: ["garden centre", text] }]) assert.throws(() => work(set(), profile(more)), /too short or too general/, text);
  assert.throws(() => work(set({ settings: { profile: { employerMatch: "e" } } })), /too general/);   // also when the records carry it
  assert.throws(() => work(set(), profile({ pastEmployers: "garden centre" })), /has to be a list/);
  for (const text of ["*er*", "ab", "--- -", "*abc", "*ansf*", "*ment", "depo*", "payment", "card", "*edit*"]) for (const more of [{ transfers: [text] }, { monthlyCards: [["orchid", text.replace(/\*/g, "")]] }]) {
    if (more.transfers || text.length < 5) assert.throws(() => work(set(), words(more)), /at least 4|everyday/, text);
  }
  for (const [owner, name] of [[{ ...OWNER, word: {} }, "word"], [profile({ employer: "x" }), "employer"], [words({ need: [] }), "need"], [words({ categories: { ...OWNER.words.categories, dinning: [] } }), "dinning"], [words({ cardIssuers: [{ name: "x", words: [], word: [] }] }), "word"]])
    assert.throws(() => work(set(), owner), (e) => e.message.includes("does not know") && e.message.endsWith(`: ${name}.`), name);
  assert.throws(() => figures(set(), OWNER), /time/);
  for (const key of ["accounts", "transactions"]) for (const bad of [null, 5, "x", []]) { const r = set(); r["finance-data"][key].z = bad; assert.throws(() => work(r), /an account or a transaction that cannot be read/); }
  for (const bad of [null, {}, { "finance-data": [] }, { "finance-data": { accounts: {} } }]) assert.throws(() => work(bad), /not the finance records/);
});

test("SUM-4 every kind of missing or old data is a doubt", () => {
  const says = (part, records, pattern, now) => { const got = work(records, OWNER, now)[part]; assert.equal(got.complete, false, String(pattern)); assert.match(got.doubts.join("\n"), pattern); };
  for (const [more, pattern] of [[{ balanceDate: "2026-12-26", balanceAt: null }, /4 days old/], [{ balanceDate: null, balanceAt: null }, /no balance date/], [{ syncMissing: true }, /not returned by the latest sync/], [{ ledger: null, available: null }, /counted as 0/],
    [{ ledger: null }, /available amount/], [{ ledger: "n/a", available: "50.00" }, /cannot be read and is counted as 0/], [{ currency: undefined }, /does not say its currency/], [{ currency: "" }, /does not say its currency/], [{ currency: "EUR" }, /not in dollars/], [{ balanceDate: "2027-01-01", balanceAt: null }, /in the future/], [{ type: "other", subtype: "other" }, /neither cash/]])
    for (const part of ["accounts", "netWorth"]) says(part, set({ accounts: [account("a", "1.00", more), account("b", "1.00")] }), pattern);
  assert.equal(work(set({ accounts: [account("a", "1.00", { balanceDate: "2026-12-31", balanceAt: null })] })).accounts.complete, true);   // a day ahead can be the bank's own day
  assert.equal(work(set({ accounts: [account("a", "1.00", { balanceDate: "2026-12-27", balanceAt: null })] })).accounts.complete, true);   // three days, on the limit
  for (const [data, pattern] of [[{ lastSync: null }, /never synced/], [{ lastSync: "2026-12-28T17:00:00.000Z" }, /2 days ago/], [{ lastSync: "2027-02-01T00:00:00.000Z" }, /cannot be right/], [{ lastSync: "soon" }, /cannot be right/], [{ lastSyncAttempt: { status: "failed" } }, /update failed/],
    [{ providerErrors: [{ code: "act.slow" }] }, /act\.slow/], [{ unsupportedAccounts: { x: { id: "x" } } }, /1 account\(s\) need a type/]])
    for (const part of ["accounts", "netWorth", "spending", "month"]) says(part, set({ data }), pattern);
  const old = row("old", "1.00", "Paper", { date: "2026-10-01" });
  for (const [rows, pattern] of [[[old, row("t", "5.00", "x", { status: "pending" })], /1 pending/], [[old, row("t", "5.00", "x", { provisional: true })], /counted twice/], [[old, row("t", null, "x")], /no amount/], [[old, row("t", "5.00", "x", { accountId: "gone" })], /not here/],
    [[old, row("t", "5.00", "x", { status: "held" })], /neither pending nor posted/], [[old, row("t", "5.00", "x", { date: "2026-02-31" })], /no real date/], [[row("t", "5.00", "x")], /records start on 2026-12-28/]])
    for (const part of ["spending", "month"]) says(part, set({ rows }), pattern);
  says("spending", set({ accounts: [account("a", "1.00"), account("Quiet", "1.00")] }), /Quiet has no transactions/);
  says("spending", set({ accounts: [account("a", "1.00"), card("c", "-1.00")], rows: [old, row("t", "-5.00", "Adjustment", { accountId: "c" })] }), /\$5\.00 are unclassified/);
  says("spending", set({ data: { manualSpendingEstimate: { date: "2026-12-29", amount: 20 } } }), /own estimate of \$20\.00/);
  says("spending", set({ settings: { rules: Array(251).fill({ match: "zz", classification: "ignore" }) } }), /more rules/);
  for (const part of ["accounts", "spending", "month"]) says(part, set({ accounts: [account("a", "1.00"), card("c", "-1.00", { institution: W.monthlyCards[0].join(" (").toUpperCase() })] }), /once a month/);
  for (const [loans, pattern] of [[[loan({ balanceAsOf: "" })], /no date for its balance/], [[loan({ balanceAsOf: "2027-01-05" })], /dated in the future/], [[loan({ balanceAsOf: "2026-11-14" })], /46 days/], [[loan({ name: "" })], /1 loan\(s\) could not be read/], [[loan(), loan({ id: "m", name: "Second" })], /more than one loan/]])
    for (const part of ["loans", "netWorth"]) says(part, set({ loans, rows: [old, ...(loans.length > 1 ? [row("p", "7.00", "Example Lender")] : [])] }), pattern);
  for (const [more, pattern] of [[{ apr: undefined }, /no interest rate/], [{ apr: "abc" }, /no interest rate/], [{ apr: -1 }, /no interest rate/], [{ apr: 101 }, /no interest rate/]]) says("netWorth", set({ loans: [loan(more)] }), pattern);
  const aside = (more) => set({ settings: { profile: { retirementAsOf: "2026-12-01", retirementBalance: 1000, retirementPerPaycheck: 50, ...more } } });
  assert.equal(work(aside()).netWorth.complete, true);
  assert.equal(work(aside({ retirementAsOf: "2026-09-21" })).netWorth.complete, true);   // 100 days, on the limit
  for (const [more, pattern] of [[{ retirementAsOf: "2026-09-20" }, /101 days old/], [{ retirementAsOf: "2027-01-01" }, /in the future/], [{ retirementAsOf: "" }, /no real date and is not counted/], [{ retirementAsOf: "spring" }, /not counted/], [{ retirementAsOf: "2026-02-31" }, /does not exist/],
    [{ retirementBalance: "abc" }, /counted as 0/], [{ retirementBalance: null }, /counted as 0/], [{ retirementPerPaycheck: null }, /no amount per paycheck/]]) says("netWorth", aside(more), pattern);
  const closed = set({ accounts: [account("Card", "1.00"), account("Card 2", "1.00", { balanceDate: "2026-01-01", balanceAt: null })] });
  says("accounts", closed, /Card 2 balance is/);
  closed["finance-data"].accounts.Card.closed = closed["finance-data"].accounts["Card 2"].closed = true;
  assert.deepEqual(work(closed).accounts.doubts, []);   // a closed account keeps its last balance for good
});
test("SUM-4 a loan whose balance cannot be read is not zero", () => {
  for (const startingBalance of [undefined, null, "", "abc", -5]) {
    const f = work(set({ loans: [loan({ startingBalance }), loan({ id: "m", name: "Second", matchText: "" })] }));
    for (const part of [f.loans, f.netWorth]) assert.deepEqual([part.value, part.unknown, part.complete], [null, ["Loan has no balance that can be read."], false]);
    assert.ok(f.attention.items.some((item) => /no balance that can be read/.test(item.text)));
  }
  assert.deepEqual([work(set({ loans: [loan({ startingBalance: 0 })] })).loans].map((x) => [x.value.total, x.complete]), [[0, true]]);
});
test("SUM-4 rows that stopped are a doubt, a quiet account is not", () => {
  const day = (back) => new Date(Date.UTC(2026, 11, 30 - back)).toISOString().slice(0, 10), rows = (accountId, ...backs) => backs.map((back) => row(`${accountId}${back}`, "1.00", "x", { accountId, date: day(back) }));
  const doubts = (list, part = "month", more = {}) => work(set({ accounts: [account("a", "1.00"), account("b", "1.00", more)], rows: list }))[part].doubts.join("\n"), alive = rows("a", 1, 90);
  assert.match(doubts(rows("a", 28, 29, 60)), /newest transaction of all is from 2026-12-02/);   // stops on the 2nd
  assert.match(doubts(rows("a", 40, 60)), /No posted transaction is in this period/);
  assert.match(doubts([row("a1", "1.00", "x", { status: "pending" }), ...rows("a", 40)]), /No posted transaction/);
  assert.match(doubts(rows("a", 40, 60), "spending"), /No posted transaction/);
  assert.deepEqual([doubts([...rows("a", 7, 90), ...rows("b", 7)]), /newest/.test(doubts([...rows("a", 8, 90), ...rows("b", 8)]))], ["", true]);
  for (const [backs, late] of [[[2, 32, 62, 92], false], [[31, 61, 91, 121], true], [[30, 60, 90, 120], false], [[8, 9, 10, 11], true], [[7, 8, 9, 10], false], [[95], false], [[96], true], [[20, 21, 300], false], [[30, 31, 32, 33, 300], true]])
    assert.equal(/b has had no transaction since/.test(doubts([...alive, ...rows("b", ...backs)])), late, String(backs));
  assert.equal(doubts([...alive, ...rows("b", 96)], "month", { closed: true }), "");
  assert.match(doubts([...alive, ...rows("b", 1), row("f", "1.00", "x", { date: "2026-12-31" })]), /1 transaction\(s\) are dated in the future/);
});
test("SUM-4 nothing at all is not zero", () => {
  const f = work(set({ accounts: [], rows: [] }));
  for (const part of [f.accounts, f.netWorth, f.spending, f.month]) assert.deepEqual([part.value, part.shown, part.complete], [null, "Not known", false]);
});

test("SUM-5 a long column of cents adds up exactly", () => {
  let seed = 11, cents = 0; const rows = [row("old", "0.01", "x", { date: "2026-10-01" })];
  for (let i = 0; i < 20000; i += 1) { seed = (seed * 48271) % 2147483647; const n = 1 + (seed % 99999); cents += n; rows.push(row(`t${i}`, (n / 100).toFixed(2), C.groceries)); }
  const started = Date.now(), f = work(set({ rows }));
  assert.equal(Math.round(f.spending.value.totals.spending * 100), cents);
  assert.equal(f.spending.value.categories.groceries, cents / 100);
  assert.ok(Date.now() - started < 10000);
  // The one place where the older arithmetic can be a cent off: 16,425.00 at 6.5 percent for 27 days is 78.975 exactly.
  const l = work(set({ loans: [loan({ apr: 6.5, startingBalance: 16425, balanceAsOf: "2026-12-01" })], rows: [row("p", "100.00", "Example Lender", { date: "2026-12-28" })] }));
  assert.equal(l.loans.value.total, 16403.97);   // 16,403.98 if the half cent of interest were rounded up
});

test("SUM-6 hostile text is quick, and a word is never a pattern", () => {
  const code = `const { figures } = require("./figures.js"), owner = require("./owner.sample.json"), n = 200000, fill = (s) => s.repeat(Math.ceil(n / s.length)).slice(0, n), own = "deposit from " + owner.words.ownAccounts[0] + " ", bank = owner.words.banks[0], card = owner.words.monthlyCards[0];
    const shapes = ["1", " ", "\\t \\n", "a ", "-", "x*", "loan ", "loan  pmt", own + "x", bank + " ", bank, card[0] + " ", card[1], "pymt", "card payment", owner.words.categories.shopping[0].slice(1, -2), "$,", "\\u0130"].map(fill).concat(own + fill("x*"), fill("1") + "a", bank + fill(" ") + "paymen");
    for (const text of shapes) { const at = Date.now(), acc = { id: "c", name: text, institution: text, type: "credit", subtype: "credit_card", ledger: text, balanceDate: text };
      const t = (id, accountId, amount) => ({ id, accountId, amount, date: "2026-12-20", description: text, counterparty: text, category: text, status: "posted" });
      figures({ "finance-data": { accounts: { c: acc, b: { id: "b", type: "depository", subtype: "checking", ledger: "1" } }, transactions: { x: t("x", "b", "5"), y: t("y", "c", "-5"), z: t("z", "c", text) }, manualLoans: { l: { id: "l", name: text, lender: text, matchText: text, startingBalance: 5, balanceAsOf: "2026-12-01" } } },
        "analysis-settings": { rules: [{ match: text, classification: "ignore" }] }, "card-payment-decisions": { d: { checkingId: "x", cardId: "y", decision: "confirmed" } } }, owner, { now: new Date("2026-12-30T18:00:00Z") });
      if (Date.now() - at > 10000) { console.error(JSON.stringify(text.slice(0, 40)), Date.now() - at); process.exit(1); } }`;
  const ran = spawnSync(process.execPath, ["-e", code], { cwd: __dirname, timeout: 45000, encoding: "utf8" });
  assert.equal(ran.status, 0, ran.stderr || "It never finished");
  const owner = copy(OWNER); owner.words.categories.dining = ["(ab+)+c", "c++ cafe+"];
  const got = work(set({ rows: ["abbbc", "anything", "(AB+)+C 12", "C++ CAFE+"].map((name, i) => row(`t${i}`, "1.00", name)) }), owner);
  assert.equal(got.spending.value.categories.dining, 2);
});
test("SUM-6 a merchant may be called constructor", () => {
  const names = ["constructor", "__proto__", "toString"], records = set({ rows: names.map((name) => row(name, "1.00", name)), settings: { expenseCategories: [{ id: "constructor", label: "Builders" }], expenseCategoryOverrides: { toString: "constructor" } } });
  assert.deepEqual({ ...work(records).spending.value.categories }, { uncategorized: 2, constructor: 1 });
});

test("SUM-7 it loads in a page and reaches nothing", () => {
  const page = vm.createContext({}, { codeGeneration: { strings: false } });
  vm.runInContext(read("figures.js"), page);
  assert.deepEqual(copy(vm.runInContext("(r,o,t)=>FinanceFigures.figures(JSON.parse(r),JSON.parse(o),{now:new Date(t)})", page)(JSON.stringify(OLDER), JSON.stringify(OWNER), +NOW)), copy(work(OLDER)));
  assert.doesNotMatch(read("figures.js"), /new Date\(\)|Date\.now|require\(|fetch|XMLHttp|import\(|process\.|localStorage/);
});
test("FINVIEW-1 last month, by the same rules", () => {
  const rows = [OLD, row("n", "10.00", "Grocery", { date: "2026-11-01" }), row("m", "20.50", C.dining, { date: "2026-11-30" }), row("d", "5.00", "Grocery", { date: "2026-12-01" }), row("p", "400.00", "Example Lender pmt", { date: "2026-11-15" })];
  const f = work(set({ rows, loans: [loan({ balanceAsOf: "2026-11-01", balanceDate: "" })] })), last = f.lastMonth;
  assert.deepEqual([last.value.headline, copy(last.value.categories), last.value.range.start, last.value.range.end, last.value.calculation.status], [30.5, { groceries: 10, dining: 20.5 }, "2026-11-01", "2026-11-30", "match"]);
  assert.deepEqual([f.month.value.headline, last.doubts], [5, []]);
  assert.match(work(set({ rows: [OLD, row("d", "5.00", "Grocery")] })).lastMonth.doubts.join(), /No posted transaction is in this period/);
  assert.match(work(set({ rows, data: { lastSync: "2026-11-30T12:00:00.000Z" } })).lastMonth.doubts.join(), /before this month was over/);
  assert.doesNotMatch(work(set({ rows, data: { lastSync: "2026-12-01T12:00:00.000Z" } })).lastMonth.doubts.join(), /before this month was over/);
  assert.match(work(set({ rows: [...rows, row("f", "1.00", "x", { date: "2027-01-02" })] })).lastMonth.doubts.join(), /1 transaction\(s\) are dated in the future/);
  const start = figures(set({ rows: [OLD, row("y", "7.00", "Grocery", { date: "2025-12-31" })] }), OWNER, { now: new Date(2026, 0, 31, 23) }).lastMonth.value;
  assert.deepEqual([start.range.start, start.range.end, start.headline], ["2025-12-01", "2025-12-31", 7]);
});
test("FINVIEW-3 a card with a credit is still counted as owed, and says so", () => {
  const f = work(set({ accounts: [account("a", "100.00"), card("Blue", "12.50")] }));
  assert.deepEqual([f.accounts.value.cardDebt, f.netWorth.value.netWorth], [12.5, 87.5]);
  for (const part of [f.accounts, f.netWorth]) { assert.equal(part.complete, false); assert.match(part.doubts.join(), /Blue was paid too much: its balance of \$12\.50 is a credit, but it is counted as owed/); }
  for (const ledger of [null, undefined, "", " ", "n/a"]) {   // the room left on the card is not a credit
    const { doubts } = work(set({ accounts: [account("a", "100.00"), card("Blue", ledger, { available: "900.00" })] })).accounts;
    assert.doesNotMatch(doubts.join(), /paid too much/); assert.match(doubts.join(), ledger === "n/a" ? /cannot be read/ : /available amount is used/);
  }
  for (const ledger of ["-12.50", "0", "0.00"]) assert.doesNotMatch(work(set({ accounts: [account("a", "100.00"), card("Blue", ledger)] })).accounts.doubts.join(), /paid too much/);
});
test("FINVIEW-3 the last update counts on the day where it runs", () => {
  const code = `process.env.TZ = "America/Winnipeg"; const { figures } = require("./figures.js"), row = (id, date) => ({ id, accountId: "a", amount: "1.00", date, description: "x", status: "posted" });
    console.log(JSON.stringify(process.argv.slice(1).map((lastSync) => figures({ "finance-data": { accounts: { a: { id: "a", name: "a", type: "depository", ledger: "1", currency: "USD" } }, transactions: { o: row("o", "2026-10-01"), n: row("n", "2026-11-30") }, lastSync } }, require("./owner.sample.json"), { now: new Date("2026-12-02T18:00:00Z") }).lastMonth.doubts.some((text) => /before this month was over/.test(text)))))`;
  const ran = spawnSync(process.execPath, ["-e", code, "2026-12-01T03:00:00.000Z", "2026-12-01T07:00:00.000Z"], { cwd: __dirname, encoding: "utf8" });
  assert.equal(ran.stdout.trim(), "[true,false]", ran.stderr);   // 9 pm on 30 November, 1 am on 1 December
});
test("FINVIEW-1 the list of transactions, with and without the owner's words", () => {
  const records = set({ rows: [row("x", "12.00", "GROCERY 12", { counterparty: "" }), row("y", "-5.00", PAY), row("z", null, "Odd", { accountId: "gone", status: "pending" })], more: { "transaction-overrides": { x: { counterparty: "Corner shop", note: "mine" } } } });
  const by = (f) => Object.fromEntries(f.transactions.map((t) => [t.id, t])), known = by(work(records)), bare = by(work(records, null));
  assert.deepEqual([known.x.text, known.x.detail, known.x.kind, known.x.category, known.x.note, known.x.account], ["Corner shop", "GROCERY 12", "expense", "groceries", "mine", "a"]);
  assert.deepEqual([known.y.kind, known.y.category, known.z.amount, known.z.account, known.z.status], ["reimbursement_received", null, null, "", "pending"]);
  assert.deepEqual([bare.x.text, bare.x.amount, bare.x.kind, bare.x.category], ["Corner shop", 12, null, null]);
});
test("SUM-8 the attention list says what it leaves out", () => {
  const { attention } = work(set());   // test_plan.js has the missed payments, which it now holds
  assert.deepEqual([attention.items, attention.notChecked], [[], ["work trips and repayments", "the ledger by month", "late bills, budget and runway"]]);
});

test("texts that were asked for before are kept until they are forgotten, and give the same", () => {
  const { forget, normalizeText, merchantKey } = require("./figures.js").parts, ask = () => [normalizeText("  Paper   SHOP "), normalizeText(null), normalizeText(12), merchantKey({ description: "POS Paper Shop 0042" }), merchantKey({})];
  const first = ask(); assert.deepEqual(first, ["paper shop", "", "12", "paper shop", ""]); assert.deepEqual(ask(), first); forget(); assert.deepEqual(ask(), first);
});

const sumOf = (f) => Math.round(f.transactions.filter((x) => x.kind === "expense" && x.status === "posted").reduce((sum, x) => sum + x.amount * 100, 0)) / 100;
test("TRAVEL-1 asks about 5,000 rows without cleaning 5,000 marks for each of them", () => {
  const rows = Array.from({ length: 5000 }, (_, i) => row(`t${i}`, "1.00", i % 2 ? "Harbour Hotel" : "Paper shop")), overrides = Object.fromEntries(rows.map((r) => [`old-${r.id}`, "expense"]));
  const started = Date.now(), f = work(set({ rows, settings: { profile: { autoWorkTravel: true }, overrides } }));
  assert.equal(f.travel.rows, 2500); assert.ok(Date.now() - started < 10000);
});
test("TRAVEL-1 and TRAVEL-2 what the travel rule leaves out, and what it counts once it is off", () => {
  const rows = [row("h", "90.00", "Hotel"), row("air", "210.50", "Some Airlines", { date: "2026-11-02" }), row("mine", "40.00", "Hotel", { date: "2026-12-20" }), row("w", "30.00", "Hotel", { date: "2026-12-21" }),
    row("back", "-15.00", "Hotel"), row("pend", "7.00", "Hotel", { status: "pending" }), row("s", "9.00", "Paper shop"), row("fund", "50.00", "Online transfer Hotel fund"), row("card", "-8.00", "Hotel refund", { accountId: "k" }), row("credit", "-6.00", "Hotel", { accountId: "k" })], accounts = [account("a", "100.00"), card("k", "-10.00")];
  const ask = (on) => work(set({ rows, accounts, settings: { profile: { autoWorkTravel: on }, overrides: { mine: "expense", w: "reimbursable" } } })), before = ask(true), after = ask(false);
  const what = { rows: 2, refunds: 1, total: 292.5, stray: 2, strayTotal: 21 };
  assert.deepEqual(before.travel, { on: true, ...what }); assert.deepEqual(after.travel, { on: false, ...what });
  assert.deepEqual(["fund", "back", "card", "credit"].map((id) => after.transactions.find((x) => x.id === id).kind), ["transfer", "income", "expense", "unresolved_credit"]);
  assert.equal(sumOf(after) - sumOf(before), 292.5);
  const kind = (f, id) => f.transactions.find((x) => x.id === id).kind;
  assert.deepEqual(["h", "air", "mine", "w", "s"].map((id) => kind(before, id)), ["reimbursable", "reimbursable", "expense", "reimbursable", "expense"]);
  assert.deepEqual(["h", "air", "mine", "w", "s"].map((id) => kind(after, id)), ["expense", "expense", "expense", "reimbursable", "expense"]);
  assert.equal(after.lastMonth.value.headline - before.lastMonth.value.headline, 210.5); assert.deepEqual(after.accounts, before.accounts); assert.deepEqual(after.netWorth, before.netWorth);
  assert.equal(work(set({ rows }), without("profile.autoWorkTravel")).travel, null);
});

test("SPEED-1 held records give the same figures, are read once and are not changed", () => {
  const { parts } = require("./figures.js"), { plan } = require("./plan.js"), records = set(), owner = copy(OWNER), now = new Date(NOW);
  const alone = [figures(records, owner, { now }), plan(records, owner, { now })];
  freeze(records); freeze(owner);
  parts.hold(records, owner, { now });
  const before = parts.reads(), held = [figures(records, owner, { now }), plan(records, owner, { now })];
  assert.equal(parts.reads(), before); assert.deepEqual(held, alone);
  assert.equal(plan(records, owner, { now }), held[1]);
  figures(records, owner, { now: new Date(NOW) }); assert.equal(parts.reads(), before + 1);
});
