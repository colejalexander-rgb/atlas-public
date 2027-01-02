// FIN-11. When each loan is paid off, what a larger payment changes, and how long the cash lasts when every loan stops
// once it is paid. figures.js knows a loan's balance and its payments, and plan.js the runway. Both have to be loaded
// before this file. What each figure needs is in LOANS.md. The cash what-ifs are here too, as they stand on that cash.
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory(require("./figures.js"), require("./plan.js"));
  else root.FinanceLoans = factory(root.FinanceFigures, root.FinancePlan);
}(typeof globalThis === "object" ? globalThis : this, (figuresModule, planModule) => {
  "use strict";
  const { RECORDS_OLD_DAYS, prepare, figure, issue, isRealDay, isIsoDate, isAmount, isTooGeneral, toNumber, roundCents, sumCents, moneyText, normalizeText, transactionText, shiftIsoDate, addMonthsIso, daysBetween,
    sanitizeManualLoans, loanMatchTerms, applyPaymentsToLoan, loanDoubts } = figuresModule.parts;
  const { EARLY_DAYS, SAME_SHARE, SAME_AMOUNT, commitmentMatches, commitmentDueDates, monthEnd, RUNWAY_HORIZON_DAYS, projectRunway } = planModule.parts;

  const MOST_PAYMENTS = 600;
  const LOAN_SHARE = 0.25;            // how far a commitment of the kind loan may be from the payment of the loan it names, with a doubt
  const OTHER_SHARE = 0.01;           // and one of another kind, or 1.00
  const MOST_EXTRA = 10000000;
  const WARNINGS = ["charged_after_cancel", "payment_not_seen", "card_gap"];   // of the runway, as things that could make it wrong

  // Whether a commitment has a loan's amount. Closer than for a last payment, because it decides what is left out of the cash.
  const alike = (amount, payment) => Math.abs(amount - payment) <= Math.min(SAME_AMOUNT, Math.max(1, payment * SAME_SHARE));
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
    const shared = ambiguous.filter((entry) => entry.loanIds.includes(loan.id)).length;
    if (shared) say(`${shared} payment(s) fit ${loan.name} and another loan, and were taken off neither.`);
    const balanceKnown = isAmount(raw.startingBalance) && toNumber(raw.startingBalance) >= 0;
    if (!balanceKnown) lack("has no balance that can be read.");
    if (!isRealDay(loan.balanceAsOf)) lack("has no date for its balance.");
    else if (loan.balanceAsOf > today) lack("has a balance dated in the future.");
    const nothing = balanceKnown && loan.startingBalance === 0;
    if (!nothing && !(isAmount(raw.apr) && toNumber(raw.apr) >= 0 && toNumber(raw.apr) <= 100)) lack("has no interest rate that can be right.");
    const { currentBalance: balance, lastPaymentDate, paymentsApplied } = applyPaymentsToLoan(loan, payments), latest = payments[payments.length - 1], paid = latest ? roundCents(toNumber(latest.amount)) : 0;
    const payment = loan.monthlyPayment || paid, entered = String(raw.monthlyPayment ?? "").trim() !== "" && !(isAmount(raw.monthlyPayment) && toNumber(raw.monthlyPayment) === 0);
    const dueDay = loan.dueDay || (latest ? Number(latest.date.slice(8, 10)) : null);
    if (balance > 0) {
      if (!payment) lack(`has no monthly payment${entered ? " that can be right" : ""}, and no payment was seen.`);
      else if (!loan.monthlyPayment) say(`${loan.name} has no monthly payment${entered ? " that can be right" : ""}, so the last one of ${moneyText(paid)} on ${latest.date} is used.`);
      if (!dueDay) lack("has no due day, and no payment was seen to take it from.");
      else if (!loan.dueDay) say(`${loan.name} has no due day${String(raw.dueDay ?? "").trim() ? " that can be right" : ""}, so the day of its last payment is used.`);
    }
    if (unknown.length) {
      // What the cash can still count: a payment on a day, without an end.
      const month = today.slice(0, 7), day = dueDay || 1, first = dueIn(dueIn(month, day) < today ? addMonthsIso(month, 1) : month, day);
      return { unknown, doubts: found, value: null, nothing, open: !nothing && payment ? { payment, dueDay: day, first, dayKnown: Boolean(dueDay) } : null };
    }
    const start = { name: loan.name, balance, asOf: loan.balanceAsOf, lastPaid: lastPaymentDate || null, apr: loan.apr };
    if (!(balance > 0)) {
      const over = sumCents(paymentsApplied.map((entry) => Math.max(0, entry.amount - entry.interest - entry.principal))) > SAME_AMOUNT;
      if (over) say(`More was paid to ${loan.name} than was left of it. Its balance may be wrong, or it is not paid off yet.`);
      // Nothing is expected of a loan that is over, so no payment for a long time is no doubt, and neither is a rate when nothing was owed.
      return { unknown, over, doubts: found.filter((entry) => entry.kind !== "quiet_loan" && !(nothing && entry.kind === "loan_rate")), value: { ...start, paidOff: true, payment: 0, payments: 0, last: null, lastAmount: null, interest: 0, never: null }, rows: [] };
    }
    if (loan.monthlyPayment && latest && !near(paid, loan.monthlyPayment)) say(`${loan.name} is entered with ${moneyText(loan.monthlyPayment)} a month, but its last payment was ${moneyText(paid)} on ${latest.date}.`);
    const from = shiftIsoDate(lastPaymentDate || loan.balanceAsOf, 0), { first, missed } = dueDays(dueDay, payment, loan.balanceAsOf, from, payments, today);
    if (missed.length) say(`${loan.name} was due on ${missed[missed.length - 1]}${missed.length > 1 ? ` and ${missed.length - 1} time(s) before that` : ""} and no payment for it is here. It is not counted as paid.`);
    const about = { ...start, paidOff: false, payment, from, first, dueDay }, plan = schedule(about, payment);
    return { unknown, doubts: found, value: { ...about, ...ending(plan) }, rows: plan.rows };
  }

  // ---- The cash ----

  // Which commitment is the payment of which loan. A commitment points to a loan by its text or its charges, or, when it is
  // entered as a loan, by its name or amount. Only one with about the loan's amount pays it, because a rent or an insurance
  // can name the same lender. Since every loan is counted with its own payments, it does not matter which of two loans with
  // the same amount a commitment stands for.
  function payers(items, loans, matches, ambiguous, paymentOf, isOver) {
    const about = loans.map((loan) => ({ loan, texts: [...loanMatchTerms(loan), loan.lender].map(plain).filter(Boolean) })), each = (item) => item.amount / item.everyMonths;
    const charges = [...[...matches].flatMap(([id, rows]) => rows.map((row) => ({ row, ids: [id] }))), ...ambiguous.map(({ transaction: row, loanIds }) => ({ row, ids: loanIds }))]
      .map(({ row, ids }) => ({ ids, amount: toNumber(row.amount), text: transactionText(row) }));
    const links = [], charged = new Set();
    for (const item of items) {
      const match = normalizeText(item.match), said = isTooGeneral(match) ? "" : plain(match), sure = new Set(), maybe = new Set();
      if (match) for (const entry of charges) if (commitmentMatches(item, match, entry.amount, entry.text)) for (const id of entry.ids) (entry.ids.length === 1 ? sure : maybe).add(id);
      if (sure.size + maybe.size) charged.add(item);
      const by = ({ loan, texts }) => sure.has(loan.id) ? 3 : maybe.has(loan.id) || said && texts.some((text) => within(text, said) || within(said, text)) ? 2 : 0;
      const told = about.map((one) => ({ item, loan: one.loan, by: by(one) })).filter((link) => link.by);
      if (told.length) links.push(...told);
      // One whose charges are here and belong to none of the loans is another loan.
      else if (item.kind === "loan" && !item.lastCharge) for (const loan of loans) if (!isOver(loan) && (plain(loan.name) === plain(item.name) || alike(each(item), paymentOf(loan)))) links.push({ item, loan, by: 1 });
    }
    for (const link of links) Object.assign(link, { own: link.item.kind === "loan", off: Math.abs(each(link.item) - paymentOf(link.loan)) });
    links.sort((left, right) => right.own - left.own || right.by - left.by || left.off - right.off);
    const pays = new Map(), taken = new Set(), free = (link) => !pays.has(link.item) && !taken.has(link.loan), take = (link) => { pays.set(link.item, link); taken.add(link.loan); };
    for (const link of links) if (free(link) && paymentOf(link.loan) && (link.own ? alike(each(link.item), paymentOf(link.loan)) : link.off <= Math.max(1, paymentOf(link.loan) * OTHER_SHARE))) take(link);
    for (const loan of loans) {
      const parts = links.filter((link) => link.loan === loan && link.own && link.by > 1 && free(link));
      if (parts.length > 1 && alike(sumCents(parts.map((link) => each(link.item))), paymentOf(loan))) parts.forEach(take);
    }
    for (const link of links) if (free(link) && link.own && link.by > 1 && !isOver(link.loan) && link.off <= paymentOf(link.loan) * LOAN_SHARE) take(link);
    return { pays, charged, left: links.filter(free) };
  }

  // One payment on one day, in the form projectRunway takes.
  const once = (date, amount) => ({ amount, everyMonths: 12000, nextDate: date, dueDay: null });

  function buildCash(runway, loans, read, matches, ambiguous, today, say) {
    const active = runway.items.filter((item) => item.decision !== "cancelled"), paymentOf = (loan) => { const { value, open } = read.get(loan.id); return value?.payment || open?.payment || loan.monthlyPayment || 0; };
    const { pays, charged, left } = payers(active, loans, matches, ambiguous, paymentOf, (loan) => read.get(loan.id).value?.paidOff), withEnds = [], goingOn = [], stops = [], openEnds = [], leftOut = [];
    let dueToday = 0;
    for (const item of active) if (!pays.has(item)) {
      withEnds.push(item); goingOn.push(item);
      const could = left.filter((link) => link.item === item).map((link) => link.loan);
      if (could.length) say(`${item.name} could be a payment of ${named(could)}, but comes to ${moneyText(item.amount / item.everyMonths)} a month and not to the loan's payment. Both are counted, which may be too much.`);
      else if (item.kind === "loan") say(`${item.name} is entered as a loan, but fits no loan here that is still without its commitment. It is counted for all 24 months, which may be too long, or twice.`);
    }
    for (const loan of loans) {
      const { value, rows, open, nothing, over } = read.get(loan.id), links = [...pays.values()].filter((link) => link.loan === loan), items = links.map((link) => link.item), names = items.map((item) => item.name).join(", ");
      const note = (more) => stops.push({ name: loan.name, by: names || null, payment: paymentOf(loan), last: null, paidOff: false, ...more });
      for (const { item, by, own } of links) {
        if (!own) say(`${item.name} is not entered as a loan, but is taken for the payment of ${loan.name}, because it names it and has its amount.`);
        else if (by === 1) say(`${item.name} is taken for the payment of ${loan.name} by its name or amount only. If it is another loan, it is missing in the cash.`);
        else if (item.lastCharge && !charged.has(item)) say(`${item.name} is taken for the payment of ${loan.name} by its text, but the records matched none of its charges to that loan.`);
        if (!value?.paidOff && (value || open) && item.everyMonths > 1) say(`${item.name} comes every ${item.everyMonths} months, but ${loan.name} is counted each month.`);
      }
      const counted = value && !value.paidOff ? value.payment : value ? 0 : open?.payment, total = sumCents(items.map((item) => item.amount / item.everyMonths));
      if (items.length && counted && Math.abs(total - counted) > Math.max(1, counted * OTHER_SHARE)) say(`${names} comes to ${moneyText(total)} a month, but ${loan.name} is paid with ${moneyText(counted)}. The cash uses the second amount.`);
      if (!value) {
        if (nothing) { withEnds.push(...items); goingOn.push(...items); continue; }
        if (!open) { leftOut.push(loan.name); say(`${loan.name} is not counted in the cash, because its payments are not known.`); continue; }
        const all = { amount: open.payment, everyMonths: 1, dueDay: open.dueDay, nextDate: open.first }; withEnds.push(all); goingOn.push(all);
        if (open.first === today) dueToday = roundCents(dueToday + open.payment);
        say(`When ${loan.name} is paid off is not known, so its ${moneyText(open.payment)} a month is counted for all 24 months, which may be too long.${open.dayKnown ? "" : " Its day is not known either, so the 1st is used."}`);
        openEnds.push(loan.name); note({ unknown: true }); continue;
      }
      if (value.paidOff) {
        goingOn.push(...items); if (over) withEnds.push(...items);
        if (over && items.length) say(`${names} is still counted, because ${loan.name} may not be paid off.`);
        note({ payment: 0, paidOff: true, still: Boolean(over && items.length) }); continue;
      }
      note({ last: value.last });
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
    return { from: runway.freeCash, dueToday, items: withEnds, income: runway.monthlyIncome, everyday: runway.everyday.monthly, until: shiftIsoDate(today, RUNWAY_HORIZON_DAYS), withEnds: project(withEnds), goingOn: project(goingOn), loans: stops, openEnds, leftOut };
  }

  /**
   * records, owner and now  as for figures() in figures.js
   * plan                    what plan() of plan.js gave for the same three, if it is at hand already. Otherwise it is asked here
   * Each figure has the same form as there, and so has each loan in loans.value.rows. Never show a value without its doubts.
   */
  function loans(records, owner, { now, plan } = {}) {
    const base = prepare(records, owner, { now }), { data, older, settings, transactions, today, old, noLoanWords } = base;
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

  /**
   * Which payments out a loan would get if it were stored as `loan`, for the form that adds or changes one. Another loan of
   * the same ID is left out. Null when a private setting it needs is missing.
   * holds     the payments out whose text holds one of its texts
   * taken     those that are matched to it, `after` of them later than the day of its balance, so that they come off it
   * spending  those of the taken ones that a choice, a rule or the setup still counts as something else than a loan payment
   * shared    those that fit another loan as well, and so are matched to neither
   * other     those that hold a text and are neither taken nor shared
   */
  function claimed(records, owner, { now, loan } = {}) {
    const { older, settings, transactions, today, lacks, loans: list } = prepare(records, owner, { now }), [draft] = sanitizeManualLoans([loan]);
    if (!draft || lacks.includes("words.cardNames") || lacks.includes("words.loanNames")) return null;
    const paid = transactions.filter((row) => row.status === "posted" && isIsoDate(row.date) && row.date <= today && toNumber(row.amount) > 0), ambiguous = [];
    const taken = older.matchTransactionsToLoans(paid, [...list.filter((entry) => entry.id !== draft.id), draft], ambiguous).get(draft.id);
    const shared = new Set(ambiguous.filter((entry) => entry.loanIds.includes(draft.id)).map((entry) => entry.transaction)), mine = new Set(taken), terms = loanMatchTerms(draft);
    const holds = paid.filter((row) => { const text = transactionText(row); return terms.some((term) => text.includes(term)); });
    return { holds: holds.length, taken: taken.length, after: draft.balanceAsOf ? taken.filter((row) => row.date > draft.balanceAsOf).length : 0, shared: shared.size,
      spending: taken.filter((row) => older.classifyTransaction({ ...row, recognizedLoanPayment: true }, settings).classification !== "debt_payment").length, other: holds.filter((row) => !mine.has(row) && !shared.has(row)).length };
  }

  // ---- What-ifs (FIN-19) ----
  // The runway's own cash and commitments with the loan payments, and with pay, spending and temporary earnings as the
  // owner tries them. Nothing is read from the records here and nothing is kept.

  const EVERY = { once: 0, week: 7, "2weeks": 14, month: -1 };

  const monthsOn = (date, months) => {
    const month = addMonthsIso(date.slice(0, 7), months);
    return `${month}-${String(Math.min(Number(date.slice(8)), Number(monthEnd(month).slice(8)))).padStart(2, "0")}`;
  };

  /**
   * What the runway and the loans card hold, as a preview starts from it.
   * runway  the value of plan().runway
   * cash    the value of loans().cash, or null when it is not known or there are no loans
   * unread  true when there are loans and cash is not known
   */
  function start(runway, cash, unread = false) {
    return {
      today: runway.today,
      cash: roundCents(runway.freeCash - (cash?.dueToday || 0)),
      // Each obligation once: a commitment that pays a loan is left to the loan's own payments.
      items: cash ? cash.items : runway.items.filter((item) => item.decision !== "cancelled"),
      loanMonthly: cash ? sumCents(cash.loans.filter((loan) => !loan.paidOff).map((loan) => loan.payment)) : 0,
      // Loan payments that are missing here: all that no commitment covers, or those of these loans.
      loansUnknown: unread,
      leftOut: cash?.leftOut || [],
      planned: runway.items.filter((item) => item.decision === "cancel").map((item) => item.name),
      dueToday: cash?.dueToday || 0,
      everyday: runway.everyday.monthly,
      income: runway.monthlyIncome
    };
  }

  // The days money comes in, after today and up to `end`. A payment dated today or earlier is in the balance or is not coming.
  function paydays({ amount, first, every, last }, today, end) {
    const days = [];
    const step = EVERY[every];
    // An old first payday starts counting near today, however long ago it was.
    const passed = !step || first >= today ? 0 : step > 0 ? Math.floor(daysBetween(first, today) / step) : Math.max(0, (Number(today.slice(0, 4)) - Number(first.slice(0, 4))) * 12 + Number(today.slice(5, 7)) - Number(first.slice(5, 7)) - 1);
    for (let i = passed; ; i++) {
      const date = !step ? first : step > 0 ? shiftIsoDate(first, i * step) : monthsOn(first, i);
      if (date > end || last && date > last) break;
      if (date > today) days.push({ date, amount });
      if (!step) break;
    }
    return days;
  }

  // Why this series of payments cannot be counted, or nothing.
  function lacks(series, what, temporary) {
    if (!(series.amount > 0) || series.amount > MOST_EXTRA) return `${what}: enter an amount.`;
    if (!isRealDay(series.first)) return `${what}: enter the day the first money arrives.`;
    if (!Object.hasOwn(EVERY, series.every)) return `${what}: choose how often it comes.`;
    if (temporary && series.every !== "once" && !isRealDay(series.last)) return `${what}: enter the last day. Temporary earnings end.`;
    if (series.every !== "once" && series.last && series.last < series.first) return `${what}: the last day is before the first.`;
    return "";
  }

  function walk(from, items, everyday, income, events, today, end) {
    const days = daysBetween(today, end), out = new Map(), daily = (income - everyday) * 12 / 365;
    for (const item of items) for (const date of commitmentDueDates(item, today, days)) out.set(date, (out.get(date) || 0) - item.amount);
    for (const { date, amount } of events) out.set(date, (out.get(date) || 0) + amount);
    let balance = from, lowest = { date: today, balance: from }, short = roundCents(from) < 0 ? today : null;
    for (let i = 1; i <= days; i++) {
      const date = shiftIsoDate(today, i);
      balance += daily + (out.get(date) || 0);
      if (balance < lowest.balance) lowest = { date, balance };
      if (!short && roundCents(balance) < 0) short = date;
    }
    return { short, lowest: { date: lowest.date, balance: roundCents(lowest.balance) || 0 }, end: roundCents(balance) || 0 };
  }

  /**
   * base    what start() gave
   * choice  months    how far to look
   *         income    "saved", "none", "other" (amount a month) or "pay" (amount, first, every; keepSaved adds the saved income)
   *         cut       dollars less of everyday spending a month
   *         leaveOut  true leaves out commitments whose cancellation is planned
   *         extra     temporary net earnings: amount, first, every, last
   *         buffer    dollars a month to keep on top
   * problems  what was typed and cannot be counted. With any, nothing is worked out.
   */
  function preview(base, choice) {
    const { today } = base, months = choice.months || 6, end = monthsOn(today, months);
    const problems = [], notes = [], events = [];
    const amount = (value, what) => {
      if (value === undefined || value === null) return 0;
      if (!(value >= 0) || value > MOST_EXTRA) problems.push(`${what}: enter an amount such as 250, or leave it empty.`);
      return value >= 0 ? value : 0;
    };
    const add = (series, what, temporary) => {
      const why = lacks(series, what, temporary);
      if (why) return problems.push(why);
      if (series.first <= today) notes.push(`${what} dated today or earlier is not added. If it arrived, it is in your balance already.`);
      const days = paydays(series, today, end);
      if (!days.length) notes.push(`${what}: nothing arrives in the time shown.`);
      events.push(...days);
    };

    let income = base.income;
    if (choice.income === "none") income = 0;
    else if (choice.income === "other") {
      if (choice.amount === null || choice.amount === undefined) problems.push("Income: enter the amount a month, or 0.");
      income = amount(choice.amount, "Income");
    } else if (choice.income === "pay") {
      income = choice.keepSaved ? base.income : 0;
      add({ amount: choice.amount, first: choice.first, every: choice.every }, "Pay", false);
    }
    const extra = choice.extra || {};
    if (extra.amount !== null && extra.amount !== undefined || extra.first || extra.last) add(extra, "Temporary earnings", true);

    const cut = amount(choice.cut, "Spend less"), buffer = amount(choice.buffer, "Buffer");
    const everyday = roundCents(Math.max(0, base.everyday - cut));
    if (cut > base.everyday) notes.push("You cut more than your everyday spending, so it counts as nothing.");
    const items = base.items.filter((item) => !choice.leaveOut || item.decision !== "cancel");
    if (problems.length) return { today, until: end, months, problems, notes };
    // A commitment that belongs to a loan is counted as the loan, or not at all once that is paid off. This choice cannot change it.
    const left = base.items.filter((item) => !items.includes(item)).map((item) => item.name);
    const stays = choice.leaveOut ? (base.planned || []).filter((name) => !left.includes(name)) : [];
    if (stays.length) notes.push(`${stays.join(", ")}: it belongs to a loan, so this choice does not change it.`);

    const commitments = sumCents(items.filter((item) => item.decision).map((item) => item.amount / item.everyMonths));
    return {
      today, until: end, months, problems, notes, income, everyday, left,
      asSaved: walk(base.cash, base.items, base.everyday, base.income, [], today, end),
      tried: walk(base.cash, items, everyday, income, events, today, end),
      events: events.sort((a, b) => a.date.localeCompare(b.date)),
      monthly: { commitments, everyday, loans: base.loanMonthly, buffer, total: sumCents([commitments, everyday, base.loanMonthly, buffer]) }
    };
  }

  return { loans, larger, claimed, preview, start };
}));
