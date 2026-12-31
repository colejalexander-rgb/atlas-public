// FIN-08. The run rate, what was spent each day and what is left per day, worked out from the finance records.
// figures.js reads the records and settings and says what each row counts as, and plan.js knows the commitments. Both have
// to be loaded before this file. These rules are Atlas's own, not the older app's. What each figure needs is in PACE.md.
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory(require("./figures.js"), require("./plan.js"));
  else root.FinancePace = factory(root.FinanceFigures, root.FinancePlan);
}(typeof globalThis === "object" ? globalThis : this, (figuresModule, planModule) => {
  "use strict";
  const { RECORDS_OLD_DAYS, prepare, figure, issue, spendingDoubts, moneySetting, monthRange, isoDate, shiftIsoDate, addMonthsIso, daysBetween, isRealDay, isRecord, isTooGeneral, toNumber, moneyText, normalizeText, transactionText } = figuresModule.parts;
  const { EARLY_DAYS, SAME_SHARE, SAME_AMOUNT, limitGaps, budgetDoubts, sanitizeRunway, sanitizeManualBills, lostRows, commitmentMatches, commitmentDueDates, lastDueDate, severalMerchants, delayedCardCharges, firstRows, monthEnd } = planModule.parts;

  const SHOWN_DAYS = 60;
  const COMPARED_MONTHS = 3;
  const CARD_WORDS = /\b(?:e-?payment|card payment|credit card|payment thank you|autopay payment)\b/;   // as in figures.js

  const LOAN_WORDS = /\b(?:loan|mortgage)\s+(?:pmt|payments?|repayments?|autopay)\b/;

  const cents = (value) => Math.round(toNumber(value) * 100);
  const dollars = (n) => n / 100;
  const total = (list, of) => list.reduce((sum, entry) => sum + of(entry), 0);

  // ---- Every row once ----

  // What each row is: its cents, its kind, and the commitment whose text and amount it fits. Money out is positive.
  function readRows(base, items, from) {
    const { older, settings, transactions, today } = base;
    const sought = items.map((item) => ({ item, match: normalizeText(item.match) })).filter(({ match }) => match);
    return transactions.filter((row) => (row.status === "posted" || row.status === "pending") && isRealDay(row.date) && row.date >= from && row.date <= today).map((row) => {
      const amount = toNumber(row.amount), text = transactionText(row);
      return { row, id: row.id, date: row.date, text, posted: row.status === "posted", cents: cents(row.amount), kind: older.classifyTransaction(row, settings).classification,
        items: sought.filter(({ item, match }) => commitmentMatches(item, match, amount, text)).map(({ item }) => item) };
    });
  }

  // Where a posted row belongs in a month's money. Null is nowhere, and "unplaced" is a debt payment nobody can tell.
  function place({ row, text, cents: n, kind, items }, words) {
    if (kind === "expense") return items.length ? "bills" : "everyday";
    if (kind === "income") return "in";
    if (kind === "reimbursable") return "work";
    if (kind === "reimbursement_received") return "repaid";
    if (n <= 0 || row.accountSubtype === "credit_card") return null;
    if (kind === "transfer") return items.length ? "bills" : null;   // such as a rent paid by transfer
    if (kind !== "debt_payment") return null;
    if (row.recognizedLoanPayment || items.some((item) => item.kind === "loan")) return "loans";
    if (row.confirmedCardPayment || CARD_WORDS.test(text) || words.cardNames.test(text) || words.payments.test(text) || words.paymentCodes.test(text)
      || words.cardIssuers.some((issuer) => issuer.words.test(text))) return null;
    if (items.length) return "bills";
    return LOAN_WORDS.test(text) || words.lenders.test(text) || words.loanNames.test(text) ? "loans" : "unplaced";
  }

  // ---- Run rate ----

  // The same day so many months before. The last day of a month stays the last day.
  function monthsBefore(day, count) {
    const end = monthEnd(addMonthsIso(day.slice(0, 7), -count));
    return day === monthEnd(day.slice(0, 7)) || day.slice(8) > end.slice(8) ? end : `${end.slice(0, 7)}-${day.slice(8)}`;
  }

  function buildRunRate(rows, words, through, first) {
    const months = [];
    for (let back = 0; back <= COMPARED_MONTHS; back++) {
      const from = shiftIsoDate(monthsBefore(through, back + 1), 1), to = monthsBefore(through, back);
      if (back && from < first) break;   // the records do not hold the whole of it
      const sums = { everyday: 0, bills: 0, loans: 0, in: 0, work: 0, repaid: 0, unplaced: 0, credits: 0 };
      for (const entry of rows) {
        if (!entry.posted || entry.date < from || entry.date > to) continue;
        const where = place(entry, words);
        if (where) sums[where] += where === "in" || where === "repaid" ? Math.abs(entry.cents) : entry.cents;
        if (entry.kind === "unresolved_credit") sums.credits += Math.abs(entry.cents);
      }
      const out = sums.everyday + sums.bills + sums.loans;
      months.push({ from, to, out, net: sums.in - out, ...sums });
    }
    const [latest, ...earlier] = months;
    const mean = (key) => Math.round(total(earlier, (month) => month[key]) / earlier.length);
    const before = earlier.length ? { months: earlier.length, out: mean("out"), in: mean("in") } : null;
    if (before) before.net = before.in - before.out;
    const heading = (now, then) => {
      const change = now - then, room = Math.max(SAME_AMOUNT * 100, Math.abs(then) * SAME_SHARE);
      return { change: dollars(change), way: Math.abs(change) <= room ? "steady" : change > 0 ? "up" : "down" };
    };
    const shown = ({ from, to, ...sums }) => ({ from, to, ...Object.fromEntries(["out", "everyday", "bills", "loans", "in", "net"].map((key) => [key, dollars(sums[key])])) });
    return { latest, value: { through, month: shown(latest),
      before: before && { months: before.months, out: dollars(before.out), in: dollars(before.in), net: dollars(before.net) },
      heading: before && { out: heading(latest.out, before.out), in: heading(latest.in, before.in), net: heading(latest.net, before.net) },
      months: months.map(shown).reverse() } };
  }

  function runRateDoubts(base, latest, rows, items, runway) {
    const found = [], say = (kind, text) => found.push(issue(kind, text)), { from, to } = latest;
    if (latest.work || latest.repaid) say("work_expenses", `Work expenses of ${moneyText(dollars(latest.work))} and repayments of ${moneyText(dollars(latest.repaid))} are left out of this month.`);
    if (latest.unplaced) say("unplaced_payment", `Debt payments of ${moneyText(dollars(latest.unplaced))} look like neither a loan nor a card payment and are not counted.`);
    if (latest.credits) say("unresolved_credit", `Card credits of ${moneyText(dollars(latest.credits))} are unclassified and not counted.`);
    for (const item of items) {
      const paid = [];   // days that are close together are one payment, made in parts
      for (const { date, cents: n } of rows.filter((entry) => entry.posted && entry.items.includes(item) && entry.date >= from && entry.date <= to).sort((a, b) => a.date.localeCompare(b.date))) {
        if (n > item.amount * 50 && (!paid.length || daysBetween(paid[paid.length - 1], date) > EARLY_DAYS)) paid.push(date);
      }
      if (item.everyMonths > 1) { if (paid.length) say("commitment", `${item.name} comes every ${item.everyMonths} months, and all of it is in this month.`); }
      else if (paid.length > 1) say("commitment", `${item.name} is in this month ${paid.length} times.`);
      else if (!paid.length && item.decision !== "cancelled" && item.match) say("commitment", `${item.name} is not in this month, so the money out may be too low.`);
    }
    const uncertain = [], posted = rows.filter((entry) => entry.posted).map((entry) => entry.row);
    const { unlistedCards } = base.plan.lists;
    if (!unlistedCards) say("missing_settings", "Which cards leave purchases out of their feed is not known.");
    else for (const card of delayedCardCharges(posted, base.accounts, base.data.cardBalanceSnapshots, base.today, unlistedCards, uncertain)) {
      say("card_gap", `${card.name}: ${moneyText(card.missing)} of charges since ${card.since} are in its balance, but its purchases were never listed. They are not counted.`);
    }
    for (const name of new Set(uncertain)) say("card_gap", `${name} has too few balances to tell which purchases its feed left out.`);
    return [...found, ...lostRows(runway.items, items.length, "commitment")];
  }

  // ---- Each day ----

  function buildDaily(rows, through, newest, first, today) {
    const days = [], byDay = new Map();
    for (let back = SHOWN_DAYS - 1; back >= 0; back--) {
      const date = shiftIsoDate(today, -back), day = { date, everyday: 0, bills: 0, pending: 0, ids: [], waiting: date > newest, before: date < first };
      days.push(day); byDay.set(date, day);
    }
    for (const { id, date, posted, cents: n, kind, items } of rows) {
      const day = kind === "expense" && byDay.get(date);
      if (!day) continue;
      day[!posted ? "pending" : items.length ? "bills" : "everyday"] += n;
      day.ids.push(id);
    }
    const average = (count) => {
      const from = shiftIsoDate(through, 1 - count);
      if (from < first) return null;   // the records do not reach back that far
      const inside = days.filter((day) => day.date >= from && day.date <= through);
      return { from, to: through, perDay: dollars(Math.round(total(inside, (day) => day.everyday) / count)) };
    };
    return { through, week: average(7), month: average(30),
      days: days.map(({ everyday, bills, pending, ...day }) => ({ ...day, spent: dollars(everyday + bills), everyday: dollars(everyday), bills: dollars(bills), pending: dollars(pending) })) };
  }

  // ---- What is left ----

  // What the owner entered that still has to be paid this month, and counts as spending when it comes.
  function stillToCome(rows, items, bills, today, last, say) {
    const month = today.slice(0, 7), held = [];
    for (const item of items) {
      if (item.decision === "cancelled") continue;
      const charges = rows.filter((entry) => entry.items.includes(item)), latest = charges.reduce((most, entry) => !most || entry.date > most.date ? entry : most, null);
      if (latest ? latest.kind !== "expense" : item.kind === "loan") continue;   // a loan payment is not in the limit
      if (item.everyMonths > 1 && !item.nextDate) { say(`${item.name} does not come every month and has no next date, so nothing is kept back for it.`); continue; }
      let due = null, since = `${month}-01`;
      if (item.dueDay || item.nextDate) {
        due = [lastDueDate(item, today), ...commitmentDueDates(item, today, 31)].find((date) => date && date.slice(0, 7) === month && (!item.nextDate || date >= item.nextDate));
        if (!due) continue;
        since = shiftIsoDate(due, -EARLY_DAYS);
      }
      const came = charges.filter((entry) => entry.date >= since), whole = item.amount * 100;
      if (came.some((entry) => entry.cents > whole / 2)) continue;
      const rest = Math.round(whole) - total(came, (entry) => entry.cents);
      if (rest <= 0) continue;
      held.push({ name: item.name, cents: rest, date: due });
      if (due && due < today) say(`${item.name} was due on ${due} and has not come. It is still kept back.`);
    }
    const known = new Set(items.map((item) => normalizeText(item.name)));
    for (const bill of bills) {
      const name = normalizeText(bill.name);
      if (known.has(name)) continue;   // the same thing, entered twice
      if (!bill.dueDay) { say(`${bill.name} has no due day, so nothing is kept back for it.`); continue; }
      const due = `${month}-${String(Math.min(bill.dueDay, Number(last.slice(8)))).padStart(2, "0")}`;
      if (due < today) continue;
      if (rows.some((entry) => entry.date >= shiftIsoDate(due, -EARLY_DAYS) && entry.text.includes(name) && entry.cents > bill.amount * 50)) continue;
      held.push({ name: bill.name, cents: Math.round(bill.amount * 100), date: due });
    }
    return held.sort((a, b) => String(a.date).localeCompare(String(b.date)) || a.name.localeCompare(b.name));
  }

  function buildLeft(base, rows, items, bills, budget, say) {
    const { today } = base, { start, end, daysRemaining } = monthRange(base.now);
    const limit = cents(moneySetting(budget.monthlySpendLimit)), buffer = cents(moneySetting(budget.safetyBuffer)), spent = cents(base.month.headline);
    const waiting = rows.filter((entry) => !entry.posted && entry.kind === "expense" && entry.cents > 0 && entry.date >= start);
    const pending = total(waiting, (entry) => entry.cents), held = stillToCome(rows, items, bills, today, end, say), heldTotal = total(held, (entry) => entry.cents);
    const room = limit - buffer - spent - pending - heldTotal;
    // Today's own purchases belong to today's share, so the amount per day does not shrink while the day goes on.
    const gone = total(rows.filter((entry) => entry.date === today && entry.kind === "expense" && !entry.items.length && (entry.posted || entry.cents > 0)), (entry) => entry.cents);
    const perDay = Math.max(0, Math.floor((room + gone) / daysRemaining));
    return { limit: dollars(limit), buffer: dollars(buffer), spent: dollars(spent), pending: dollars(pending), held: held.map(({ cents: n, ...entry }) => ({ ...entry, amount: dollars(n) })), heldTotal: dollars(heldTotal),
      left: dollars(Math.max(0, room)), over: dollars(Math.max(0, -room)), days: daysRemaining, until: end, perDay: dollars(perDay), today: dollars(gone), leftToday: dollars(perDay - gone) };
  }

  /**
   * records, owner and now  as for figures() in figures.js
   * Each figure has the same form as there. Never show a value without its doubts.
   */
  function pace(records, owner, { now } = {}) {
    const base = prepare(records, owner, { now });
    const { today, transactions, accounts, old, tooMany, accountGaps, unknownSpending, words } = base;
    const settings = isRecord(records["analysis-settings"]) ? records["analysis-settings"] : {}, rawRunway = isRecord(settings.runway) ? settings.runway : {}, budget = isRecord(records["budget-settings"]) ? records["budget-settings"] : {};
    const runway = sanitizeRunway(rawRunway), { items } = runway, bills = sanitizeManualBills(settings.manualBills);
    const dated = transactions.filter((row) => isRealDay(row.date) && row.date <= today), posted = dated.filter((row) => row.status === "posted");
    const latestOf = (list) => list.reduce((most, row) => row.date > most ? row.date : most, "");
    const newest = latestOf(posted), first = posted.reduce((least, row) => row.date < least ? row.date : least, today);
    const yesterday = shiftIsoDate(today, -1), through = newest < yesterday ? newest : yesterday;
    const unknown = [...unknownSpending, ...(unknownSpending.length || newest ? [] : ["No posted transaction is here."])];
    const ended = newest && daysBetween(newest, today) > RECORDS_OLD_DAYS ? [`The records end on ${newest}.`] : [];
    const unknownLeft = [...unknown, ...ended, ...limitGaps(budget.monthlySpendLimit)];

    let rate = null, daily = null, left = null, rateDoubts = [], dayDoubts = [];
    const leftDoubts = [], always = [...old, ...tooMany, ...accountGaps.filter((entry) => entry.kind === "monthly_card")];
    if (!unknown.length) {
      const compared = monthsBefore(through, COMPARED_MONTHS + 1), from = [shiftIsoDate(today, -400), compared].sort()[0], rows = readRows(base, items, from);
      const guesses = (since) => base.guessed({ start: since, end: today }).map((entry) => issue(entry.kind, entry.text.replace("Includes", "Leaves out")));
      const mixed = items.filter((item) => item.match && isTooGeneral(normalizeText(item.match)) && severalMerchants(rows.filter((entry) => entry.items.includes(item) && entry.date >= compared).map((entry) => entry.row), normalizeText(item.match)))
        .map((item) => issue("commitment", `The text to find ${item.name} by fits charges of more than one merchant, so some everyday spending may count as this commitment.`));
      const built = buildRunRate(rows, words, through, first), start = built.value.months[0].from;
      rate = { ...built.value, entered: String(rawRunway.monthlyIncome ?? "").trim() === "" ? null : runway.monthlyIncome };
      const late = [...firstRows(posted)].filter(([, day]) => day > start).map(([id, day]) => issue("new_account", `${accounts.find((account) => account.id === id)?.name || "An account"} has rows only since ${day}, so the months before can be too low.`));
      rateDoubts = [...always, ...guesses(start), ...mixed, ...runRateDoubts(base, built.latest, rows, items, rawRunway), ...late, ...spendingDoubts(transactions, accounts, { start, end: today })];
      daily = buildDaily(rows, through, latestOf(dated.filter((row) => row.status === "posted" || row.status === "pending")), first, today);
      const shown = daily.days[0].date;
      dayDoubts = [...always, ...guesses(shown), ...mixed, ...spendingDoubts(transactions, accounts, { start: shown, end: today })];
      if (!unknownLeft.length) {
        left = buildLeft(base, rows, items, bills, budget, (text) => leftDoubts.push(issue("commitment", text)));
        leftDoubts.push(...mixed, ...lostRows(rawRunway.items, items.length, "commitment"), ...lostRows(settings.manualBills, bills.length, "bill"), ...budgetDoubts({ safetyBuffer: budget.safetyBuffer }, base.settings),
          ...base.monthDoubts.filter((entry) => entry.kind !== "pending"));   // these are taken off here
      }
    }
    return { today, missing: base.lacks,
      runRate: figure(() => rate, unknown, rateDoubts), daily: figure(() => daily, unknown, dayDoubts), left: figure(() => left, unknownLeft, leftDoubts) };
  }

  return { pace };
}));
