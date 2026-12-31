// FIN-11. When each loan is paid off, what a larger payment changes, and how long the cash lasts when every loan stops
// once it is paid. figures.js knows a loan's balance and its payments, plan.js the runway, and pace.js shares its reading
// of the records. All three have to be loaded before this file. What each figure needs is in LOANS.md.
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory(require("./figures.js"), require("./plan.js"), require("./pace.js"));
  else root.FinanceLoans = factory(root.FinanceFigures, root.FinancePlan, root.FinancePace);
}(typeof globalThis === "object" ? globalThis : this, (figuresModule, planModule, paceModule) => {
  "use strict";
  const { RECORDS_OLD_DAYS, figure, issue, isRealDay, isIsoDate, isAmount, isTooGeneral, toNumber, roundCents, sumCents, moneyText, normalizeText, transactionText, shiftIsoDate, addMonthsIso, daysBetween,
    sanitizeManualLoans, loanMatchTerms, applyPaymentsToLoan, loanDoubts } = figuresModule.parts;
  const { EARLY_DAYS, SAME_SHARE, SAME_AMOUNT, commitmentMatches, commitmentDueDates, monthEnd, RUNWAY_HORIZON_DAYS, projectRunway } = planModule.parts;
  const { prepared } = paceModule.parts;

  const MOST_PAYMENTS = 600;
  const HALF_MONTH = 15;              // a date this near to a loan's last payment still belongs to it
  const MOST_EXTRA = 10000000;
  const WARNINGS = ["charged_after_cancel", "payment_not_seen", "card_gap"];   // of the runway, as things that could make it wrong

  const near = (left, right) => roundCents(Math.abs(left - right)) <= roundCents(Math.max(SAME_AMOUNT, right * SAME_SHARE));
  const plain = (text) => normalizeText(text).replace(/[^\p{L}\p{N}]+/gu, " ").trim();
  const within = (text, part) => part !== "" && ` ${text} `.includes(` ${part} `);
  const named = (loans) => loans.map((loan) => loan.name).join(", ");

  // ---- Until a loan is paid off ----

  const dueIn = (month, day) => `${month}-${String(Math.min(day, Number(monthEnd(month).slice(8)))).padStart(2, "0")}`;

  // The payments still to come, by the arithmetic of the balance itself. Null when 600 of them do not pay the loan off.
  function schedule({ balance, apr, from, first, dueDay }, payment) {
    const dates = Array.from({ length: MOST_PAYMENTS }, (_, i) => ({ date: dueIn(addMonthsIso(first.slice(0, 7), i), dueDay), amount: payment }));
    const { paymentsApplied: applied } = applyPaymentsToLoan({ id: "loan", name: "loan", apr, startingBalance: balance, balanceAsOf: from }, dates);
    const last = applied.findIndex((entry) => entry.balanceAfter === 0);
    if (last < 0) return { never: applied.length && applied[applied.length - 1].balanceAfter >= balance ? "interest" : "long", rows: null };
    return { never: null, rows: applied.slice(0, last + 1).map(({ date, amount, interest, principal }, i) => ({ date, amount: i < last ? amount : roundCents(interest + principal), interest })) };
  }
  const ending = ({ never, rows }) => ({ never, payments: rows ? rows.length : null, last: rows ? rows[rows.length - 1].date : null, lastAmount: rows ? rows[rows.length - 1].amount : null, interest: rows ? sumCents(rows.map((row) => row.interest)) : null });

  /**
   * What an amount on top of every payment changes, from the next payment on.
   * loan   the value of one of the rows below
   * extra  the amount in dollars. Null comes back for one that is not above 0, and for a loan that is paid off
   */
  function larger(loan, extra) {
    const more = roundCents(toNumber(extra));
    if (!loan || loan.paidOff || !(more > 0) || more > MOST_EXTRA) return null;
    const then = ending(schedule(loan, roundCents(loan.payment + more)));
    const both = !loan.never && !then.never;
    return { payment: roundCents(loan.payment + more), ...then, fewer: both ? loan.payments - then.payments : null, lessInterest: both ? roundCents(loan.interest - then.interest) : null };
  }

  // Which due day comes next, and which ones since the last payment nobody paid. A payment from the 10 days before a
  // due day is for that day, unless the one before it was still open.
  function dueDays(day, payment, from, last, paid, today) {
    const sum = (start, end) => sumCents(paid.filter((row) => row.date >= start && row.date < end).map((row) => toNumber(row.amount)));
    const settled = (month) => {
      const due = dueIn(month, day), before = dueIn(addMonthsIso(month, -1), day), open = shiftIsoDate(due, -EARLY_DAYS);
      return sum(open, shiftIsoDate(due, 1)) > payment / 2 && (before <= from || sum(shiftIsoDate(before, -EARLY_DAYS), open) > payment / 2);
    };
    const month = today.slice(0, 7), missed = [];
    let next = month;
    while (dueIn(next, day) < today || dueIn(next, day) <= last) next = addMonthsIso(next, 1);
    for (let back = addMonthsIso(next, -1); dueIn(back, day) > last; back = addMonthsIso(back, -1)) if (dueIn(back, day) < today && !settled(back)) missed.push(dueIn(back, day));
    return { first: dueIn(settled(next) ? addMonthsIso(next, 1) : next, day), missed: missed.reverse() };
  }

  function readLoan(loan, raw, payments, base, ambiguous) {
    const { today } = base, unknown = [], found = loanDoubts({ [loan.id]: raw }, [loan], new Map([[loan.id, payments]]), [], today);
    const say = (text) => found.push(issue("loan_schedule", text)), lack = (text) => unknown.push(`${loan.name} ${text}`);
    if (ambiguous.some((entry) => entry.loanIds.includes(loan.id))) say(`${ambiguous.length} payment(s) fit more than one loan and were taken off none.`);
    const balanceKnown = isAmount(raw.startingBalance) && toNumber(raw.startingBalance) >= 0;
    if (!balanceKnown) lack("has no balance that can be read.");
    if (!isRealDay(loan.balanceAsOf)) lack("has no date for its balance.");
    else if (loan.balanceAsOf > today) lack("has a balance dated in the future.");
    const nothing = balanceKnown && loan.startingBalance === 0;
    if (!nothing && !(isAmount(raw.apr) && toNumber(raw.apr) >= 0 && toNumber(raw.apr) <= 100)) lack("has no interest rate that can be right.");
    const { currentBalance: balance, lastPaymentDate } = applyPaymentsToLoan(loan, payments), latest = payments[payments.length - 1], paid = latest ? roundCents(toNumber(latest.amount)) : 0;
    const payment = loan.monthlyPayment || paid, entered = String(raw.monthlyPayment ?? "").trim() !== "";
    const dueDay = loan.dueDay || (latest ? Number(latest.date.slice(8, 10)) : null);
    if (balance > 0) {
      if (!payment) lack(`has no monthly payment${entered ? " that can be right" : ""}, and no payment was seen.`);
      else if (!loan.monthlyPayment) say(`${loan.name} has no monthly payment${entered ? " that can be right" : ""}, so the last one of ${moneyText(paid)} on ${latest.date} is used.`);
      if (!dueDay) lack("has no due day, and no payment was seen to take it from.");
      else if (!loan.dueDay) say(`${loan.name} has no due day${String(raw.dueDay ?? "").trim() ? " that can be right" : ""}, so the day of its last payment is used.`);
    }
    if (unknown.length) return { unknown, doubts: found, value: null };
    const start = { name: loan.name, balance, asOf: loan.balanceAsOf, lastPaid: lastPaymentDate || null, apr: loan.apr };
    if (!(balance > 0)) return { unknown, doubts: found, value: { ...start, paidOff: true, payment: 0, payments: 0, last: null, lastAmount: null, interest: 0, never: null }, rows: [] };
    if (loan.monthlyPayment && latest && !near(paid, loan.monthlyPayment)) say(`${loan.name} is entered with ${moneyText(loan.monthlyPayment)} a month, but its last payment was ${moneyText(paid)} on ${latest.date}.`);
    const from = shiftIsoDate(lastPaymentDate || loan.balanceAsOf, 0), { first, missed } = dueDays(dueDay, payment, loan.balanceAsOf, from, payments, today);
    if (missed.length) say(`${loan.name} was due on ${missed[missed.length - 1]}${missed.length > 1 ? ` and ${missed.length - 1} time(s) before that` : ""} and no payment for it is here. It is not counted as paid.`);
    const about = { ...start, paidOff: false, payment, from, first, dueDay }, plan = schedule(about, payment);
    return { unknown, doubts: found, value: { ...about, ...ending(plan) }, rows: plan.rows };
  }

  // ---- The cash ----

  // Which loans a commitment could be the payment of, and whether that is certain.
  function payers(items, loans, matches, ambiguous) {
    const about = loans.map((loan) => ({ loan, terms: loanMatchTerms(loan), lender: plain(loan.lender) })), byId = new Map(loans.map((loan) => [loan.id, loan]));
    const charges = [...[...matches].flatMap(([id, rows]) => rows.map((row) => ({ row, ids: [id] }))), ...ambiguous.map(({ transaction: row, loanIds }) => ({ row, ids: loanIds }))]
      .map(({ row, ids }) => ({ ids, amount: toNumber(row.amount), text: transactionText(row) }));
    const pays = new Map(), open = new Map(), seen = new Set();
    for (const item of items) {
      const match = normalizeText(item.match), said = plain(item.match), charged = new Set(), written = new Set();
      if (match) for (const entry of charges) if (commitmentMatches(item, match, entry.amount, entry.text)) for (const id of entry.ids) charged.add(id);
      if (match && !isTooGeneral(match)) for (const { loan, terms, lender } of about) if (terms.some((term) => term.includes(match) || match.includes(term)) || said && within(lender, said) || within(said, lender)) written.add(loan.id);
      if (charged.size) seen.add(item);
      const all = [...new Set([...charged, ...written])].map((id) => byId.get(id));
      const one = all.length === 1 ? all[0] : charged.size === 1 && written.has([...charged][0]) && near(item.amount / item.everyMonths, byId.get([...charged][0]).monthlyPayment) ? byId.get([...charged][0]) : null;
      if (one) pays.set(item, one); else if (all.length) open.set(item, all);
    }
    // A commitment that is called a loan and fits none by its text can still be one that is here.
    const taken = new Set([...pays.values(), ...[...open.values()].flat()]);
    for (const item of items) if (item.kind === "loan" && !pays.has(item) && !open.has(item)) {
      const could = loans.filter((loan) => !taken.has(loan) && (near(item.amount / item.everyMonths, loan.monthlyPayment) || plain(loan.name) === plain(item.name)));
      open.set(item, could);
    }
    return { pays, open, charged: seen };
  }

  // One payment on one day, in the form projectRunway takes.
  const once = (date, amount) => ({ amount, everyMonths: 12000, nextDate: date, dueDay: null });

  function buildCash(runway, loans, read, matches, ambiguous, today, say) {
    const active = runway.items.filter((item) => item.decision !== "cancelled"), { pays, open, charged } = payers(active, loans, matches, ambiguous);
    const unsure = new Set([...open.values()].flat()), withEnds = [], goingOn = [...active], stops = [];
    let dueToday = 0;
    for (const [item, could] of open) {
      if (could.length) say(`${item.name} could be the payment of ${could.length > 1 ? "one of these loans" : "this loan"}, which is not certain: ${named(could)}. It is counted for all 24 months, which may be too long, and a loan that it does not pay may not be counted at all.`);
      else say(`${item.name} is entered as a loan, but fits no loan here. It is counted for all 24 months, which may be too long, and its loan may be counted twice.`);
    }
    for (const item of active) if (!pays.has(item)) withEnds.push(item);
    for (const loan of loans) {
      const { value, rows } = read.get(loan.id), items = active.filter((item) => pays.get(item) === loan), names = items.map((item) => item.name).join(", ");
      const note = (by) => stops.push({ name: loan.name, by, payment: value.payment, last: value.last, paidOff: value.paidOff });
      if (items.length) {
        if (!value) { withEnds.push(...items); say(`When ${loan.name} is paid off is not known, so ${names} is counted for all 24 months, which may be too long.`); continue; }
        note(names);
        for (const item of items) if (item.lastCharge && !charged.has(item)) say(`${item.name} is taken for the payment of ${loan.name} by its text, but the records matched none of its charges to that loan.`);
        const each = sumCents(items.map((item) => item.amount / item.everyMonths));
        if (!value.paidOff && !near(each, value.payment)) say(`${names} comes to ${moneyText(each)} a month, but ${loan.name} is paid with ${moneyText(value.payment)}. The cash uses the first amount, and the day the loan ends uses the second.`);
        if (value.never) { withEnds.push(...items); continue; }
        // A monthly commitment comes as often as the loan has payments left, so that all of them are in it once, also when
        // the two have different days. One that comes less often stops when the loan does.
        let rest = value.lastAmount;   // the last payment is only what is left
        for (const item of items) {
          if (value.paidOff) continue;
          const dates = commitmentDueDates(item, today, RUNWAY_HORIZON_DAYS), monthly = item.everyMonths === 1, final = monthly ? value.payments - 1 : dates.findLastIndex((date) => date <= shiftIsoDate(value.last, HALF_MONTH));
          if (final >= dates.length) { withEnds.push(item); continue; }   // it ends after the 24 months
          dates.slice(0, final + 1).forEach((date, i) => {
            const amount = monthly && i === final ? Math.min(item.amount, rest) : item.amount;
            if (monthly && i === final) rest = roundCents(rest - amount);
            if (amount > 0) withEnds.push(once(date, amount));
          });
        }
        continue;
      }
      if (unsure.has(loan)) continue;
      if (!value) { say(`${loan.name} is not counted in the cash, because its payments are not known.`); continue; }
      if (value.paidOff) continue;
      note(null);
      const forever = { amount: value.payment, everyMonths: 1, dueDay: value.dueDay, nextDate: value.first };
      goingOn.push(forever);
      if (value.first === today) dueToday = roundCents(dueToday + (rows ? rows[0].amount : value.payment));
      if (!rows) withEnds.push(forever); else for (const row of rows) if (row.date > today) withEnds.push(once(row.date, row.amount));
    }
    const project = (items) => {
      const { points, runsOutOn, daysLeft } = projectRunway(roundCents(runway.freeCash - dueToday), items, runway.everyday.monthly, runway.monthlyIncome, today);
      return { runsOutOn, daysLeft, left: runsOutOn ? null : points[points.length - 1].balance };
    };
    stops.sort((a, b) => String(a.last || "9999").localeCompare(String(b.last || "9999")) || a.name.localeCompare(b.name));
    return { from: runway.freeCash, dueToday, income: runway.monthlyIncome, everyday: runway.everyday.monthly, until: shiftIsoDate(today, RUNWAY_HORIZON_DAYS), withEnds: project(withEnds), goingOn: project(goingOn), loans: stops };
  }

  /**
   * records, owner and now  as for figures() in figures.js
   * plan                    what plan() of plan.js gave for the same three, if it is at hand already. Otherwise it is asked here
   * Each figure has the same form as there, and so has each loan in loans.value.rows. Never show a value without its doubts.
   */
  function loans(records, owner, { now, plan } = {}) {
    const base = prepared(records, owner, now), { data, older, settings, transactions, today, old, noLoanWords } = base;
    const raw = data.manualLoans && typeof data.manualLoans === "object" ? data.manualLoans : {}, list = base.loans, count = Object.keys(raw).length;
    const none = !count ? ["No loans are here."] : !list.length ? [`${count} loan(s) could not be read.`] : [];
    const unknown = [...none, ...noLoanWords], ambiguous = [], read = new Map();
    let shared = [], matches = new Map();
    if (!unknown.length) {
      matches = older.matchTransactionsToLoans(transactions.filter((row) => row.status === "posted" && isIsoDate(row.date) && row.date <= today), list, ambiguous);
      // The entry each loan was read from. The first one of an ID counts, as in figures.js.
      const entries = new Map(); for (const entry of Object.values(raw)) for (const { id } of sanitizeManualLoans([entry])) if (!entries.has(id)) entries.set(id, entry);
      for (const loan of list) read.set(loan.id, readLoan(loan, entries.get(loan.id), matches.get(loan.id), base, ambiguous));
      shared = loanDoubts(raw, list, matches, ambiguous, today).filter((entry) => ["unread_loan", "ambiguous_payment"].includes(entry.kind));
    }
    const all = [...read.values()], lacking = all.flatMap((one) => one.unknown), doubts = [...lacking.map((text) => issue("unknown_loan", text)), ...shared, ...all.flatMap((one) => one.doubts), ...old];
    const result = { today, count, missing: base.lacks,
      loans: figure(() => ({ rows: list.map((loan) => { const one = read.get(loan.id); return { id: loan.id, name: loan.name, ...figure(() => one.value, one.unknown, one.doubts) }; }) }), unknown, unknown.length ? [] : doubts) };

    const newest = transactions.reduce((most, row) => row.status === "posted" && isRealDay(row.date) && row.date <= today && row.date > most ? row.date : most, "");
    const ended = newest && daysBetween(newest, today) > RECORDS_OLD_DAYS ? [`The records end on ${newest}.`] : [];
    const runway = none.length ? null : (plan || planModule.plan(records, owner, { now })).runway;
    const unknownCash = [...new Set([...unknown, ...(runway ? runway.unknown : []), ...ended])], cashDoubts = [], say = (text) => cashDoubts.push(issue("loan_cash", text));
    let cash = null;
    if (!unknownCash.length) {
      cash = buildCash(runway.value, list, read, matches, ambiguous, today, say);
      const since = `${addMonthsIso(today.slice(0, 7), -3)}-01`;
      for (const loan of list) if (runway.value.everyday.source === "records" && matches.get(loan.id).some((row) => row.date >= since && older.classifyTransaction(row, settings).classification === "expense")) say(`Payments of ${loan.name} count as spending in the records, so they can be in the everyday spending as well.`);
      cashDoubts.push(...runway.value.attention.filter((entry) => WARNINGS.includes(entry.kind)), ...doubts, ...runway.doubts.map((text) => issue("runway", text)));
    }
    return { ...result, cash: figure(() => cash, unknownCash, cashDoubts) };
  }

  return { loans, larger };
}));
