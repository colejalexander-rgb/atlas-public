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
  const RECORD_MONTHS = 24;
  const RATE_MONTHS = 12;
  const SILENT_DAYS = 14;
  const BORROWED_WORDS = /\bloan\b.*\b(?:proceeds|disbursements?|disbursal|funding|advance)\b|\b(?:proceeds|disbursements?|disbursal|funding|advance)\b.*\bloan\b/;
  const SETTLED_DAY = 27;            // every month has it, and no payment on a last day falls on it
  const CARD_WORDS = /\b(?:card payment|credit card|payment thank you)\b/;
  const EITHER_WORDS = /\b(?:autopay payment|e-?payment)\b/;
  const LOAN_WORDS = /\b(?:loan|mortgage)\s+(?:pmt|payments?|repayments?|autopay)\b/;

  const cents = (value) => Math.round(toNumber(value) * 100);
  const dollars = (n) => n / 100;
  const total = (list, of) => list.reduce((sum, entry) => sum + of(entry), 0);

  // The page asks for both figures with the same three things. Held only as long as the records are.
  const ready = new WeakMap();
  function prepared(records, owner, now) {
    const last = isRecord(records) ? ready.get(records) : null;
    if (last && now && last.owner === owner && last.now === now) return last.base;
    const base = prepare(records, owner, { now });
    if (isRecord(records)) ready.set(records, { owner, now, base });
    return base;
  }

  // ---- Every row once ----

  const near = (n, item) => Math.abs(n - item.amount * 100) <= Math.max(SAME_AMOUNT * 100, item.amount * SAME_SHARE * 100);

  // How far a day is from the day a commitment falls due, over the end of a month too. 15 when nobody entered it.
  function daysFromDue(item, date) {
    const due = item.dueDay || Number(item.nextDate.slice(8)), off = Math.abs(due - Number(date.slice(8)));
    return due ? Math.min(off, 30 - Math.min(off, 30)) : 15;
  }

  // What each row is: its cents, its kind, the one commitment it pays, and where it belongs. Money out is positive.
  function readRows(base, items, from) {
    const { older, settings, transactions, accounts, today, words } = base;
    const sought = items.map((item) => ({ item, match: normalizeText(item.match) })).filter(({ match }) => match), paid = new Map(items.map((item) => [item, []]));
    const issuerOf = (text) => words.cardIssuers.find((issuer) => issuer.words.test(text.toLowerCase()))?.name;
    // Money that comes into any other account, such as a loan's own, is the far side of a payment.
    const cash = new Set(accounts.filter((account) => account.type === "depository").map((account) => account.id));
    const cards = accounts.filter((account) => account.subtype === "credit_card"), issuers = new Set(cards.map((account) => issuerOf(`${account.institution || ""} ${account.name || ""}`)));
    // The rows come in order of date, so the newest charge of a commitment is its last.
    const just = (item, start) => paid.get(item).length > 0 && paid.get(item)[paid.get(item).length - 1].date >= start;
    const cameBack = (item, n, start) => { const list = paid.get(item); for (let i = list.length - 1; i >= 0 && list[i].date >= start; i--) if (list[i].cents === -n) return true; return false; };
    // A charge pays one commitment: first one not paid in these days, then one with about this amount, then the nearest day and amount.
    const kindOf = (row) => { const { classification: kind, source } = older.classifyTransaction(row, settings); return { kind, guessed: source === "automatic", pay: source === "setup" && kind === "income" }; };
    const lent = [];   // the loan payments so far
    const best = (fits, n, date, start = shiftIsoDate(date, -EARLY_DAYS)) => fits.length < 2 ? fits[0] || null : fits.map((item) => ({ item, order: [just(item, start) ? 1 : 0, near(n, item) ? 0 : 1, daysFromDue(item, date), Math.abs(n - item.amount * 100)] }))
      .sort((a, b) => { const i = a.order.findIndex((value, at) => value !== b.order[at]); return i < 0 ? 0 : a.order[i] - b.order[i]; })[0].item;
    return transactions.filter((row) => (row.status === "posted" || row.status === "pending") && isRealDay(row.date) && row.date >= from && row.date <= today)
      .map((row) => ({ row, id: row.id, date: row.date, text: transactionText(row), posted: row.status === "posted", cents: cents(row.amount), ...kindOf(row),
        far: cents(row.amount) < 0 && accounts.some((account) => account.id === row.accountId) && !cash.has(row.accountId) && row.accountSubtype !== "credit_card" }))
      .sort((a, b) => a.date.localeCompare(b.date) || b.cents - a.cents).map((entry) => {
        const { row, text, date, cents: n, kind } = entry;
        let item = n > 0 ? best(sought.filter((one) => commitmentMatches(one.item, one.match, n / 100, text)).map((one) => one.item), n, date) : null;
        // The same amount within a month after a commitment's charge is that payment coming back.
        const returned = n < 0 && ["income", "transfer", "debt_payment"].includes(kind) && cash.has(row.accountId)
          ? sought.find((one) => text.includes(one.match) && cameBack(one.item, n, shiftIsoDate(date, -31)))?.item || null : null;
        let where = place({ ...entry, item: item || returned }, words);
        // What the owner or the employer's name says about a row stands.
        // Borrowed money is neither income nor a payment that came back. Only the amount of a payment from the 31 days before is one.
        if (n < 0 && !returned && (where === "loans" && !lent.some((one) => one.cents === -n && one.date >= shiftIsoDate(date, -31)) || where === "in" && entry.guessed && BORROWED_WORDS.test(text))) where = "borrowed";
        if (where === "loans" && n > 0) lent.push({ date, cents: n });
        if (where === "card") item = null;
        if (item) paid.get(item).push({ date, cents: n });
        const issuer = where === "card" && !row.confirmedCardPayment ? issuerOf(text) : null;
        return { ...entry, item, returned: where === "in" ? returned : null, where, away: where === "card" && !row.confirmedCardPayment && (issuer ? !issuers.has(issuer) : !cards.length) };
      });
  }

  // Where a row belongs in a month's money. Null is nowhere, and "unplaced" is a debt payment nobody can tell.
  function place(entry, words) {
    const { row, cents: n, kind, item, far } = entry;
    if (far && kind !== "expense") return null;
    if (kind === "expense") return item ? "bills" : "everyday";
    if (kind === "income") return "in";
    if (kind === "reimbursable") return "work";
    if (kind === "reimbursement_received") return "repaid";
    if (kind === "transfer") return item ? "bills" : null;   // such as a rent paid by transfer
    if (kind !== "debt_payment" || !n) return null;
    if (row.accountSubtype === "credit_card") return n > 0 ? "unplaced" : null;   // below 0 it is the card's side of its own payment
    return debtPayment(entry, words);   // below 0 a payment that came back
  }

  // A payment to a card is not money out, because the purchases are. What could be either is said, never guessed.
  function debtPayment({ row, text, cents: n, item }, words) {
    if (row.confirmedCardPayment) return "card";
    if (row.recognizedLoanPayment) return "loans";
    const card = CARD_WORDS.test(text) || words.cardNames.test(text), loan = LOAN_WORDS.test(text) || words.loanNames.test(text);
    if (card) return loan ? "unplaced" : "card";
    if (loan) return "loans";
    const paysCard = words.cardIssuers.some((entry) => entry.words.test(text)) || words.payments.test(text) || words.paymentCodes.test(text);
    const either = paysCard || words.banks.test(text) || EITHER_WORDS.test(text);
    if (item?.kind === "loan") return near(Math.abs(n), item) || !either ? "loans" : "unplaced";
    if (item) return either ? "unplaced" : "bills";
    if (words.lenders.test(text)) return either ? "unplaced" : "loans";
    return paysCard ? "card" : "unplaced";
  }

  // ---- Run rate ----

  // The last day of a month that holds every fixed day of payment once, also the last day of a month.
  function monthEndingBy(day) { return day === monthEnd(day.slice(0, 7)) || Number(day.slice(8)) <= SETTLED_DAY ? day : `${day.slice(0, 7)}-${SETTLED_DAY}`; }
  function monthsBefore(day, count) {
    const month = addMonthsIso(day.slice(0, 7), -count);
    return day === monthEnd(day.slice(0, 7)) ? monthEnd(month) : `${month}-${day.slice(8)}`;
  }

  // What came in and went out from one day to another, both with it.
  function sumOf(rows, from, to) {
    const sums = { everyday: 0, bills: 0, loans: 0, in: 0, work: 0, repaid: 0, unplaced: 0, card: 0, away: 0, credits: 0, borrowed: 0, lending: 0 };
    for (const { posted, date, where, away, kind, guessed, text, cents: n } of rows) {
      if (!posted || date < from || date > to) continue;
      if (where === "in" && guessed && /\bloan\b/.test(text)) sums.lending += Math.abs(n);
      if (where) sums[where] += ["in", "repaid", "unplaced", "borrowed"].includes(where) ? Math.abs(n) : n;
      if (away) sums.away += Math.abs(n);
      if (kind === "unresolved_credit") sums.credits += Math.abs(n);
    }
    const out = sums.everyday + sums.bills + sums.loans;
    return { from, to, out, net: sums.in - out, ...sums };
  }

  function buildRunRate(rows, last, first) {
    const months = [];
    for (let back = 0; back <= COMPARED_MONTHS; back++) {
      const from = shiftIsoDate(monthsBefore(last, back + 1), 1), to = monthsBefore(last, back);
      if (back && from < first) break;   // the records do not hold the whole of it
      months.push(sumOf(rows, from, to));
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
    return { spans: months, value: { month: shown(latest),
      before: before && { months: before.months, out: dollars(before.out), in: dollars(before.in), net: dollars(before.net) },
      heading: before && { out: heading(latest.out, before.out), in: heading(latest.in, before.in), net: heading(latest.net, before.net) },
      months: months.map(shown).reverse() } };
  }

  // The newest month first. named says how a month is called, and at most `most` of them are named for one cause.
  // In `open`, a month that is not over, a commitment may still come.
  function runRateDoubts(months, rows, items, { named = ({ to }) => `in the month up to ${to}`, most = Infinity, open = null } = {}) {
    const causes = new Map();   // one line for each cause, with the months it is in
    const say = (kind, text, month, what = "") => { if (!causes.has(text)) causes.set(text, { kind, in: [] }); causes.get(text).in.push(`${what ? `${what} ` : ""}${named(month)}`); };
    for (const month of months) {
      const { from, to } = month, money = (key) => moneyText(dollars(month[key]));
      if (month.work || month.repaid) say("work_expenses", "Work expenses are left out", month, `${money("work")} paid and ${money("repaid")} repaid`);
      if (month.unplaced) say("unplaced_payment", "Debt payments that could be for a loan or for a card are not counted", month, money("unplaced"));
      if (month.away) say("card_payment", "Payments to a card that is not here are not counted, and nor are its purchases", month, money("away"));
      if (month.borrowed) say("borrowed", "Money that came in from a lender, borrowed or paid back, is not counted", month, money("borrowed"));
      if (month.lending) say("borrowed", "Money in with the word loan in its text is counted as income", month, money("lending"));
      if (month.credits) say("unresolved_credit", "Card credits are unclassified and not counted", month, money("credits"));
      const inside = rows.filter((entry) => entry.posted && entry.date >= from && entry.date <= to);
      for (const { returned, cents: n } of inside) if (returned) say("returned_payment", `${returned.name} seems to have come back, and that is counted as money in`, month, moneyText(dollars(-n)));
      for (const item of items) {
        const times = payments(inside.filter((entry) => entry.item === item && ["bills", "loans"].includes(entry.where)), item);
        if (item.everyMonths > 1) { if (times) say("commitment", `${item.name} comes every ${item.everyMonths} months, and all of it is counted`, month); }
        else if (times > 1) say("commitment", `${item.name} is counted more than once`, month, `${times} times`);
        else if (!times && month !== open && item.decision !== "cancelled" && item.match && (rows.some((entry) => entry.item === item && entry.date < from) || month === months.find((one) => one !== open) && !(item.nextDate > to))) say("commitment", `${item.name} is not counted, so the money out may be too low`, month);
      }
    }
    return [...causes].map(([text, cause]) => issue(cause.kind, `${text}: ${cause.in.slice(0, most).join(", ")}${cause.in.length > most ? ` and in ${cause.in.length - most} more` : ""}.`));
  }

  // How often a commitment was paid. Charges close together are one payment, made in parts.
  function payments(charges, item) {
    const found = [];
    for (const { date, cents: n } of charges) {
      const last = found[found.length - 1];
      if (last && daysBetween(last.date, date) <= EARLY_DAYS) last.cents += n; else found.push({ date, cents: n });
    }
    // Nearly twice the amount in these days is two payments.
    return total(found, ({ cents: n }) => n > item.amount * 175 ? 2 : n > item.amount * 50 ? 1 : 0);
  }

  // A card that is paid from here and whose purchases are not. The run rate says it for its own months.
  function awayCards(rows, start) {
    const n = total(rows.filter((entry) => entry.away && entry.posted && entry.date >= start), (entry) => Math.abs(entry.cents));
    return n ? [issue("card_payment", `Payments of ${moneyText(dollars(n))} since ${start} went to a card that is not here, so its purchases are missing.`)] : [];
  }

  // Cards whose balance shows purchases that no row does. They are missing from every figure here.
  function cardGaps({ accounts, data, today, plan }, rows) {
    if (!plan.lists.unlistedCards) return [issue("missing_settings", "Which cards leave purchases out of their feed is not known.")];
    const uncertain = [], cards = delayedCardCharges(rows.filter((entry) => entry.posted).map((entry) => entry.row), accounts, data.cardBalanceSnapshots, today, plan.lists.unlistedCards, uncertain);
    return [...cards.map((card) => issue("card_gap", `${card.name}: ${moneyText(card.missing)} of charges since ${card.since} are in its balance, but its purchases were never listed. They are not counted.`)),
      ...[...new Set(uncertain)].map((name) => issue("card_gap", `${name} has too few balances to tell which purchases its feed left out.`))];
  }

  // ---- Each day ----

  function buildDaily(rows, through, newest, first, today) {
    const days = [], byDay = new Map();
    for (let back = SHOWN_DAYS - 1; back >= 0; back--) {
      const date = shiftIsoDate(today, -back), day = { date, everyday: 0, bills: 0, pending: 0, ids: [], waiting: date > newest, before: date < first };
      days.push(day); byDay.set(date, day);
    }
    for (const { id, date, posted, cents: n, kind, item } of rows) {
      const day = kind === "expense" && byDay.get(date);
      if (!day) continue;
      day[!posted ? "pending" : item ? "bills" : "everyday"] += n;
      day.ids.push(id);
    }
    const average = (count) => {
      const from = shiftIsoDate(through, 1 - count);
      if (from < first) return null;   // the records do not reach back that far
      const inside = rows.filter((entry) => entry.posted && entry.where === "everyday" && entry.date >= from && entry.date <= through);
      return { from, to: through, perDay: dollars(Math.round(total(inside, (entry) => entry.cents) / count)) };
    };
    // A day without records is not a day without spending.
    const known = (day, n) => day.waiting || day.before ? null : dollars(n);
    return { through, week: average(7), month: average(30),
      days: days.map(({ everyday, bills, pending, ...day }) => ({ ...day, spent: known(day, everyday + bills), everyday: known(day, everyday), bills: known(day, bills), pending: pending ? dollars(pending) : known(day, 0) })) };
  }

  // ---- What is left ----

  // What the owner entered that still has to be paid this month, and counts as spending when it comes.
  function stillToCome(rows, items, bills, today, last, say) {
    const month = today.slice(0, 7), held = [];
    const dueThisMonth = (item) => [lastDueDate(item, today), ...commitmentDueDates(item, today, 31)].find((date) => date && date.slice(0, 7) === month && (!item.nextDate || date >= item.nextDate)) || null;
    for (const item of items) {
      const ends = item.decision !== "cancelled" ? "" : isRealDay(item.cancelledOn) && item.cancelledOn > today ? item.cancelledOn : today;
      if (ends === today) continue;
      const charges = rows.filter((entry) => entry.item === item && entry.where !== "unplaced"), latest = charges[charges.length - 1];
      if (latest ? latest.kind !== "expense" : item.kind === "loan") continue;   // a loan payment is not in the limit
      if (item.everyMonths > 1 && !item.nextDate) { say(`${item.name} does not come every month and has no next date, so nothing is kept back for it.`); continue; }
      const dated = item.dueDay || item.nextDate, due = dated ? dueThisMonth(item) : null;
      if (dated && !due || ends && due && due >= ends) continue;
      if (!item.match) {   // nothing tells whether it was paid
        const ahead = due && due >= today;
        say(`${item.name} has no text to find it by, so ${ahead ? "it is kept back even if it was paid early" : "nothing is kept back for it"}.`);
        if (ahead) held.push({ name: item.name, cents: Math.round(item.amount * 100), date: due });
        continue;
      }
      const since = due ? shiftIsoDate(due, -EARLY_DAYS) : `${month}-01`, whole = item.amount * 100;
      for (const entry of rows) if (entry.returned === item && entry.date >= since) say(`${moneyText(dollars(-entry.cents))} that looks like ${item.name} coming back is counted as money in, so it still counts as spent.`);
      const came = charges.filter((entry) => entry.date >= since);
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
      const words = (text) => ` ${text.replace(/[^\p{L}\p{N}]+/gu, " ").trim()} `;
      if (rows.some((entry) => entry.date >= shiftIsoDate(due, -EARLY_DAYS) && words(entry.text).includes(words(name)) && entry.cents > bill.amount * 50)) continue;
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
    const gone = total(rows.filter((entry) => entry.date === today && entry.kind === "expense" && !entry.item && (entry.posted || entry.cents > 0)), (entry) => entry.cents);
    const perDay = room > 0 ? Math.max(0, Math.floor((room + gone) / daysRemaining)) : 0;
    return { limit: dollars(limit), buffer: dollars(buffer), spent: dollars(spent), pending: dollars(pending), held: held.map(({ cents: n, ...entry }) => ({ ...entry, amount: dollars(n) })), heldTotal: dollars(heldTotal),
      left: dollars(Math.max(0, room)), over: dollars(Math.max(0, -room)), days: daysRemaining, until: end, perDay: dollars(perDay), today: dollars(gone), leftToday: room > 0 ? dollars(perDay - gone) : 0 };
  }

  /**
   * records, owner and now  as for figures() in figures.js
   * Each figure has the same form as there. Never show a value without its doubts.
   */
  function pace(records, owner, { now } = {}) {
    const base = prepared(records, owner, now);
    const { today, transactions, accounts, old, tooMany, accountGaps, unknownSpending } = base;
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
      const last = monthEndingBy(through), compared = monthsBefore(last, COMPARED_MONTHS + 1), from = [shiftIsoDate(today, -400), compared].sort()[0], rows = readRows(base, items, from);
      const guesses = (since) => base.guessed({ start: since, end: today }).map((entry) => issue(entry.kind, entry.text.replace("Includes", "Leaves out")));
      const mixed = items.filter((item) => item.match && isTooGeneral(normalizeText(item.match)) && severalMerchants(rows.filter((entry) => entry.item === item && entry.date >= compared).map((entry) => entry.row), normalizeText(item.match)))
        .map((item) => issue("commitment", `The text to find ${item.name} by fits charges of more than one merchant, so some everyday spending may count as this commitment.`));
      const built = buildRunRate(rows, last, first), gaps = cardGaps(base, rows), start = built.value.months[0].from;
      rate = { through, ...built.value, entered: String(rawRunway.monthlyIncome ?? "").trim() === "" ? null : runway.monthlyIncome };
      const late = [...firstRows(posted)].filter(([, day]) => day > start).map(([id, day]) => issue("new_account", `${accounts.find((account) => account.id === id)?.name || "An account"} has rows only since ${day}, so the months before can be too low.`));
      rateDoubts = [...always, ...guesses(start), ...mixed, ...gaps, ...runRateDoubts(built.spans, rows, items), ...lostRows(rawRunway.items, items.length, "commitment"), ...late, ...spendingDoubts(transactions, accounts, { start, end: today })];
      daily = buildDaily(rows, through, latestOf(dated.filter((row) => row.status === "posted" || row.status === "pending")), first, today);
      const shown = daily.days[0].date;
      dayDoubts = [...always, ...guesses(shown), ...mixed, ...gaps, ...awayCards(rows, shown), ...spendingDoubts(transactions, accounts, { start: shown, end: today })];
      if (!unknownLeft.length) {
        left = buildLeft(base, rows, items, bills, budget, (text) => leftDoubts.push(issue("commitment", text)));
        leftDoubts.push(...mixed, ...gaps, ...awayCards(rows, shown), ...lostRows(rawRunway.items, items.length, "commitment"), ...lostRows(settings.manualBills, bills.length, "bill"), ...budgetDoubts({ safetyBuffer: budget.safetyBuffer }, base.settings),
          ...base.monthDoubts.filter((entry) => entry.kind !== "pending"));   // these are taken off here
      }
    }
    return { today, missing: base.lacks,
      runRate: figure(() => rate, unknown, rateDoubts), daily: figure(() => daily, unknown, dayDoubts), left: figure(() => left, unknownLeft, leftDoubts) };
  }

  // ---- Month by month (FIN-10) ----

  // The share of the money in that was kept, in tenths of a percent.
  const shareKept = (into, net) => into > 0 ? Math.sign(net) * Math.round(Math.abs(net) / into * 1000) / 10 : null;

  // Why a month cannot be judged, or "" for a whole one. In a month without one row the records have a hole, and nobody
  // knows where in the months beside it the hole starts and ends. An account can have rows only from later on: then its pay
  // or its purchases are missing before that, and what the other accounts show is weighed to tell.
  function gapsOf(months, rows, started, cards) {
    const posted = rows.filter((entry) => entry.posted), empty = months.map((one) => !posted.some((entry) => entry.date >= one.from && entry.date <= one.to));
    const brought = new Map(), sum = (list) => total(list, (entry) => Math.abs(entry.cents));
    for (const entry of posted) if (entry.where === "in") {
      const { row: { accountId: id }, date } = entry, of = brought.get(id) || brought.set(id, { all: 0, pay: false, by: new Map() }).get(id), n = Math.abs(entry.cents);
      of.all += n; of.pay ||= entry.pay; of.by.set(date.slice(0, 7), (of.by.get(date.slice(0, 7)) || 0) + n);
    }
    const all = total([...brought.values()], (of) => of.all), middle = (list) => list.sort((x, y) => x - y)[Math.floor((list.length - 1) / 2)];
    // An account that brings a tenth or more of the money in, in two months at least or as pay by the employer's name. One gift is no pay.
    const payers = [...brought].filter(([, of]) => of.all * 10 >= all && (of.pay || of.by.size > 1)).map(([id, of]) => ({ id, day: started.get(id), monthly: middle([...of.by.values()]) }));
    return months.map((one, i) => {
      if (empty[i]) return "empty";
      if (empty[i - 1] || empty[i + 1]) return "beside";
      const inside = posted.filter((entry) => entry.date >= one.from && entry.date <= one.to), late = payers.filter(({ day }) => day > one.from);
      const others = sum(inside.filter((entry) => entry.where === "in" && !late.some(({ id }) => id === entry.row.accountId)));
      if (late.some(({ monthly }) => others * 2 < monthly)) return "unpaid";
      // Payments to cards that are much more than the cards here bought, while a card has rows only from later on.
      const paid = sum(inside.filter((entry) => entry.where === "card" && !entry.away && entry.cents > 0)), bought = sum(inside.filter((entry) => cards.has(entry.row.accountId) && !["debt_payment", "transfer"].includes(entry.kind) && entry.cents > 0));
      return [...cards].some((id) => started.get(id) > one.from) && bought * 2 < paid ? "unbought" : "";
    });
  }

  function buildRecord(rows, first, newest, today, started, cards) {
    const months = [], startsAt = first.slice(8) === "01" ? first.slice(0, 7) : addMonthsIso(first.slice(0, 7), 1);
    const over = newest === monthEnd(newest.slice(0, 7)) && newest < today;   // a day that is not over can still bring something
    let month = over ? newest.slice(0, 7) : addMonthsIso(newest.slice(0, 7), -1);
    for (; months.length <= RECORD_MONTHS && month >= startsAt; month = addMonthsIso(month, -1)) months.push(sumOf(rows, `${month}-01`, monthEnd(month)));
    // One month more is looked at than is shown, for a hole beside the oldest.
    const why = gapsOf(months, rows, started, cards), cut = months.length > RECORD_MONTHS, held = months.map((one, i) => ({ ...one, why: why[i] })).slice(0, RECORD_MONTHS);
    const last = held.filter((one) => !one.why).slice(0, RATE_MONTHS), into = total(last, (one) => one.in), out = total(last, (one) => one.out);
    const shown = ({ from, to, in: came, out: went, net, why: gap }) => ({ month: from.slice(0, 7), from, to, in: gap === "empty" || gap === "unpaid" ? null : dollars(came), out: gap === "empty" || gap === "unbought" ? null : dollars(went), kept: ["empty", "unpaid", "unbought"].includes(gap) ? null : dollars(net) });
    const open = over ? null : sumOf(rows, [`${newest.slice(0, 7)}-01`, first].sort()[1], newest);
    return { spans: held, open, value: { starts: first, cut, together: { months: last.length, from: last.length ? last[last.length - 1].from : null, in: dollars(into), out: dollars(out), kept: dollars(into - out), rate: shareKept(into, into - out) },
      soFar: open && open.from.slice(8) === "01" ? shown(open) : null,
      months: held.map((one) => ({ ...shown(one), why: one.why, rate: one.why ? null : shareKept(one.in, one.net) })).reverse() } };
  }

  // A long run of days without one row inside a month can be a hole in the records.
  function silentRuns(days, months) {
    const found = [];
    for (let i = 1; i < days.length; i++) {
      const from = shiftIsoDate(days[i - 1], 1), to = shiftIsoDate(days[i], -1);
      if (daysBetween(days[i - 1], days[i]) > SILENT_DAYS && months.some((one) => from <= one.to && to >= one.from) && !months.some((one) => one.why === "empty" && from <= one.to && to >= one.from)) found.push(`from ${from} to ${to}`);
    }
    return found.length ? [issue("silent_days", `No posted transaction is here ${found.slice(-3).reverse().join(", ")}${found.length > 3 ? ` and ${found.length - 3} more times` : ""}.`)] : [];
  }

  /** The record by month. The same three things as pace(), and one figure of the same form. */
  function record(records, owner, { now } = {}) {
    const base = prepared(records, owner, now);
    const { today, transactions, accounts, old, tooMany, accountGaps, unknownSpending } = base;
    const settings = isRecord(records["analysis-settings"]) ? records["analysis-settings"] : {}, rawItems = isRecord(settings.runway) ? settings.runway.items : undefined;
    const { items } = sanitizeRunway(isRecord(settings.runway) ? settings.runway : {});
    const posted = transactions.filter((row) => row.status === "posted" && isRealDay(row.date) && row.date <= today), dates = posted.map((row) => row.date).sort();
    const first = dates[0], newest = dates[dates.length - 1], unknown = [...unknownSpending, ...(unknownSpending.length || newest ? [] : ["No posted transaction is here."])];
    let value = null, doubts = [];
    if (!unknown.length) {
      const rows = readRows(base, items, first), started = firstRows(posted), cards = new Set(accounts.filter((account) => account.subtype === "credit_card" && started.has(account.id)).map((account) => account.id));
      const built = buildRecord(rows, first, newest, today, started, cards);
      if (!built.value.together.months) unknown.push(built.spans.some((one) => one.why !== "empty") ? `The records start on ${first}, and in every month since then a part can be missing.` : `The records start on ${first} and hold no whole month yet.`);
      else {
        value = built.value;
        const start = built.spans[built.spans.length - 1].from, spans = [...(value.soFar ? [built.open] : []), ...built.spans];
        const late = [...started].filter(([, day]) => day > start).map(([id, day]) => issue("new_account", `${accounts.find((account) => account.id === id)?.name || "An account"} has rows only since ${day}, so money in and money out before that can be missing, and the rate can be far off.`));
        const mixed = items.filter((item) => item.match && isTooGeneral(normalizeText(item.match)) && severalMerchants(rows.filter((entry) => entry.item === item && entry.date >= start).map((entry) => entry.row), normalizeText(item.match)))
          .map((item) => issue("commitment", `The text to find ${item.name} by fits charges of more than one merchant, so some everyday spending may count as this commitment.`));
        doubts = [...old, ...tooMany, ...accountGaps.filter((entry) => entry.kind === "monthly_card"), ...base.guessed({ start, end: today }).map((entry) => issue(entry.kind, entry.text.replace("Includes", "Leaves out"))), ...mixed, ...cardGaps(base, rows),
          ...recordDoubts(spans, value.soFar ? built.open : null, rows, items), ...silentRuns([...new Set(dates)], spans), ...lostRows(rawItems, items.length, "commitment"), ...late, ...spendingDoubts(transactions, accounts, { start, end: today })];
      }
    }
    return { today, missing: base.lacks, record: figure(() => value, unknown, doubts) };
  }

  function recordDoubts(spans, open, rows, items) {
    const named = ({ from }) => `in ${from.slice(0, 7)}`, holes = spans.filter((month) => month.why === "empty").map((month) => month.from.slice(0, 7));
    return [...(holes.length ? [issue("empty_period", `No posted transaction is in ${holes.join(", ")}. The months beside are not counted as whole.`)] : []), ...runRateDoubts(spans.filter((month) => month.why !== "empty"), rows, items, { named, most: 3, open })];
  }

  // loans.js starts from the same reading of the records.
  return { pace, record, parts: { prepared } };
}));
