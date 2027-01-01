// FIN-17. The day the cash runs out, what moved it since a week ago, and whether it can be trusted. plan.js works out the
// day itself. figures.js and plan.js have to be loaded before this file. What is noticed is in PLAN.md.
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory(require("./figures.js"), require("./plan.js"));
  else root.FinanceEndDay = factory(root.FinanceFigures, root.FinancePlan);
}(typeof globalThis === "object" ? globalThis : this, (figuresModule, planModule) => {
  "use strict";
  const { prepare, RECORDS_OLD_DAYS, isRecord, isRealDay, isAmount, toNumber, roundCents, sumCents, moneyText, accountBalance, normalizeText, transactionText, shiftIsoDate, daysBetween } = figuresModule.parts;
  const { projectRunway, commitmentDueDates, commitmentMatches, EARLY_DAYS, RUNWAY_HORIZON_DAYS } = planModule.parts;
  const CHECKED_DAYS = 31, PAID_DAYS = 35, PAID_SHARE = 0.5;
  const BALANCE_DAYS = 3;     // a bank's balance older than this is not today's
  const TIMING_DAYS = 7;      // a payment that came early or late is a reason not to trust the date from so many days on
  const SEEN_BACK = 45, UNEXPLAINED = 25;
  const LAG_DAYS = 3;         // a row can reach Atlas so many days after its date
  const MONTHLY_DAYS = 35;    // a card known to report once a month
  const WARNINGS = ["charged_after_cancel", "payment_not_seen", "card_gap"];   // of the runway, as things that could make it wrong
  const blank = (value) => value === undefined || value === null || String(value).trim() === "";
  const active = (items) => items.filter((item) => item.decision !== "cancelled");

  // The settings as they stood before the changes, which come the newest first as [place, [] or [value]].
  function takenBack(settings, edits) {
    const out = JSON.parse(JSON.stringify(settings || {}));
    for (const [path, value] of edits) {
      let node = out;
      for (const step of path.slice(0, -1)) {
        if (!isRecord(node[step]) && !Array.isArray(node[step])) Object.defineProperty(node, step, { value: {}, enumerable: true, configurable: true, writable: true });
        node = node[step];
      }
      const last = path[path.length - 1];
      if (value.length) Object.defineProperty(node, last, { value: value[0], enumerable: true, configurable: true, writable: true });
      else delete node[last];
    }
    return out;
  }

  /**
   * The runway takes every payment due up to a day as paid and every later one as still to come. Where the records show
   * otherwise, the cash on that day is off by it. Gives the sum still to leave, less what left early, and for each item its last one.
   * An item that was never seen, or that comes every few months without a next date, cannot be judged.
   */
  function outOfStep(items, charged, from, day) {
    const dues = [], known = new Set();
    const judged = items.filter((item) => normalizeText(item.match) && (item.everyMonths < 2 || item.nextDate));
    for (const item of judged) {
      const due = commitmentDueDates(item, from, daysBetween(from, day) + 400);
      for (let i = 0; i < due.length && shiftIsoDate(due[i], -EARLY_DAYS) <= day; i++) dues.push({ item, due: due[i], start: shiftIsoDate(due[i], -EARLY_DAYS), end: due[i + 1] ? shiftIsoDate(due[i + 1], -EARLY_DAYS) : "9999", paid: 0 });
    }
    // A row pays for one item only: one not paid yet, then one of its amount, then the nearest day.
    for (const row of charged.filter((entry) => entry.date <= day && entry.amount > 0).sort((a, b) => a.date.localeCompare(b.date))) {
      const fits = judged.filter((item) => commitmentMatches(item, normalizeText(item.match), row.amount, row.text));
      for (const item of fits) known.add(item.id);
      const rank = (entry) => [entry.paid ? 1 : 0, Math.abs(row.amount - entry.item.amount) > entry.item.amount * 0.03 ? 1 : 0, Math.abs(daysBetween(row.date, entry.due))];
      const best = dues.filter((entry) => fits.includes(entry.item) && row.date >= entry.start && row.date < entry.end)
        .sort((a, b) => { const x = rank(a), y = rank(b); return x[0] - y[0] || x[1] - y[1] || x[2] - y[2]; })[0];
      if (best) { best.paid += row.amount; best.seen = row.date; }
    }
    const found = [];
    for (const item of judged.filter((entry) => known.has(entry.id))) {
      let net = 0, last = null;
      for (const entry of dues.filter((each) => each.item === item)) {
        // A part that was paid shows that the payment is under way. Before its day it has to be most of it.
        const late = entry.due <= day && !entry.paid, early = entry.due > day && entry.paid > item.amount / 2;
        if (late) net += item.amount; else if (early) net -= item.amount;
        last = late ? { due: entry.due } : early ? { due: entry.due, seen: entry.seen } : entry.due <= day ? null : last;
      }
      if (net) found.push({ id: item.id, name: item.name, amount: roundCents(net), ...last });
    }
    return found;
  }
  // An item that comes every few months without a next date counts from the month of the day it is worked out for. This holds it to one day.
  const heldTo = (items, day) => items.map((item) => item.everyMonths > 1 && !item.nextDate ? { ...item, nextDate: commitmentDueDates(item, day, 31 * (item.everyMonths + 1))[0] || "" } : item);

  // What the cash is taken to do until then, changed one thing at a time from a week ago to today.
  function moves(before, after, week, rows) {
    const { today } = after, out = [], from = { cash: week.cash / 100, items: heldTo(active(before.items), week.day), everyday: before.everyday.monthly, income: before.monthlyIncome };
    const gap = daysBetween(week.day, today), ends = (given) => projectRunway(given.cash, given.items, given.everyday, given.income, today);
    // It looks as far ahead as today's does, so that the later end of the view alone is no move.
    const first = projectRunway(from.cash, from.items, from.everyday, from.income, week.day, RUNWAY_HORIZON_DAYS + gap), days = (a, b) => a && b ? (a > b ? -1 : 1) * daysBetween(a, b) : null;
    // Written out and not read from the points, which end where the cash does.
    const expected = roundCents(from.cash + (from.income - from.everyday) * 12 / 365 * gap - sumCents(from.items.flatMap((item) => commitmentDueDates(item, week.day, gap).map(() => item.amount))));
    // The change in cash is held against the payments since. Rows that came days after their date are missing in the older
    // balance, or in today's, so the cut with the fewest such days that explains the change is taken, or else the closest one.
    let cut = null, plain = 0;
    const cash = rows.filter((row) => row.cash && row.date > shiftIsoDate(week.day, -LAG_DAYS));
    for (let a = 0; a <= LAG_DAYS; a++) for (let b = 0; b <= LAG_DAYS; b++) {
      const since = shiftIsoDate(week.day, -a), until = shiftIsoDate(today, -b), other = roundCents(after.freeCash - week.cash / 100 + sumCents(cash.filter((row) => row.date > since && row.date <= until).map((row) => row.amount)));
      if (!cut) plain = Math.abs(other);
      const fits = Math.abs(other) <= UNEXPLAINED, better = !cut || fits && !cut.fits || fits && a + b < cut.lag || !fits && !cut.fits && Math.abs(other) < Math.abs(cut.other);
      if (better) cut = { since, until, other, fits, lag: a + b };
    }
    // The closest one is taken only where it explains far more than no such days do.
    if (!cut.fits && Math.abs(cut.other) > plain / 2) Object.assign(cut, { since: week.day, until: today });
    const start = shiftIsoDate(week.day, -SEEN_BACK), held = (day, until) => new Map(outOfStep(active(before.items), rows.filter((row) => row.date <= until), start, day).map((entry) => [entry.id, entry]));
    const then = held(week.day, cut.since), now = held(today, cut.until), timing = [];
    for (const [id, { name }] of new Map([...then, ...now])) { const by = roundCents((now.get(id)?.amount || 0) - (then.get(id)?.amount || 0)); if (by) timing.push({ name, by, how: now.get(id)?.amount > 0 ? "waits" : now.get(id) || !(then.get(id)?.amount > 0) ? "early" : "late" }); }
    const ready = roundCents(expected + sumCents(timing.map((entry) => entry.by)));
    // From the planned balance in whole cents, unless the cash was to run out before today.
    const firstEnd = first.runsOutOn && first.runsOutOn <= today ? first.runsOutOn : ends({ ...from, cash: expected }).runsOutOn;
    let given = from, end = firstEnd;
    const step = (kind, change, more) => {
      given = { ...given, ...change };
      const next = ends(given).runsOutOn;
      if (next !== end) out.push({ kind, from: end, to: next, days: days(end, next), ...more });
      end = next;
    };
    if (timing.length) step("payments", { cash: ready }, { payments: timing.map(({ name, how }) => ({ name, how })) });
    step("balance", { cash: after.freeCash }, { expected: ready, actual: after.freeCash, typed: Boolean(week.typed), other: cut.fits ? 0 : cut.other });
    step("income", { income: after.monthlyIncome }, { was: before.monthlyIncome, now: after.monthlyIncome });
    step("commitments", { items: heldTo(active(after.items), week.day) }, { was: roundCents(before.committed), now: roundCents(after.committed) });
    step("everyday", { everyday: after.everyday.monthly }, { was: before.everyday.monthly, now: after.everyday.monthly });
    step("undated", { items: active(after.items) });
    return { since: week.day, from: firstEnd, to: end, days: days(firstEnd, end), steps: out, uneven: after.monthlyIncome > 0 || before.monthlyIncome > 0 };
  }

  function distrust(raw, value, base, lost, rows, old) {
    const why = [], { today } = value, income = value.monthlyIncome;
    if (blank(raw.monthlyIncome)) why.push("No monthly income is entered, so none is counted.");
    else if (!isAmount(raw.monthlyIncome) || toNumber(raw.monthlyIncome) < 0) why.push("The monthly income cannot be read, so none is counted.");
    else if (income > 0) {
      const start = shiftIsoDate(today, -PAID_DAYS);
      const paid = sumCents(base.transactions.filter((row) => row.status === "posted" && isRealDay(row.date) && row.date > start && row.date <= today && toNumber(row.amount) < 0
        && base.older.classifyTransaction(row, base.settings).classification === "income").map((row) => -toNumber(row.amount)));
      if (isRealDay(value.payEndedOn) && value.payEndedOn <= today) why.push(`Your pay is entered as ended on ${value.payEndedOn}, but ${moneyText(income)} a month of income is still counted.`);
      if (!paid) why.push(`${moneyText(income)} a month of income is counted, but none came in for ${PAID_DAYS} days.`);
      else if (paid < income * PAID_SHARE) why.push(`${moneyText(income)} a month of income is counted, but only ${moneyText(paid)} came in during the last ${PAID_DAYS} days.`);
    }
    for (const account of old) why.push(`The balance of ${account.name || "an account"} is from ${account.balanceDate}. What was spent or paid in since is not in it.`);
    const items = active(value.items), asIs = value.scenarios.asIs.runsOutOn, late = new Set();
    for (const entry of outOfStep(items, rows, shiftIsoDate(today, -SEEN_BACK), today)) {
      const real = projectRunway(value.freeCash - entry.amount, items, value.everyday.monthly, income, today).runsOutOn;
      if (!entry.due || real === asIs || real && asIs && Math.abs(daysBetween(real, asIs)) < TIMING_DAYS) continue;
      late.add(entry.name);
      why.push(entry.seen ? `${entry.name}, due on ${entry.due}, was already paid on ${entry.seen}, but the date counts it once more. It should be later.`
        : `${entry.name} was due on ${entry.due} and is not booked yet, but the date counts it as paid. It should be sooner.`);
    }
    if (lost) why.push(`${lost} of your bills and loans cannot be read and ${lost === 1 ? "is" : "are"} not counted.`);
    const checked = String(raw.checkedOn || "").slice(0, 10), known = isRealDay(checked) && checked <= shiftIsoDate(today, 1);
    if (!known) why.push("You have not said yet that your income and fixed costs are right.");
    else if (checked < shiftIsoDate(today, -CHECKED_DAYS)) why.push(`You last said on ${checked} that your income and fixed costs are right.`);
    return { why, late, checked: known ? checked : "" };
  }
  // The bank's own accounts that count as cash or card debt. A balance from a statement has its own reminder in plan.js.
  const counts = (account) => account.type === "depository" || account.subtype === "credit_card";
  const oldBalances = ({ accounts, older }, today) => accounts.filter((account) => account.source === "simplefin" && !account.closed && counts(account) && accountBalance(account) && isRealDay(account.balanceDate)
    && daysBetween(account.balanceDate, today) > (older.isDelayedCardAccount(account) ? MONTHLY_DAYS : BALANCE_DAYS));

  /**
   * records, owner and now  as for plan() in plan.js
   * week  { day, cash in cents, edits, typed } of a week ago, null where Atlas kept no balance then, or nothing where that could not be read
   */
  function endDay(records, owner, { now, week } = {}) {
    const p = planModule.plan(records, owner, { now }), part = p.runway, value = part.value, none = (unknown) => ({ today: p.today, value: null, unknown });
    const newest = Object.values(records["finance-data"].transactions).reduce((last, row) => row.status === "posted" && isRealDay(row.date) && row.date <= p.today && row.date > last ? row.date : last, "");
    if (!newest) return none(["No posted transaction is in these records."]);
    if (daysBetween(newest, p.today) > RECORDS_OLD_DAYS) return none([`The records end on ${newest}.`]);
    if (!value) return none(part.unknown);
    const settings = records["analysis-settings"], raw = isRecord(settings?.runway) ? settings.runway : {}, asIs = value.scenarios.asIs;
    const lost = Array.isArray(raw.items) ? raw.items.length - value.items.length : blank(raw.items) ? 0 : 1;
    const base = prepare(records, owner, { now }), cash = new Set(base.accounts.filter(counts).map((account) => account.id));
    const rows = base.transactions.filter((row) => row.status === "posted" && isRealDay(row.date) && row.date <= p.today).map((row) => ({ date: row.date, amount: toNumber(row.amount), text: transactionText(row), cash: cash.has(row.accountId) }));
    const old = oldBalances(base, p.today);
    const trust = distrust(raw, value, base, lost, rows, old), stale = old[0];
    let moved = null, unmoved = week === null ? "Atlas kept no balance about a week ago." : "The records of a week ago could not be read.";
    if (week && stale) unmoved = `The balance of ${stale.name || "an account"} is from ${stale.balanceDate}.`;
    else if (week) {
      const old = planModule.plan({ ...records, "analysis-settings": takenBack(settings, week.edits) }, owner, { now: new Date(`${week.day}T12:00:00`) }).runway;
      if (old.value) moved = moves(old.value, value, week, rows); else unmoved = `The day could not be worked out for ${week.day}. ${old.unknown[0]}`;
    }
    return { today: p.today, unknown: [], value: { runsOutOn: asIs.runsOutOn, daysLeft: asIs.daysLeft, freeCash: value.freeCash, distrust: trust.why, checkedOn: trust.checked,
      others: new Set([...part.doubts.filter((text) => ![...trust.late].some((name) => text.startsWith(`${name} was due on `))), ...value.attention.filter((entry) => WARNINGS.includes(entry.kind)).map((entry) => entry.text)]).size, moved, unmoved: moved ? "" : unmoved } };
  }

  return { endDay, parts: { takenBack, outOfStep, CHECKED_DAYS } };
}));
