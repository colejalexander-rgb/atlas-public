// FIN-03. Bills, budget, missed payments and how long the cash lasts, worked out from the finance records.
// The arithmetic is the older finance app's own, so rounding and order stay equal. figures.js reads the records and
// settings first, and has to be loaded before this file. What each figure needs is in PLAN.md.
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory(require("./figures.js"));
  else root.FinancePlan = factory(root.FinanceFigures);
}(typeof globalThis === "object" ? globalThis : this, (figuresModule) => {
  "use strict";
  const { prepare, figure, issue, spendingDoubts, accountBalance, summarizeAccountTotals, sanitizeSettings, moneySetting, monthRange, localIsoDate, isoDate, shiftIsoDate, addMonthsIso, daysBetween,
    isIsoDate, isRealDay, isAmount, isRecord, isTooGeneral, EVERYDAY, toNumber, roundCents, sumCents, moneyText, normalizeText, transactionText, merchantKey, creditCardDebt, DEFAULT_EXPENSE_CATEGORY_DEFINITIONS } = figuresModule.parts;

  const NEEDS_BUDGET_CATEGORIES = ["housing", "utilities", "groceries", "transportation", "car", "insurance", "subscriptions", "health", "fees_interest"];
  const COMMITMENT_KINDS = ["housing", "bill", "loan", "subscription"];
  const COMMITMENT_DECISIONS = ["keep", "cancel", "cancelled"];
  const DUE_DAYS = 14;
  const BILL_WINDOW_DAYS = 62;
  const BILL_MIN_GAP_DAYS = 20;
  const RUNWAY_HORIZON_DAYS = 730;
  const RUNWAY_EVERYDAY_MONTHS = 3;
  const COMMITMENT_UNSEEN_DAYS = 40;
  const STATEMENT_ACCOUNT_STALE_DAYS = 45;
  const CARD_GAP_DAYS = 45;
  const EARLY_DAYS = 10;              // a charge this long before its day still pays for it
  const SAME_SHARE = 0.05;            // how far the last charge may be from the amount entered: this share of it,
  const OFTEN_DAYS = 25;              // payments closer together than this, for each month entered, come more often
  const SAME_AMOUNT = 25;             // or this much, whichever is more
  const NEVER_BILLS = /\b(?:atm|epayment|e payment|interest charge)\b/;   // plan.neverBills adds the owner's own

  const blank = (value) => value === undefined || value === null || String(value).trim() === "";
  const some = (list, kind, text) => list.length ? [issue(kind, `${list.length} ${text}`)] : [];
  const monthEnd = (month) => isoDate(new Date(Date.UTC(Number(month.slice(0, 4)), Number(month.slice(5, 7)), 0)));
  const billAmountsSimilar = (left, right) => Math.abs(left - right) <= Math.max(10, Math.max(left, right) * 0.2);

  // As the older app's patterns take "(...)" out, but in one pass. Those need minutes for a long row of brackets.
  function withoutBrackets(text, spaceBefore) {
    const lineEnd = /[\n\r\u2028\u2029]/g;
    let out = "", from = 0, close = -1, line = -1;
    for (let open = text.indexOf("("); open >= 0; open = text.indexOf("(", Math.max(open + 1, from))) {
      if (close < open) close = text.indexOf(")", open);
      if (close < 0) break;
      if (line < open) { lineEnd.lastIndex = open; line = lineEnd.exec(text)?.index ?? Infinity; }
      if (line < close) continue;   // a pair does not run over the end of a line
      const piece = text.slice(from, open);
      out += spaceBefore ? piece.trimEnd() : piece;
      from = close + 1;
    }
    return out + text.slice(from);
  }
  const compactName = (value) => withoutBrackets(normalizeText(value)).replace(/[^a-z0-9]/g, "");

  // ---- What the owner entered ----

  function sanitizeManualBills(rawBills) {
    if (!Array.isArray(rawBills)) return [];
    const bills = [];
    for (const entry of rawBills.slice(0, 100)) {
      const name = String(entry?.name || "").replace(/\s+/g, " ").trim().slice(0, 80);
      const amount = roundCents(toNumber(entry?.amount));
      if (!name || !(amount > 0)) continue;
      const dueDay = Math.round(toNumber(entry?.dueDay));
      bills.push({
        id: String(entry?.id || `bill-${bills.length}`).slice(0, 100),
        name,
        amount,
        dueDay: dueDay >= 1 && dueDay <= 31 ? dueDay : null
      });
    }
    return bills;
  }

  function sanitizeDismissedBills(rawKeys) {
    if (!Array.isArray(rawKeys)) return new Set();
    return new Set(rawKeys.slice(0, 300).map((entry) => normalizeText(entry).slice(0, 120)).filter(Boolean));
  }

  function sanitizeRunway(raw) {
    const value = raw && typeof raw === "object" ? raw : {};
    const text = (entry, limit) => String(entry || "").replace(/\s+/g, " ").trim().slice(0, limit);
    const date = (entry) => isIsoDate(entry) ? String(entry).slice(0, 10) : "";
    const written = new Map();   // each commitment as it was entered
    const items = [];
    for (const entry of (Array.isArray(value.items) ? value.items : []).slice(0, 100)) {
      const name = text(entry?.name, 80);
      const amount = roundCents(toNumber(entry?.amount));
      if (!name || !(amount > 0) || amount > 1000000) continue;
      const id = text(entry?.id, 100) || `item-${items.length}`;
      if (written.has(id)) continue;
      written.set(id, entry);
      const day = Math.round(toNumber(entry?.dueDay));
      const every = Math.round(toNumber(entry?.everyMonths));
      items.push({
        id, name, amount,
        kind: COMMITMENT_KINDS.includes(entry?.kind) ? entry.kind : "bill",
        everyMonths: every >= 1 && every <= 24 ? every : 1,
        dueDay: day >= 1 && day <= 31 ? day : null,
        nextDate: date(entry?.nextDate),
        decision: COMMITMENT_DECISIONS.includes(entry?.decision) ? entry.decision : "keep",
        cancelledOn: date(entry?.cancelledOn),
        match: text(entry?.match, 120),
        matchAmount: entry?.matchAmount === true,
        paidFrom: text(entry?.paidFrom, 60),
        note: text(entry?.note, 300)
      });
    }
    const everyday = value.everydayMonthly;
    const hasEveryday = everyday !== null && everyday !== undefined && everyday !== "" && Number.isFinite(Number(everyday)) && Number(everyday) >= 0;
    return {
      payEndedOn: date(value.payEndedOn),
      monthlyIncome: Math.max(0, roundCents(toNumber(value.monthlyIncome))),
      everydayMonthly: hasEveryday ? roundCents(Number(everyday)) : null,
      items,
      written,
      checks: (Array.isArray(value.checks) ? value.checks : []).slice(0, 50).flatMap((entry, index) => {
        const body = text(entry?.text, 400);
        return body ? [{ id: text(entry?.id, 100) || `check-${index}`, text: body, done: entry?.done === true }] : [];
      })
    };
  }

  // ---- Bills ----

  function looksBillLike(older, transaction, billWords) {
    if (older.automaticSpendingType(transaction) === "non_discretionary") return true;
    const category = older.automaticExpenseCategory(transaction, DEFAULT_EXPENSE_CATEGORY_DEFINITIONS);
    if (["housing", "utilities", "insurance", "subscriptions"].includes(category)) return true;
    const text = transactionText(transaction);
    return /\b(?:loan|lease|leasing|membership|monthly)\b/.test(text) || Boolean(billWords?.test(text));
  }

  // The older app takes the UTC day here, and the local day everywhere else.
  const billWindowStart = (now) => shiftIsoDate(isoDate(now), -BILL_WINDOW_DAYS);

  function detectRecurringBills(older, transactions, settings, { now, dismissed, manual, billWords }) {
    const windowStart = billWindowStart(now);
    const learnedCategories = older.buildLearnedCategoryRules(transactions, settings);
    const categoryOf = (transaction) => older.classifyExpenseCategoryLearned(transaction, settings, learnedCategories).classification;

    const groups = new Map();
    for (const transaction of transactions) {
      const amount = toNumber(transaction.amount);
      if (!(amount > 0) || transaction.status === "pending") continue;
      if (!isRealDay(transaction.date) || transaction.date < windowStart) continue;
      const classification = older.classifyTransaction(transaction, settings).classification;
      if (classification !== "expense" && classification !== "debt_payment") continue;
      const key = merchantKey(transaction);
      if (!key || dismissed.has(key.trim())) continue;   // cut at 120 characters it can end in a space, and a stored one never does
      const group = groups.get(key) || [];
      group.push({
        key,
        date: transaction.date,
        day: Date.parse(`${transaction.date}T00:00:00Z`) / 86400000,
        amount: roundCents(amount),
        name: String(transaction.counterparty || transaction.description || key).replace(/\s+/g, " ").trim().slice(0, 60),
        transaction
      });
      groups.set(key, group);
    }

    const detected = [];
    const suggestions = [];
    for (const group of groups.values()) {
      group.sort((a, b) => a.date.localeCompare(b.date));
      const latest = group[group.length - 1];
      let match = null;
      // The newest charge with one like it at least 20 days before. The nearest such one gives the gap.
      for (let later = group.length - 1, near = later - 1; later >= 1 && !match; later--) {
        near = Math.min(near, later - 1);
        while (near >= 0 && group[later].day - group[near].day < BILL_MIN_GAP_DAYS) near--;
        for (let earlier = near; earlier >= 0; earlier--) {
          if (billAmountsSimilar(group[earlier].amount, group[later].amount)) {
            match = { entry: group[later], gapDays: group[later].day - group[earlier].day };
            break;
          }
        }
      }
      if (match) {
        detected.push({
          key: latest.key,
          name: match.entry.name,
          amount: match.entry.amount,
          category: categoryOf(match.entry.transaction),
          occurrences: group.length,
          lastDate: match.entry.date,
          nextDate: shiftIsoDate(match.entry.date, match.gapDays),
          gapDays: match.gapDays,
          source: "detected"
        });
      } else if (looksBillLike(older, latest.transaction, billWords)) {
        suggestions.push({
          key: latest.key,
          name: latest.name,
          amount: latest.amount,
          category: categoryOf(latest.transaction),
          lastDate: latest.date,
          source: "suggestion"
        });
      }
    }

    detected.sort((a, b) => b.amount - a.amount);
    suggestions.sort((a, b) => b.amount - a.amount);
    const monthlyTotal = roundCents(
      detected.reduce((sum, bill) => sum + bill.amount, 0) +
      manual.reduce((sum, bill) => sum + bill.amount, 0)
    );
    return { detected, suggestions: suggestions.slice(0, 8), manual, monthlyTotal };
  }

  // The next time this day of the month comes, today included. Day 31 is the last day of a shorter month.
  function manualBillNextDate(dueDay, today) {
    if (!dueDay) return null;
    const inMonth = (month) => `${month}-${String(Math.min(dueDay, Number(monthEnd(month).slice(8, 10)))).padStart(2, "0")}`;
    const month = today.slice(0, 7), first = inMonth(month);
    return first >= today ? first : inMonth(addMonthsIso(month, 1));
  }

  function upcomingBills({ manual, detected }, today) {
    const horizon = shiftIsoDate(today, DUE_DAYS);
    return [
      ...manual.map((bill) => ({ name: bill.name, amount: bill.amount, date: manualBillNextDate(bill.dueDay, today) })),
      ...detected.map((bill) => ({ name: bill.name, amount: bill.amount, date: bill.nextDate }))
    ].filter((bill) => bill.date && bill.date >= today && bill.date <= horizon)
      .sort((a, b) => a.date.localeCompare(b.date) || a.name.localeCompare(b.name));
  }

  // ---- Budget ----

  function buildBudgetReport(older, transactions, rawBudget, settings, now, spendingAdjustments) {
    const raw = isRecord(rawBudget) ? rawBudget : {};
    const limits = new Map(settings.expenseCategories.map(({ id }) => [id, moneySetting(isRecord(raw.categoryBudgets) && Object.hasOwn(raw.categoryBudgets, id) ? raw.categoryBudgets[id] : 0)]));
    const monthlySpendLimit = moneySetting(raw.monthlySpendLimit), safetyBuffer = moneySetting(raw.safetyBuffer);
    const range = monthRange(now);
    const actual = older.analyzeTransactions(transactions, { ...settings, rollingDays: range.elapsedDays }, now, spendingAdjustments, []);
    const categoryRows = settings.expenseCategories.map(({ id: category, label }) => {
      const limit = limits.get(category);
      const spent = roundCents(actual.categories[category] || 0);
      const plannedToDate = limit ? roundCents(limit * range.elapsedDays / range.daysInMonth) : 0;
      return { category, label, limit, spent, plannedToDate, variance: roundCents(spent - plannedToDate), remaining: roundCents(limit - spent) };
    }).filter((row) => row.limit || row.spent);

    const needsBudget = roundCents(NEEDS_BUDGET_CATEGORIES.reduce((sum, category) => sum + (limits.get(category) || 0), 0));
    const remainingNeedsReserve = roundCents(Math.max(0, needsBudget - actual.totals.nonDiscretionary));
    const monthlyRemaining = roundCents(monthlySpendLimit - actual.totals.spending - safetyBuffer);
    const safeDiscretionaryThisMonth = roundCents(Math.max(0, monthlyRemaining - remainingNeedsReserve));
    const safeDiscretionaryThisWeek = roundCents(safeDiscretionaryThisMonth * range.daysRemainingThisWeek / range.daysRemaining);
    const plannedToDate = roundCents(monthlySpendLimit * range.elapsedDays / range.daysInMonth);
    const totalCategoryBudgets = roundCents([...limits.values()].reduce((sum, amount) => sum + amount, 0));
    return {
      range,
      monthlySpendLimit,
      safetyBuffer,
      spent: actual.totals.spending,
      monthlyRemaining,
      safeDiscretionaryThisMonth,
      safeDiscretionaryThisWeek,
      plannedToDate,
      paceVariance: roundCents(actual.totals.spending - plannedToDate),
      needsBudget,
      remainingNeedsReserve,
      totalCategoryBudgets,
      unallocated: roundCents(monthlySpendLimit - safetyBuffer - totalCategoryBudgets),
      categoryRows
    };
  }

  // ---- Runway ----

  function commitmentMatches(item, match, amount, text) {
    if (!match || !(amount > 0) || !text.includes(match)) return false;
    return !item.matchAmount || Math.abs(amount - item.amount) <= Math.max(0.25, item.amount * 0.03);
  }

  function commitmentDueDates(item, today, days) {
    const end = shiftIsoDate(today, days);
    const anchor = item.nextDate || "";
    const day = item.dueDay || (anchor ? Number(anchor.slice(8, 10)) : 1);
    const dates = [];
    let month = today.slice(0, 7);
    if (item.everyMonths > 1 && anchor) {
      month = anchor.slice(0, 7);
      while (month < today.slice(0, 7)) month = addMonthsIso(month, item.everyMonths);
    }
    for (; `${month}-01` <= end; month = addMonthsIso(month, item.everyMonths)) {
      const last = Number(monthEnd(month).slice(8, 10));
      const due = `${month}-${String(Math.min(day, last)).padStart(2, "0")}`;
      if (due > today && due <= end && (!anchor || due >= anchor)) dates.push(due);
    }
    return dates;
  }

  // The last day it fell due, today included. Null if nobody entered when that is.
  function lastDueDate(item, today) {
    if (item.everyMonths > 1 && !item.nextDate || !item.dueDay && !item.nextDate) return null;
    const count = (month) => Number(month.slice(0, 4)) * 12 + Number(month.slice(5, 7)), day = item.dueDay || Number(item.nextDate.slice(8, 10));
    const dayOf = (month) => `${month}-${String(Math.min(day, Number(monthEnd(month).slice(8, 10)))).padStart(2, "0")}`;
    const now = today.slice(0, 7), ahead = count((item.nextDate || today).slice(0, 7)) - count(now), since = ((-ahead % item.everyMonths) + item.everyMonths) % item.everyMonths;
    const due = dayOf(addMonthsIso(now, -since));
    return due <= today ? due : dayOf(addMonthsIso(now, -since - item.everyMonths));
  }

  // In how many of these months it falls due. Without a next date, the most it can be.
  function dueMonths(item, months) {
    if (item.everyMonths > 1 && !item.nextDate) return Math.ceil(months.length / item.everyMonths);
    const count = (month) => Number(month.slice(0, 4)) * 12 + Number(month.slice(5, 7));
    return months.filter((month) => (count(month) - count(item.nextDate || month)) % item.everyMonths === 0).length;
  }

  // Whether its last payments came clearly closer together than the months entered. charges are in order of date.
  function comesMoreOften(item, charges) {
    if (item.everyMonths < 2) return false;
    const days = [];
    for (const charge of charges) if (toNumber(charge.amount) > item.amount / 2 && (!days.length || daysBetween(days[days.length - 1], charge.date) > EARLY_DAYS)) days.push(charge.date);
    const last = days.slice(-3);
    return last.length > 1 && last.slice(1).every((date, i) => daysBetween(last[i], date) < OFTEN_DAYS * item.everyMonths);
  }

  // Whether these charges have names that cannot be one merchant's. A name of which nothing is left is one of its own.
  function severalMerchants(charges, match) {
    const common = new Set([...EVERYDAY, "pmt", "pymt", "epay", "epayment", "ach", ...match.split(" ")]);
    const names = [...new Set(charges.map((charge) => merchantKey(charge)))].map((key) => new Set(key.split(" ").filter((word) => !common.has(word)))).sort((a, b) => a.size - b.size);
    return names.slice(1).some((name, i) => !names[i].size && name.size || [...names[i]].some((word) => !name.has(word)));
  }

  function projectRunway(startingCash, items, everydayMonthly, monthlyIncome, today, days = RUNWAY_HORIZON_DAYS) {
    const due = new Map();
    for (const item of items) for (const date of commitmentDueDates(item, today, days)) due.set(date, (due.get(date) || 0) + item.amount);
    const daily = (monthlyIncome - everydayMonthly) * 12 / 365;
    const points = [{ date: today, balance: roundCents(startingCash) }];
    let balance = startingCash, runsOutOn = balance <= 0 ? today : null;
    for (let index = 1; index <= days && !runsOutOn; index++) {
      const date = shiftIsoDate(today, index);
      balance += daily - (due.get(date) || 0);
      if (balance <= 0) runsOutOn = date;
      points.push({ date, balance: roundCents(balance) });
    }
    return { points, runsOutOn, daysLeft: runsOutOn ? daysBetween(today, runsOutOn) : null };
  }

  // A card whose feed can leave purchases out. Its balance tells how much was charged, its rows how much was listed.
  function delayedCardCharges(transactions, accounts, snapshots, today, unlistedCards, uncertain) {
    const compact = new Map();
    const described = (transaction) => compact.get(transaction) ?? compact.set(transaction, compactName(transaction.description)).get(transaction);
    return accounts.flatMap((account) => {
      if (account.subtype !== "credit_card" || !unlistedCards.test(String(account.institution || "").toLowerCase())) return [];
      const issuer = compactName(account.institution);
      const earliest = shiftIsoDate(today, -100);
      const start = (Array.isArray(snapshots) ? snapshots : []).filter((entry) => entry?.accountId === account.id && isIsoDate(entry.providerBalanceDate) && entry.providerBalanceDate >= earliest && entry.providerBalanceDate < today)
        .sort((a, b) => a.providerBalanceDate.localeCompare(b.providerBalanceDate))[0];
      const days = start ? daysBetween(start.providerBalanceDate, today) : 0;
      if (!issuer || days < CARD_GAP_DAYS) { uncertain.push(account.name || "Card"); return []; }
      const within = transactions.filter((transaction) => transaction.date > start.providerBalanceDate && transaction.date <= today && toNumber(transaction.amount) > 0);
      const total = (list) => sumCents(list.map((transaction) => toNumber(transaction.amount)));
      const payments = total(within.filter((transaction) => transaction.accountId !== account.id && described(transaction).includes(issuer)));
      const itemized = total(within.filter((transaction) => transaction.accountId === account.id));
      if (!isAmount(start.rawBalance) || !isAmount(account.ledger)) uncertain.push(account.name || "Card");
      const charges = creditCardDebt(account) - Math.max(0, -toNumber(start.rawBalance)) + payments;
      if (charges - itemized < 1) return [];
      return [{ accountId: account.id, name: withoutBrackets(String(account.institution), true), issuer, since: start.providerBalanceDate, days,
        charges: roundCents(charges), itemized, missing: roundCents(charges - itemized), monthly: roundCents(charges * 365 / 12 / days) }];
    });
  }

  function firstRows(rows) {
    const first = new Map();
    for (const { accountId, date } of rows) if (!first.has(accountId) || date < first.get(accountId)) first.set(accountId, date);
    return first;
  }

  /** The three cases of a runway that buildRunway() gave, with this monthly income instead. */
  function runwayWith({ today, freeCash, items, everyday }, monthlyIncome) {
    const active = items.filter((item) => item.decision !== "cancelled"), kept = active.filter((item) => item.decision === "keep");
    return {
      asIs: projectRunway(freeCash, active, everyday.monthly, monthlyIncome, today),
      afterCuts: projectRunway(freeCash, kept, everyday.monthly, monthlyIncome, today),
      essentials: projectRunway(freeCash, kept, 0, monthlyIncome, today)
    };
  }

  function buildRunway(older, transactions, accounts, settings, plan, { now, today, snapshots, lists, noted }) {
    const currentMonth = today.slice(0, 7);
    const totals = summarizeAccountTotals(accounts);
    const posted = transactions.filter((transaction) => transaction.status === "posted" && isRealDay(transaction.date) && transaction.date <= today);
    const freeCash = roundCents(totals.cash - totals.cardDebt);

    const months = Array.from({ length: RUNWAY_EVERYDAY_MONTHS }, (_, index) => addMonthsIso(currentMonth, index - RUNWAY_EVERYDAY_MONTHS));
    const claimed = new Set();
    const read = posted.map((transaction) => ({ transaction, amount: toNumber(transaction.amount), text: transactionText(transaction) }));
    const items = plan.items.map((item) => {
      const match = normalizeText(item.match);
      const charges = read.filter(({ amount, text }) => commitmentMatches(item, match, amount, text)).map(({ transaction }) => transaction).sort((a, b) => a.date.localeCompare(b.date));
      for (const charge of charges) claimed.add(charge.id);
      if (match && isTooGeneral(match) && severalMerchants(charges.filter((charge) => charge.date >= `${months[0]}-01`), match)) noted.mixed.push(item);
      const took = sumCents(charges.filter((charge) => months.includes(charge.date.slice(0, 7))).map((charge) => toNumber(charge.amount)));
      if (took > roundCents((dueMonths(item, months) + 1) * Math.max(item.amount * (1 + SAME_SHARE), item.amount + SAME_AMOUNT))) noted.took.set(item.id, took);
      if (comesMoreOften(item, charges)) noted.often.add(item.id);
      const last = charges[charges.length - 1];
      return {
        ...item,
        monthly: roundCents(item.amount / item.everyMonths),
        lastCharge: last ? { date: last.date, amount: roundCents(toNumber(last.amount)) } : null,
        chargedAfterCancel: Boolean(item.decision === "cancelled" && item.cancelledOn && last && last.date > item.cancelledOn),
        nextDue: item.decision === "cancelled" ? null : commitmentDueDates(item, today, 400)[0] || null
      };
    });
    const active = items.filter((item) => item.decision !== "cancelled");
    const kept = active.filter((item) => item.decision === "keep");
    const sum = (list) => sumCents(list.map((item) => item.monthly));

    const learned = older.buildLearnedCategoryRules(transactions, settings);
    const firstRecord = posted.reduce((first, transaction) => !first || transaction.date < first ? transaction.date : first, "");
    const counted = months.filter((month) => firstRecord && month >= firstRecord.slice(0, 7));
    const byMonth = Object.fromEntries(counted.map((month) => [month, 0]));
    const categories = new Map();
    const cardEveryday = new Map();
    for (const transaction of posted) {
      const month = transaction.date.slice(0, 7);
      if (byMonth[month] === undefined || claimed.has(transaction.id)) continue;
      if (older.classifyTransaction(transaction, settings).classification !== "expense") continue;
      const amount = toNumber(transaction.amount);
      const category = older.classifyExpenseCategoryLearned(transaction, settings, learned).classification;
      byMonth[month] += amount;
      cardEveryday.set(transaction.accountId, (cardEveryday.get(transaction.accountId) || 0) + amount);
      categories.set(category, (categories.get(category) || 0) + amount);
    }
    const delayed = delayedCardCharges(posted, accounts, snapshots, today, lists.unlistedCards, noted.cards);
    for (const [id, first] of firstRows(posted)) {
      if (counted.length && first.slice(0, 7) > counted[0] && posted.some((row) => row.accountId === id && older.classifyTransaction(row, settings).classification === "expense")) noted.starts.push([id, first]);
    }
    let notItemized = 0;
    for (const card of delayed) {
      const listed = sum(active.filter((item) => item.paidFrom && compactName(item.paidFrom) === card.issuer));
      card.notItemized = roundCents(Math.max(0, card.monthly - listed - (cardEveryday.get(card.accountId) || 0) / Math.max(1, counted.length)));
      notItemized += card.notItemized;
    }
    const itemizedMonthly = counted.length ? Math.max(0, Object.values(byMonth).reduce((total, value) => total + value, 0) / counted.length) : 0;
    const observed = roundCents(itemizedMonthly + notItemized);
    const everyday = {
      monthly: plan.everydayMonthly === null ? observed : plan.everydayMonthly,
      observed,
      source: plan.everydayMonthly === null ? "records" : "entered",
      months: counted.map((month) => ({ month, amount: roundCents(byMonth[month]) })),
      notItemized: roundCents(notItemized),
      categories: [...categories].map(([id, amount]) => ({ id, monthly: roundCents(amount / Math.max(1, counted.length)) }))
        .concat(notItemized ? [{ id: "not_itemized", monthly: roundCents(notItemized) }] : [])
        .filter((entry) => entry.monthly !== 0).sort((a, b) => b.monthly - a.monthly)
    };

    const groups = Object.fromEntries(COMMITMENT_KINDS.map((kind) => [kind, sum(active.filter((item) => item.kind === kind))]));
    const committed = sum(active);
    const spending = roundCents(committed + everyday.monthly);
    const spendingAfterCuts = roundCents(sum(kept) + everyday.monthly);
    const scenarios = runwayWith({ today, freeCash, items, everyday }, plan.monthlyIncome);

    const attention = [];
    for (const item of items) {
      if (item.chargedAfterCancel) attention.push({ kind: "charged_after_cancel", severity: 1, text: `${item.name} was charged on ${item.lastCharge.date}, after you marked it cancelled on ${item.cancelledOn}.` });
      if (item.kind === "loan" && item.decision === "keep" && item.match && item.lastCharge && daysBetween(item.lastCharge.date, today) > COMMITMENT_UNSEEN_DAYS * item.everyMonths) {
        attention.push({ kind: "payment_not_seen", severity: 1, text: `No ${item.name} payment in your records since ${item.lastCharge.date}. Check that it was paid.` });
      }
    }
    for (const card of delayed) attention.push({ kind: "card_gap", severity: 2, text: `${card.name}: about $${Math.round(card.missing).toLocaleString("en-US")} of charges since ${card.since} are in its balance, but the bank feed never listed the purchases. They count in your burn. The card's own statements show what they were.` });
    for (const check of plan.checks) if (!check.done) attention.push({ kind: "check", severity: 2, id: check.id, text: check.text });
    const stale = accounts.filter((account) => account.source === "statements" && !account.closed && account.balanceDate && daysBetween(account.balanceDate, today) > STATEMENT_ACCOUNT_STALE_DAYS);
    if (stale.length) {
      const names = stale.map((account) => `${account.institution && !String(account.name).includes(account.institution) ? `${account.institution} ` : ""}${account.name || "account"} (${account.balanceDate})`);
      attention.push({ kind: "stale_account", severity: 3, text: `${stale.length} account${stale.length === 1 ? " uses an old balance" : "s use old balances"} until you import a newer statement: ${names.join(", ")}.` });
    }
    attention.sort((a, b) => a.severity - b.severity);

    const unlisted = detectRecurringBills(older, posted.filter((transaction) => !claimed.has(transaction.id)), settings, { now, dismissed: plan.dismissed, manual: [] }).detected
      .filter((bill) => !NEVER_BILLS.test(bill.key) && !lists.neverBills.test(bill.key))
      .map(({ key, name, amount, lastDate }) => ({ key, name, amount, lastDate }));

    return {
      today, payEndedOn: plan.payEndedOn, monthlyIncome: plan.monthlyIncome,
      cash: roundCents(totals.cash), cardDebt: roundCents(totals.cardDebt), freeCash,
      items, groups, committed, everyday, delayedCards: delayed, spending, spendingAfterCuts,
      burn: roundCents(spending - plan.monthlyIncome),
      burnAfterCuts: roundCents(spendingAfterCuts - plan.monthlyIncome),
      cancelMonthly: sum(active.filter((item) => item.decision === "cancel")),
      scenarios,
      upcoming: active.filter((item) => item.nextDue).map((item) => ({ id: item.id, name: item.name, date: item.nextDue, amount: item.amount, kind: item.kind, decision: item.decision }))
        .sort((a, b) => a.date.localeCompare(b.date) || b.amount - a.amount),
      unlisted, attention
    };
  }

  // ---- What each figure could be missing ----

  function lostRows(raw, read, what) {
    if (raw === undefined || raw === null) return [];
    if (!Array.isArray(raw)) return [issue("unread_plan", `The ${what}s cannot be read and are not counted.`)];
    return raw.length > read ? [issue("unread_plan", `${raw.length - read} ${what}(s) could not be read and are not counted.`)] : [];
  }

  // Bills take every row that is not pending, also one that is dated ahead.
  function billDoubts(transactions, accounts, range) {
    const inside = transactions.filter((row) => row.date >= range.start);
    return [...spendingDoubts(transactions, accounts, range).filter((entry) => !["bad_status", "future"].includes(entry.kind)),
      ...some(inside.filter((row) => row.status !== "pending" && row.status !== "posted"), "bad_status", "transaction(s) are neither pending nor posted, and count for the bills."),
      ...some(inside.filter((row) => isRealDay(row.date) && row.date > range.end), "future", "transaction(s) are dated in the future, and count for the bills.")];
  }

  function limitGaps(limit) {
    return blank(limit) || toNumber(limit) === 0 && isAmount(limit) ? ["No monthly limit is set."]
      : !isAmount(limit) || toNumber(limit) < 0 || toNumber(limit) > 10000000 || !moneySetting(limit) ? ["The monthly limit cannot be read."] : [];
  }

  function budgetDoubts(raw, settings) {
    const found = [], wrong = (value) => !blank(value) && !(isAmount(value) && toNumber(value) >= 0 && toNumber(value) <= 10000000);
    if (wrong(raw.safetyBuffer)) found.push(issue("unread_plan", "The safety buffer cannot be right and is not used as written."));
    if (!blank(raw.categoryBudgets) && !isRecord(raw.categoryBudgets)) found.push(issue("unread_plan", "The limits per category cannot be read and are not used."));
    const known = new Map(settings.expenseCategories.map(({ id, label }) => [id, label])), lost = [];
    for (const [id, value] of Object.entries(isRecord(raw.categoryBudgets) ? raw.categoryBudgets : {})) {
      if (!known.has(id)) { if (toNumber(value)) lost.push(id); }
      else if (wrong(value)) found.push(issue("unread_plan", `The limit for ${known.get(id)} cannot be right and is not used as written.`));
    }
    return [...found, ...some(lost, "unread_plan", "limit(s) belong to a category that is not here and are not used.")];
  }

  function runwayDoubts(raw, plan, value, rows, accounts, noted, today) {
    const found = lostRows(raw.items, plan.items.length, "commitment"), say = (text) => found.push(issue("commitment", text));
    if (blank(raw.monthlyIncome)) say("No monthly income is entered, so it counts as 0.");
    else if (!isAmount(raw.monthlyIncome) || toNumber(raw.monthlyIncome) < 0) say("The monthly income cannot be read and counts as 0.");
    if (!blank(raw.everydayMonthly) && plan.everydayMonthly === null) say("The amount for everyday spending cannot be read, so the average of the records is used.");
    for (const item of value.items) {
      const entry = plan.written.get(item.id);
      if (!blank(entry.decision) && !COMMITMENT_DECISIONS.includes(entry.decision)) say(`${item.name} has a decision that is not known and is counted as kept.`);
      if (item.decision === "cancelled") {
        if (!isRealDay(item.cancelledOn)) say(`${item.name} is cancelled without a real date, so a later charge is not noticed.`);
        else if (item.cancelledOn > today) say(`${item.name} is cancelled from ${item.cancelledOn} on, but already counts as nothing.`);
        continue;
      }
      if (!blank(entry.nextDate) && !isRealDay(item.nextDate)) say(`${item.name} has a next date that does not exist.`);
      if (!item.dueDay && !item.nextDate) say(`${item.name} has no due day, so it counts on the first of the month.`);
      if (!blank(entry.everyMonths) && Number(entry.everyMonths) !== item.everyMonths) say(`${item.name} comes after a number of months that cannot be right, and counts every ${item.everyMonths === 1 ? "month" : `${item.everyMonths} months`}.`);
      if (item.everyMonths > 1 && !item.nextDate) say(`${item.name} does not come every month and has no next date, so it counts from this month on.`);
      const first = commitmentDueDates(item, today, RUNWAY_HORIZON_DAYS)[0], due = lastDueDate(item, today), last = item.lastCharge;
      if (!first) say(`${item.name} has no date in the next ${RUNWAY_HORIZON_DAYS} days, so it counts as nothing.`);
      else if (first > shiftIsoDate(today, 31 * item.everyMonths)) say(`${item.name} is first counted on ${first}, more than one payment from now.`);
      if (last && due && last.date < shiftIsoDate(due, -EARLY_DAYS)) say(`${item.name} was due on ${due} and was last seen on ${last.date}. The runway leaves that payment out, as if it were paid.`);
      if (last && roundCents(Math.abs(last.amount - item.amount)) > roundCents(Math.max(SAME_AMOUNT, item.amount * SAME_SHARE))) say(`${item.name} is entered as ${moneyText(item.amount)}, but its last charge was ${moneyText(last.amount)} on ${last.date}.`);
      if (noted.took.has(item.id)) say(`${item.name} took ${moneyText(noted.took.get(item.id))} in the last three whole months, which is more than ${moneyText(item.amount)} every ${item.everyMonths === 1 ? "month" : `${item.everyMonths} months`} explains.`);
      if (noted.often.has(item.id)) say(`${item.name} is entered as every ${item.everyMonths} months, but its charges come more often.`);
      if (!last) say(item.match ? `${item.name} was never seen in the records.` : `${item.name} has no text to find it by, so its charges can count twice.`);
    }
    if (value.everyday.source === "records") {
      if (!value.everyday.months.length) say("No whole month is here yet, so everyday spending counts as 0.");
      const seen = new Set(rows.filter((row) => row.status === "posted" && isRealDay(row.date) && row.date <= today).map((row) => row.date.slice(0, 7)));
      for (const { month } of value.everyday.months) if (!seen.has(month)) say(`No posted transaction is in ${month}, so the average for everyday spending is too low.`);
    }
    const named = new Map(accounts.map((account) => [account.id, account.name || "Account"]));
    if (value.everyday.source === "records") for (const [id, first] of noted.starts) say(`${named.get(id) || "An account"} has rows only since ${first}, so the average for everyday spending can be too low.`);
    for (const account of accounts) {
      if (account.closed && (account.type === "depository" || account.subtype === "credit_card") && accountBalance(account)) say(`${account.name || "Account"} is closed, but its last balance of ${moneyText(accountBalance(account))} still counts.`);
    }
    for (const item of noted.mixed) say(`The text to find ${item.name} by fits charges of more than one merchant, so some of them may not be its own.`);
    for (const name of new Set(noted.cards)) found.push(issue("card_gap", `${name} has too few balances to tell which purchases its feed left out.`));
    return found;
  }

  /**
   * records, owner and now  as for figures() in figures.js
   * Each figure has the same form as there. Never show a value without its doubts.
   */
  // One plan for one reading of the records (SPEED-04). The page, Today's day the cash ends and the run rate all ask for it.
  const planned = new WeakMap();
  function plan(records, owner, { now } = {}) {
    const base = prepare(records, owner, { now });
    let made = planned.get(base);
    if (!made) planned.set(base, made = makePlan(records, base, now));
    return made;
  }

  function makePlan(records, base, now) {
    const { data, older, settings, transactions, accounts, old, tooMany, accountGaps, unknownSpending } = base, today = localIsoDate(now);
    const raw = isRecord(records["analysis-settings"]) ? records["analysis-settings"] : {}, rawRunway = isRecord(raw.runway) ? raw.runway : {}, rawBudget = isRecord(records["budget-settings"]) ? records["budget-settings"] : {};
    const manual = sanitizeManualBills(raw.manualBills), dismissed = sanitizeDismissedBills(raw.dismissedBills);
    const always = [...old, ...tooMany, ...accountGaps.filter((entry) => entry.kind === "monthly_card")];
    const since = (start) => ({ start, end: today });

    const bills = unknownSpending.length ? null : detectRecurringBills(older, transactions, settings, { now, dismissed, manual, billWords: base.plan.lists.billWords });
    const late = (bills?.detected || []).filter((bill) => bill.nextDate < today)
      .map((bill) => issue("late_bill", `${bill.name} was expected on ${bill.nextDate} and has not come.`));
    const undated = manual.filter((bill) => !bill.dueDay).map((bill) => issue("undated_bill", `${bill.name} has no due day, so it is never listed as due.`));

    const noLimit = limitGaps(rawBudget.monthlySpendLimit);

    const missed = unknownSpending.length ? null : older.detectMissedPayments(transactions, settings, today);

    const { missing: noList, refused } = base.plan, needs = (...lists) => [...lists, "plan"].map((key) => refused[key]).filter(Boolean).concat(noList.filter((name) => lists.includes(name.slice(5))));
    const noBillWords = needs("billWords").map((text) => issue("missing_settings", `Some suggestions may be missing. ${text === "plan.billWords" ? "Atlas has no list of your own words that mark a bill." : text}`));

    const runwayPlan = { ...sanitizeRunway(rawRunway), dismissed }, noted = { cards: [], mixed: [], starts: [], took: new Map(), often: new Set() };
    const unknownRunway = [...unknownSpending, ...needs("unlistedCards", "neverBills"), ...base.noAccounts, ...(runwayPlan.items.length ? [] : ["No commitments are entered."])];
    const runway = unknownRunway.length ? null : buildRunway(older, transactions, accounts, settings, runwayPlan, { now, today, snapshots: data.cardBalanceSnapshots, lists: base.plan.lists, noted });
    unknownRunway.push(...noted.mixed.filter((item) => item.decision !== "cancelled" && !item.matchAmount)
      .map((item) => `The text to find ${item.name} by fits charges of more than one merchant, so it would take other purchases for itself.`));

    return {
      today,
      missing: [...base.lacks, ...noList],
      refused: Object.values(refused),
      bills: figure(() => ({ ...bills, due: upcomingBills(bills, today) }), unknownSpending,
        [...always, ...noBillWords, ...lostRows(raw.manualBills, manual.length, "bill"), ...undated, ...late, ...billDoubts(transactions, accounts, since(billWindowStart(now)))]),
      budget: figure(() => buildBudgetReport(older, transactions, rawBudget, settings, now, base.estimates), [...unknownSpending, ...noLimit],
        [...base.monthDoubts, ...budgetDoubts(rawBudget, settings)]),
      missed: figure(() => missed, unknownSpending, [...always, ...spendingDoubts(transactions, accounts, since(`${addMonthsIso(today.slice(0, 7), -6)}-01`))]),
      runway: figure(() => runway, unknownRunway, [...old, ...tooMany, ...accountGaps, ...spendingDoubts(transactions, accounts, since(`${addMonthsIso(today.slice(0, 7), -RUNWAY_EVERYDAY_MONTHS)}-01`)),
        ...(runway ? runwayDoubts(rawRunway, runwayPlan, runway, transactions, accounts, noted, today) : [])])
    };
  }

  // What pace.js and loans.js use of this file.
  return { plan, parts: { EARLY_DAYS, SAME_SHARE, SAME_AMOUNT, limitGaps, budgetDoubts, sanitizeRunway, sanitizeManualBills, lostRows, commitmentMatches, commitmentDueDates, lastDueDate, severalMerchants, delayedCardCharges, firstRows, monthEnd, RUNWAY_HORIZON_DAYS, projectRunway, runwayWith } };
}));
