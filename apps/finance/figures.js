// FIN-02. What is owed, owned and spent, worked out from the finance records.
// The arithmetic is the older finance app's own, function by function, so rounding and order stay equal.
// A positive transaction amount is money out here, as in that app. What each figure needs is in FIGURES.md.
(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.FinanceFigures = api;
}(typeof globalThis === "object" ? globalThis : this, () => {
  "use strict";
  const SANITIZED_SETTINGS = Symbol("sanitizedSettings");
  const CONFIRMED_TRANSFER_IDS = Symbol("confirmedTransferIds");
  const OVERRIDABLE_TRANSACTION_FIELDS = ["category", "counterparty", "note", "loanId"];
  const CLEARABLE_TRANSACTION_FIELDS = new Set(["note", "loanId"]);
  const TRAVEL_PATTERN = /\b(?:hotels?|inns?|suites|motel|airlines?|airways)\b/;
  const CARD_PAYMENT_PATTERN = /\b(?:e-?payment|card payment|credit card|payment thank you|autopay payment)\b/;
  // The first step that fits wins: the owner's word list, the category, and the general words for it.
  const CATEGORY_STEPS = [
    ["housing", "housing", /\b(?:rent|mortgage|leasing|lease)\b/],
    ["utilities", "utilities", /\b(?:utility|utilities|electric|water|sewer|internet|wireless|phone)\b/],
    ["insurance", "insurance", /\b(?:insurance)\b/],
    [null, "uncategorized", /\batm withdrawal\b/],   // names the machine's place, not what the cash bought
    ["memberships", "subscriptions", null],           // before the shops and restaurants their text also names
    ["delivery", "dining", null],
    ["groceries", "groceries", /\b(?:grocery|groceries|supermarket)\b/],
    ["dining", "dining", /\b(?:restaurant|cafe|coffee|pizza|grill|taco)\b/],
    ["alcohol", "alcohol", /\b(?:liquor|wine|beer)\b/],
    ["transportation", "transportation", /\b(?:toll|parking|gas station|fuel station)\b/],
    ["car", "car", /\b(?:auto loan|car payment|vehicle payment|car wash|auto repair)\b/],
    ["subscriptions", "subscriptions", /\b(?:subscription)\b/],
    ["shows", "entertainment", /\b(?:cinema|theater|concert)\b/],
    ["shopping", "shopping", null],
    ["leisure", "entertainment", null],
    ["travel", "travel", /\b(?:hotel|airline|flight)\b/],
    ["health", "health", /\b(?:pharmacy|medical|dental|health)\b/],
    ["fees", "fees_interest", /\b(?:interest|finance charge|annual fee|annual membership fee|late fee)\b/]
  ];
  const CLASSIFICATIONS = [
    "expense", "income", "reimbursable", "reimbursement_received",
    "debt_payment", "transfer", "unresolved_credit", "ignore"
  ];

  const SPENDING_TYPES = ["non_discretionary", "discretionary"];
  const DEFAULT_EXPENSE_CATEGORY_DEFINITIONS = [
    { id: "housing", label: "Housing" },
    { id: "utilities", label: "Utilities" },
    { id: "groceries", label: "Groceries" },
    { id: "dining", label: "Dining" },
    { id: "transportation", label: "Transportation" },
    { id: "car", label: "Car" },
    { id: "insurance", label: "Insurance" },
    { id: "subscriptions", label: "Subscriptions" },
    { id: "shopping", label: "Shopping" },
    { id: "entertainment", label: "Entertainment" },
    { id: "travel", label: "Travel" },
    { id: "health", label: "Health" },
    { id: "alcohol", label: "Alcohol" },
    { id: "fees_interest", label: "Fees & interest" },
    { id: "reimbursement", label: "Reimbursement" },
    { id: "other", label: "Other" },
    { id: "uncategorized", label: "Uncategorized" }
  ];

  const STALE_BALANCE_DAYS = 3;
  const STALE_SYNC_DAYS = 2;
  const PAYMENT_GRACE_DAYS = 7;
  const LOAN_PAYMENT_PATTERN = /\b(?:loan|mortgage)\s+(?:pmt|payments?|repayments?|autopay)\b/;
  const BANK_CHARGE_PATTERN = /\b(?:(?:service|monthly|overdraft|atm|annual|late) fee|interest charge|purchase)\b/;
  const CARD_FEE_PATTERN = /\b(?:membership fee|annual fee|payment|thank you|interest charge)\b/;
  const EXCLUDED_SPENDING_GROUPS = [
    { key: "reimbursable", label: "Work expenses", test: (c) => c === "reimbursable" },
    { key: "reimbursement_received", label: "Work repayments", test: (c) => c === "reimbursement_received" },
    { key: "transfer", label: "Transfers", test: (c) => c === "transfer" },
    { key: "debt_payment", label: "Card & loan payments", test: (c) => c === "debt_payment" },
    { key: "income", label: "Income", test: (c) => c === "income" },
    { key: "unresolved_credit", label: "Unclassified card credits", test: (c) => c === "unresolved_credit" },
    { key: "ignore", label: "Ignored", test: (c) => c === "ignore" }
  ];

  const DOLLARS = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });   // made once, which toLocaleString is not
  const moneyText = (value) => DOLLARS.format(roundCents(value));

  function toNumber(value) {
    if (typeof value === "number") return Number.isFinite(value) ? value : 0;
    const normalized = String(value ?? "").replace(/[$,\s]/g, "");
    const parsed = Number(normalized);
    return Number.isFinite(parsed) ? parsed : 0;
  }

  function roundCents(value) {
    return Math.round((Number(value) || 0) * 100) / 100;
  }

  function accountBalance(account) {
    const ledger = toNumber(account?.ledger);
    if (account?.ledger !== null && account?.ledger !== undefined && String(account.ledger).trim() !== "") {
      return ledger;
    }
    return toNumber(account?.available);
  }

  function creditCardDebt(account) {
    if (account?.subtype !== "credit_card") return 0;
    return Math.abs(accountBalance(account));
  }

  function daysBetween(left, right) {
    const leftTime = Date.parse(`${left}T00:00:00Z`);
    const rightTime = Date.parse(`${right}T00:00:00Z`);
    return Number.isFinite(leftTime) && Number.isFinite(rightTime)
      ? Math.abs(leftTime - rightTime) / 86400000
      : Infinity;
  }

  // The same few thousand texts and days are asked for many times over. Their answers are kept until forget() is called, or
  // until there are too many of them.
  const MOST_KEPT = 50000, kept = [];
  function remembered(work) {
    const answers = new Map(); kept.push(answers);
    return (text) => {
      let answer = answers.get(text);
      if (answer === undefined) { if (answers.size >= MOST_KEPT) answers.clear(); answers.set(text, answer = work(text)); }
      return answer;
    };
  }
  const forget = () => kept.forEach((answers) => answers.clear());

  const plainText = remembered((text) => text.replace(/\s+/g, " ").trim().toLowerCase());
  const normalizeText = (value) => plainText(String(value || ""));

  function transactionText(transaction) {
    return normalizeText([
      transaction?.description,
      transaction?.counterparty,
      transaction?.category
    ].filter(Boolean).join(" "));
  }

  function merchantKey(transaction) {
    return merchantName(normalizeText(transaction?.counterparty || transaction?.description));
  }
  const merchantName = remembered((text) => text
      .replace(/\b(?:purchase|debit|credit|card|pos|visa|mastercard|payment|pending|online)\b/g, " ")
      .replace(/\b\d{2,}\b/g, " ")
      .replace(/[^a-z0-9]+/g, " ")
      .replace(/\s+/g, " ")
      .trim()
      .slice(0, 120));

  function sanitizeRules(rawRules, validValues, prefix) {
    return Array.isArray(rawRules)
      ? rawRules.slice(0, 250).flatMap((rule, index) => {
        const classification = String(rule?.classification || "");
        const match = String(rule?.match || "").replace(/\s+/g, " ").trim().slice(0, 120);
        if (!validValues.includes(classification) || !match) return [];
        return [{
          id: String(rule?.id || `${prefix}-${index}`).slice(0, 100),
          match,
          classification
        }];
      })
      : [];
  }

  function moneySetting(value, maximum = 10000000) {
    return Math.min(maximum, Math.max(0, roundCents(toNumber(value))));
  }

  function sanitizeTransferPairs(raw) {
    if (!Array.isArray(raw)) return [];
    const seen = new Set();
    const pairs = [];
    for (const entry of raw.slice(0, 2000)) {
      const outId = String(entry?.outId || "").trim().slice(0, 200);
      const inId = String(entry?.inId || "").trim().slice(0, 200);
      const decision = entry?.decision === "confirmed" ? "confirmed" : entry?.decision === "rejected" ? "rejected" : "";
      if (!outId || !inId || outId === inId || !decision || seen.has(outId + "|" + inId)) continue;
      seen.add(outId + "|" + inId);
      pairs.push({ outId, inId, decision });
    }
    const used = new Set();
    return pairs.filter((pair) => {
      if (pair.decision !== "confirmed") return true;
      if (used.has(pair.outId) || used.has(pair.inId)) return false;
      used.add(pair.outId); used.add(pair.inId);
      return true;
    });
  }

  function isoDate(date) {
    return date.toISOString().slice(0, 10);
  }

  function shiftIsoDate(date, days) {
    return isoDate(new Date(Date.parse(date + "T00:00:00Z") + days * 86400000));
  }

  function addMonthsIso(month, count) {
    const [year, number] = month.split("-").map(Number);
    return isoDate(new Date(Date.UTC(year, number - 1 + count, 1))).slice(0, 7);
  }

  function localIsoDate(now) {
    return isoDate(new Date(Date.UTC(now.getFullYear(), now.getMonth(), now.getDate())));
  }

  function monthRange(now) {
    const year = now.getFullYear();
    const month = now.getMonth();
    const day = now.getDate();
    const start = new Date(Date.UTC(year, month, 1));
    const end = new Date(Date.UTC(year, month + 1, 0));
    const today = new Date(Date.UTC(year, month, day));
    const elapsedDays = day;
    const daysInMonth = end.getUTCDate();
    const weekDay = today.getUTCDay();
    const daysLeftInWeek = weekDay === 0 ? 1 : 8 - weekDay;
    return {
      start: isoDate(start),
      end: isoDate(end),
      today: isoDate(today),
      elapsedDays,
      daysInMonth,
      daysRemaining: daysInMonth - elapsedDays + 1,
      daysRemainingThisWeek: Math.min(daysInMonth - elapsedDays + 1, daysLeftInWeek)
    };
  }

  function rollingRange(days, now) {
    const end = new Date(Date.UTC(now.getFullYear(), now.getMonth(), now.getDate()));
    const start = new Date(end);
    start.setUTCDate(start.getUTCDate() - (Math.max(1, days) - 1));
    return { start: isoDate(start), end: isoDate(end) };
  }

  function isIsoDate(value) {
    const text = String(value ?? "").slice(0, 10);
    if (!/^\d{4}-\d{2}-\d{2}$/.test(text)) return false;
    return !Number.isNaN(new Date(`${text}T00:00:00Z`).getTime());
  }

  function positiveMoney(value, fallback = 0) {
    const numeric = toNumber(value);
    if (!Number.isFinite(numeric) || numeric <= 0) return fallback;
    return roundCents(numeric);
  }

  function sanitizeLoanText(value, limit = 80) {
    return String(value ?? "").replace(/\s+/g, " ").trim().slice(0, limit);
  }

  function sanitizeLoan(raw) {
    if (!raw || typeof raw !== "object") return null;
    const id = sanitizeLoanText(raw.id, 64);
    const name = sanitizeLoanText(raw.name, 80);
    if (!id || !name) return null;
    const aprValue = toNumber(raw.apr);
    const dueDayValue = Math.trunc(toNumber(raw.dueDay));
    return {
      id,
      name,
      lender: sanitizeLoanText(raw.lender, 80),
      // A percentage, such as 7.25.
      apr: aprValue > 0 ? Math.min(Math.round(aprValue * 1000) / 1000, 100) : 0,
      startingBalance: positiveMoney(raw.startingBalance, 0),
      balanceAsOf: isIsoDate(raw.balanceAsOf) ? String(raw.balanceAsOf).slice(0, 10) : "",
      monthlyPayment: positiveMoney(raw.monthlyPayment, 0),
      dueDay: dueDayValue >= 1 && dueDayValue <= 31 ? dueDayValue : null,
      matchText: sanitizeLoanText(raw.matchText, 200),
      accountId: sanitizeLoanText(raw.accountId, 64)
    };
  }

  function sanitizeManualLoans(raw) {
    const list = Array.isArray(raw) ? raw : Object.values(raw || {});
    const seen = new Set();
    const result = [];
    for (const entry of list) {
      const loan = sanitizeLoan(entry);
      if (!loan || seen.has(loan.id)) continue;
      seen.add(loan.id);
      result.push(loan);
    }
    return result.sort((a, b) => a.name.localeCompare(b.name));
  }

  function loanMatchTerms(loan) {
    return String(loan?.matchText || "")
      .split(/[\n,;]+/)
      .map((term) => term.trim().toLowerCase())
      .filter((term) => term.length >= 3);
  }

  function applyTransactionOverride(transaction, override) {
    if (!override || typeof override !== "object") return transaction;
    const applied = [];
    const result = { ...transaction };
    for (const field of OVERRIDABLE_TRANSACTION_FIELDS) {
      if (!Object.prototype.hasOwnProperty.call(override, field)) continue;
      const value = override[field];
      if (typeof value !== "string") continue;
      const trimmed = value.trim();
      if (trimmed === "" && !CLEARABLE_TRANSACTION_FIELDS.has(field)) continue;
      result[field] = trimmed;
      applied.push(field);
    }
    if (applied.length === 0) return transaction;
    result.edited = true;
    result.overriddenFields = applied;
    return result;
  }

  function mergeTransactionOverrides(transactions, overrides) {
    if (!Array.isArray(transactions) || !overrides || typeof overrides !== "object") {
      return transactions;
    }
    return transactions.map((transaction) => applyTransactionOverride(transaction, overrides[transaction.id]));
  }

  function applyPaymentsToLoan(loan, payments) {
    const sanitized = sanitizeLoan(loan);
    if (!sanitized) return null;
    const dailyRate = sanitized.apr > 0 ? sanitized.apr / 100 / 365 : 0;
    const applied = [];
    let balance = sanitized.startingBalance;
    let interestPaid = 0;
    let principalPaid = 0;
    let accruedFrom = sanitized.balanceAsOf || "";

    const relevant = (Array.isArray(payments) ? payments : [])
      .filter((payment) => sanitized.balanceAsOf && String(payment.date) > sanitized.balanceAsOf)
      .sort((a, b) => String(a.date).localeCompare(String(b.date)));

    for (const payment of relevant) {
      const amount = roundCents(toNumber(payment.amount));
      if (!(amount > 0)) continue;
      const date = String(payment.date || "").slice(0, 10);
      const days = Math.max(0, daysBetween(accruedFrom, date));
      accruedFrom = date;
      const interest = balance > 0 ? roundCents(balance * dailyRate * days) : 0;
      const principal = roundCents(amount - interest);
      const nextBalance = roundCents(Math.max(0, balance - principal));
      const principalApplied = roundCents(balance - nextBalance);
      applied.push({
        id: payment.id,
        date: String(payment.date || "").slice(0, 10),
        description: payment.description || "",
        amount,
        interest,
        principal: principalApplied,
        balanceAfter: nextBalance
      });
      interestPaid = roundCents(interestPaid + interest);
      principalPaid = roundCents(principalPaid + principalApplied);
      balance = nextBalance;
    }

    return {
      loanId: sanitized.id,
      currentBalance: balance,
      paymentsApplied: applied,
      paymentCount: applied.length,
      interestPaid,
      principalPaid,
      lastPaymentDate: applied.length ? applied[applied.length - 1].date : "",
      observedPayment: applied.length ? applied[applied.length - 1].amount : 0
    };
  }

  function calculationStatus(displayed, expected, available = true) {
    if (!available) return { status: "unavailable", label: "Cannot check yet", difference: null };
    const difference = roundCents(roundCents(toNumber(displayed)) - roundCents(toNumber(expected)));
    return difference === 0
      ? { status: "match", label: "Matches included records", difference: 0 }
      : { status: "difference", label: "Difference to review", difference };
  }

  function sumCents(values) {
    return roundCents(values.reduce((sum, value) => sum + roundCents(value), 0));
  }

  function summarizeAccountTotals(accounts) {
    const list = accounts || [];
    const cash = list.filter((account) => account.type === "depository")
      .reduce((sum, account) => sum + accountBalance(account), 0);
    const cardDebt = list.reduce((sum, account) => sum + creditCardDebt(account), 0);
    return { cash: roundCents(cash), cardDebt: roundCents(cardDebt), position: roundCents(cash - cardDebt) };
  }

  function syncFreshnessIssues({ lastSync, connected, now } = {}) {
    if (!connected) return [];
    if (!lastSync) return [{ severity: 1, kind: "never_synced", text: "Connected but never synced.", action: "sync" }];
    const ageDays = (now.getTime() - new Date(lastSync).getTime()) / 86400000;
    return ageDays > STALE_SYNC_DAYS
      ? [{ severity: 1, kind: "stale_sync", text: `Last sync was ${Math.floor(ageDays)} days ago.`, action: "sync" }]
      : [];
  }

  function collectAttentionItems(...issueLists) {
    const seen = new Set();
    return issueLists.flat().filter(Boolean)
      .filter((item) => {
        const key = `${item.kind}|${item.text}`;
        if (seen.has(key)) return false;
        seen.add(key);
        return true;
      })
      .sort((a, b) => a.severity - b.severity);
  }

  function addEstimatedSpending(target, categories, amount, spendingTypeCategories) {
    target.spending += amount;
    target.discretionary += amount;
    categories.uncategorized = (categories.uncategorized || 0) + amount;
    if (spendingTypeCategories) {
      spendingTypeCategories.discretionary.uncategorized =
        (spendingTypeCategories.discretionary.uncategorized || 0) + amount;
    }
  }

  function sanitizeExpenseCategories(rawCategories) {
    const source = Array.isArray(rawCategories) ? rawCategories : DEFAULT_EXPENSE_CATEGORY_DEFINITIONS;
    const categories = [], seen = new Set();
    for (const raw of source.slice(0, 50)) {
      const id = String(typeof raw === "string" ? raw : raw?.id || "").trim().toLowerCase().slice(0, 50);
      if (!/^[a-z0-9][a-z0-9_-]*$/.test(id) || seen.has(id)) continue;
      const label = String(typeof raw === "string" ? "" : raw?.label || "").replace(/\s+/g, " ").trim().slice(0, 50) ||
        DEFAULT_EXPENSE_CATEGORY_DEFINITIONS.find((category) => category.id === id)?.label || id;
      categories.push({ id, label });
      seen.add(id);
    }
    if (!seen.has("uncategorized")) categories.push({ id: "uncategorized", label: "Uncategorized" });
    return categories;
  }

  function sanitizeOverrides(rawOverrides, validValues) {
    const overrides = Object.create(null);
    for (const [transactionId, classification] of Object.entries(rawOverrides || {}).slice(0, 10000)) {
      if (validValues.includes(classification)) {
        overrides[String(transactionId).slice(0, 500)] = classification;
      }
    }
    return overrides;
  }

  // Nothing is filled in here. figures() has already refused to go on without what is needed.
  function sanitizeProfile(raw) {
    const value = raw && typeof raw === "object" ? raw : {};
    const asOf = String(value.retirementAsOf || "").slice(0, 10);
    return {
      employerMatch: normalizeText(value.employerMatch).slice(0, 60),
      pastEmployers: [...new Set((Array.isArray(value.pastEmployers) ? value.pastEmployers : [])
        .slice(0, 20).map((entry) => normalizeText(entry).slice(0, 60)).filter((entry) => entry.length >= 3))],
      reimbursementBelow: moneySetting(value.reimbursementBelow, 100000),
      autoWorkTravel: value.autoWorkTravel !== false,
      retirementBalance: moneySetting(value.retirementBalance),
      retirementAsOf: /^\d{4}-\d{2}-\d{2}$/.test(asOf) ? asOf : "",
      retirementPerPaycheck: moneySetting(value.retirementPerPaycheck, 100000)
    };
  }

  function sanitizeSettings(settings) {
    if (settings && settings[SANITIZED_SETTINGS]) return settings;
    const days = Math.round(toNumber(settings?.rollingDays));
    const expenseCategories = sanitizeExpenseCategories(settings?.expenseCategories);
    const categoryIds = expenseCategories.map((category) => category.id);
    const transferPairs = sanitizeTransferPairs(settings?.transferPairs);
    const sanitized = {
      transferPairs,   // stays, because a copy of these settings is cleaned again
      profile: sanitizeProfile(settings?.profile),
      rollingDays: Math.min(3650, Math.max(1, days || 30)),
      rules: sanitizeRules(settings?.rules, CLASSIFICATIONS, "rule"),
      overrides: sanitizeOverrides(settings?.overrides, CLASSIFICATIONS),
      spendingTypeRules: sanitizeRules(settings?.spendingTypeRules, SPENDING_TYPES, "spending-rule"),
      spendingTypeOverrides: sanitizeOverrides(settings?.spendingTypeOverrides, SPENDING_TYPES),
      expenseCategories,
      expenseCategoryRules: sanitizeRules(settings?.expenseCategoryRules, categoryIds, "category-rule"),
      expenseCategoryOverrides: sanitizeOverrides(settings?.expenseCategoryOverrides, categoryIds)
    };
    Object.defineProperty(sanitized, SANITIZED_SETTINGS, { value: true });
    Object.defineProperty(sanitized, CONFIRMED_TRANSFER_IDS, {
      value: new Set(transferPairs.filter((pair) => pair.decision === "confirmed").flatMap((pair) => [pair.outId, pair.inId]))
    });
    return sanitized;
  }

  // ---- The owner's own words ----

  const LISTS = ["paymentCodes", "payments", "banks", "lenders", "loanNames", "transfers", "ownAccounts", "needs", "workTravel", "cardNames"];
  const CATEGORY_LISTS = CATEGORY_STEPS.map(([key]) => key).filter(Boolean);
  const MOST_WORDS = 500;
  const isRecord = (value) => Boolean(value) && typeof value === "object" && !Array.isArray(value);

  // Everyday words of a statement. A setting that fits one of them alone would sweep up unrelated rows.
  const EVERYDAY = ("payment transfer deposit withdrawal purchase debit credit card checking savings account bank loan mortgage interest refund return reward " +
    "online mobile internet insurance electric utility restaurant grocery market store service fee monthly autopay epay direct from the and").split(" ");
  const signs = (text) => (text.match(/[\p{L}\p{N}]/gu) || []).length;

  // Plain text only. A star at either end lets the word run on there. Nothing in it can act as a pattern.
  function plain(word, where) {
    const text = typeof word === "string" ? normalizeText(word) : "";
    const core = text.replace(/^\*|\*$/g, "");
    if (signs(core) < (core === text ? 3 : 4) || text.length > 120 || core.includes("*")) {
      throw new TypeError(`${where} may hold only words of 3 to 120 characters, with a star at the start or end if the word may run on there. Then it needs at least 4.`);
    }
    const literal = core.replace(/[.*+?^${}()|[\]\\/-]/g, "\\$&").replace(/ /g, "\\s");
    const whole = (text.startsWith("*") ? "" : "(?<!\\w)") + literal + (text.endsWith("*") ? "" : "(?!\\w)");
    if (EVERYDAY.some((everyday) => new RegExp(whole).test(everyday))) throw new TypeError(`${where} holds a word that fits everyday bank words, so it would catch too much.`);
    return whole;
  }

  function anyOf(list, where, before = "", after = "") {
    if (!Array.isArray(list) || list.length > MOST_WORDS) throw new TypeError(`${where} has to be a list of at most ${MOST_WORDS} words.`);
    const parts = list.map((word) => plain(word, where));
    return parts.length ? new RegExp(`${before}(?:${parts.join("|")})${after}`) : { test: () => false };
  }

  // Pieces that have to follow each other in one name.
  function inOrder(list, where) {
    if (!Array.isArray(list) || list.length > MOST_WORDS || list.some((pieces) => !Array.isArray(pieces) || !pieces.length ||
      pieces.some((piece) => typeof piece !== "string" || !piece.trim()))) throw new TypeError(`${where} has to be a list of lists of words.`);
    for (const piece of list.flat()) plain(`*${piece}*`, where);
    const wanted = list.map((pieces) => pieces.map((piece) => piece.toLowerCase()));
    return { test: (name) => wanted.some((pieces) => {
      let from = 0;
      return pieces.every((piece) => {
        const at = name.toLowerCase().indexOf(piece, from);
        from = at + piece.length;
        return at >= 0;
      });
    }) };
  }

  function onlyKnown(raw, known, where) {
    for (const key of Object.keys(raw || {})) if (!known.includes(key)) throw new TypeError(`${where} has a setting Atlas does not know: ${key.slice(0, 40)}.`);
  }

  function readWords(raw) {
    if (raw !== undefined && raw !== null && !isRecord(raw)) throw new TypeError("words has to hold the lists by name.");
    onlyKnown(raw, [...LISTS, "monthlyCards", "cardIssuers", "categories"], "words");
    const words = { categories: {} }, missing = [];
    const read = (from, to, key, where, make) => {
      if (from?.[key] !== undefined && from[key] !== null) { to[key] = make(from[key], where); return; }
      missing.push(where);
      to[key] = { test() { throw new Error(`${where} was not supplied`); } };
    };
    for (const key of LISTS) read(raw, words, key, `words.${key}`, (list, where) =>
      key === "banks" ? anyOf(list, where, "", ".{0,24}\\b(?:payment|autopay|epay)\\b")
        : key === "ownAccounts" ? anyOf(list, where, "\\b(?:deposit from|withdrawal to) ", " (?=[x*]*\\d|x{3}|\\*{3})")
          : key === "loanNames" ? anyOf(list, where, "", "\\s+(?:pmt|payments?|repayments?|autopay)\\b") : anyOf(list, where));
    if (raw?.categories !== undefined && raw.categories !== null && !isRecord(raw.categories)) throw new TypeError("words.categories has to hold the lists by name.");
    onlyKnown(raw?.categories, CATEGORY_LISTS, "words.categories");
    for (const key of CATEGORY_LISTS) read(raw?.categories, words.categories, key, `words.categories.${key}`, (list, where) => anyOf(list, where));
    read(raw, words, "monthlyCards", "words.monthlyCards", inOrder);
    read(raw, words, "cardIssuers", "words.cardIssuers", (list, where) => {
      if (!Array.isArray(list) || list.some((issuer) => !isRecord(issuer) || typeof issuer.name !== "string" || !issuer.name)) throw new TypeError(`${where} has to be a list of names with their words.`);
      for (const entry of list) onlyKnown(entry, ["name", "words"], where);
      return list.map((issuer) => ({ name: issuer.name, words: anyOf(issuer.words, where) }));
    });
    return { words, missing };
  }

  function isTooGeneral(name) {
    const text = typeof name === "string" ? normalizeText(name) : "";
    return signs(text) < 3 || EVERYDAY.some((everyday) => everyday.includes(text));
  }

  function tooGeneral(name, where) {
    if (isTooGeneral(name)) throw new TypeError(`${where} is too short or too general, so it would catch other rows.`);
  }

  // What the records carry comes first, then the private file. Nothing else is tried.
  function readProfile(recorded, supplied) {
    if (supplied !== undefined && supplied !== null && !isRecord(supplied)) throw new TypeError("profile has to hold settings by name.");
    onlyKnown(supplied, ["employerMatch", "reimbursementBelow", "autoWorkTravel", "pastEmployers", "retirementBalance", "retirementAsOf", "retirementPerPaycheck"], "profile");
    const profile = { ...(supplied || {}), ...(isRecord(recorded) ? recorded : {}) }, missing = [];
    const kinds = { employerMatch: "string", reimbursementBelow: "number", autoWorkTravel: "boolean" };
    for (const [key, kind] of Object.entries(kinds)) {
      if (profile[key] === undefined || profile[key] === null) {
        if (key !== "reimbursementBelow" || normalizeText(profile.employerMatch)) missing.push(`profile.${key}`);
      } else if (typeof profile[key] !== kind || (kind === "number" && !(profile[key] >= 0 && profile[key] < Infinity))) {
        throw new TypeError(`profile.${key} has to be a ${kind}.`);
      }
    }
    // These fit anywhere in a row's text, so a piece of an everyday word would turn refunds into pay.
    if (normalizeText(profile.employerMatch)) tooGeneral(profile.employerMatch, "profile.employerMatch");
    if (profile.pastEmployers !== undefined && profile.pastEmployers !== null) {
      if (!Array.isArray(profile.pastEmployers)) throw new TypeError("profile.pastEmployers has to be a list.");
      for (const name of profile.pastEmployers) tooGeneral(name, "profile.pastEmployers");
    }
    return { profile, missing };
  }

  // The older calculations that need the owner's words.
  function calculator(words) {
    const isLoanPayment = (text) => LOAN_PAYMENT_PATTERN.test(text) || words.loanNames.test(text);

    function automaticClassification(transaction) {
      const description = normalizeText(transaction?.description || transaction?.counterparty);
      const text = transactionText(transaction);

      const isDebtPayment = isLoanPayment(text) ||
        /\b(?:credit card payment|card payment|payment thank you|autopay payment|loan (?:pmt|payment))\b/.test(text) ||
        words.paymentCodes.test(text) || words.payments.test(text) || words.banks.test(text) || words.lenders.test(text);
      if (isDebtPayment) return "debt_payment";

      const isTransfer =
        /\b(?:online|internal|external|account|bank) transfer\b/.test(text) ||
        /\btransfer (?:to|from)\b/.test(text) ||
        words.transfers.test(text) || words.ownAccounts.test(text);
      if (isTransfer) return "transfer";

      if (transaction?.accountSubtype === "credit_card") {
        if (toNumber(transaction?.amount) >= 0) return "expense";
        const isRefund = /\b(?:refund|return|reversal|cashback|cash back|reward|merchant credit|statement credit)\b/.test(text);
        if (isRefund) return "expense";
        return /\b(?:payment|autopay)\b|\bpymt/.test(description) ? "debt_payment" : "unresolved_credit";
      }
      return toNumber(transaction?.amount) > 0 ? "expense" : "income";
    }

    function automaticSpendingType(transaction) {
      const text = transactionText(transaction);
      const isNonDiscretionary = words.needs.test(text) ||
        /\b(?:rent|mortgage|leasing|lease|utility|utilities|electric|electricity|water|sewer|gas utility|internet|mobile|wireless|phone|insurance|auto loan|car payment|vehicle payment)\b/.test(text);
      return isNonDiscretionary ? "non_discretionary" : "discretionary";
    }

    function automaticExpenseCategory(transaction, validCategories) {
      const allowed = new Set(validCategories.map((category) => category.id)).add("uncategorized");
      const providerCategory = normalizeText(transaction?.category);
      if (providerCategory && providerCategory !== "uncategorized" && allowed.has(providerCategory)) return providerCategory;
      const text = normalizeText([transaction?.description, transaction?.counterparty].filter(Boolean).join(" "));
      for (const [key, category, general] of CATEGORY_STEPS) {
        if (general?.test(text) || (key && words.categories[key].test(text))) return allowed.has(category) ? category : "uncategorized";
      }
      return "uncategorized";
    }

    function withConfirmedTransfers(transactions, rawSettings) {
      const ids = sanitizeSettings(rawSettings)[CONFIRMED_TRANSFER_IDS];
      if (!ids.size) return transactions;
      return (transactions || []).map((transaction) => ids.has(transaction?.id) ? { ...transaction, confirmedTransfer: true } : transaction);
    }

    function classifyTransaction(transaction, rawSettings) {
      const settings = sanitizeSettings(rawSettings);
      if (transaction?.confirmedCardPayment === true) return { classification: "debt_payment", source: "card_pair" };
      if (settings[CONFIRMED_TRANSFER_IDS].has(transaction?.id)) return { classification: "transfer", source: "transfer_pair" };
      const override = settings.overrides[transaction?.id];
      if (override) return { classification: override, source: "override" };

      const text = transactionText(transaction);
      const rule = settings.rules.find((candidate) => text.includes(normalizeText(candidate.match)));
      if (rule) return { classification: rule.classification, source: "rule", rule };

      const fromSetup = classifyFromProfile(transaction, text, settings.profile);
      if (transaction?.recognizedLoanPayment === true) return { classification: "debt_payment", source: "loan" };
      if (fromSetup) return { classification: fromSetup, source: "setup" };
      return { classification: automaticClassification(transaction), source: "automatic" };
    }

    function classifyFromProfile(transaction, text, profile) {
      if (!profile) return "";
      const amount = toNumber(transaction?.amount);
      if (profile.employerMatch && amount < 0 && text.includes(profile.employerMatch)) {
        return Math.abs(amount) < profile.reimbursementBelow ? "reimbursement_received" : "income";
      }
      if (amount < 0 && isPastEmployerText(text, profile)) return "income";
      if (profile.autoWorkTravel && amount !== 0 && !CARD_FEE_PATTERN.test(text) &&
        (TRAVEL_PATTERN.test(text) || words.workTravel.test(text))) {
        return "reimbursable";
      }
      return "";
    }

    function isPastEmployerText(text, profile) {
      return (profile?.pastEmployers || []).some((match) => text.includes(match));
    }

    function classifySpendingType(transaction, rawSettings) {
      const settings = sanitizeSettings(rawSettings);
      const override = settings.spendingTypeOverrides[transaction?.id];
      if (override) return { classification: override, source: "override" };

      const text = transactionText(transaction);
      const rule = settings.spendingTypeRules.find((candidate) => text.includes(normalizeText(candidate.match)));
      if (rule) return { classification: rule.classification, source: "rule", rule };

      return { classification: automaticSpendingType(transaction), source: "automatic" };
    }

    function classifyExpenseCategory(transaction, rawSettings) {
      const settings = sanitizeSettings(rawSettings);
      const override = settings.expenseCategoryOverrides[transaction?.id];
      if (override) return { classification: override, source: "override" };

      const text = transactionText(transaction);
      const rule = settings.expenseCategoryRules.find((candidate) => text.includes(normalizeText(candidate.match)));
      if (rule) return { classification: rule.classification, source: "rule", rule };

      const classification = automaticExpenseCategory(transaction, settings.expenseCategories);
      return {
        classification,
        source: classification !== "uncategorized" && normalizeText(transaction?.category) === classification ? "provider" : "automatic"
      };
    }

    function buildLearnedCategoryRules(transactions, rawSettings) {
      const settings = sanitizeSettings(rawSettings);
      const votes = new Map();
      for (const transaction of transactions || []) {
        const category = settings.expenseCategoryOverrides[transaction?.id];
        const key = merchantKey(transaction);
        if (!key || key.length < 3 || !settings.expenseCategories.some((entry) => entry.id === category)) continue;
        const categories = votes.get(key) || new Map();
        categories.set(category, (categories.get(category) || 0) + 1);
        votes.set(key, categories);
      }
      const learned = Object.create(null);
      for (const [key, categories] of votes) {
        const sorted = [...categories.entries()].sort((a, b) => b[1] - a[1]);
        if (sorted.length === 1 || sorted[0][1] > sorted[1][1]) learned[key] = sorted[0][0];
      }
      return learned;
    }

    function classifyExpenseCategoryLearned(transaction, rawSettings, learnedCategories = Object.create(null)) {
      const result = classifyExpenseCategory(transaction, rawSettings);
      if (result.source === "override" || result.source === "rule" || result.source === "provider") return result;
      const learned = learnedCategories[merchantKey(transaction)];
      return learned ? { classification: learned, source: "learned" } : result;
    }

    function accumulateClassifiedTransaction(transaction, settings, learnedCategories, target, categories, spendingTypeCategories) {
      const amount = toNumber(transaction.amount);
      const value = Math.abs(amount);
      const { classification } = classifyTransaction(transaction, settings);
      if (classification === "expense") {
        const expenseValue = amount >= 0 ? value : -value;
        target.spending += expenseValue;
        const category = classifyExpenseCategoryLearned(transaction, settings, learnedCategories).classification;
        categories[category] = (categories[category] || 0) + expenseValue;
        const spendingType = classifySpendingType(transaction, settings).classification;
        const totalKey = spendingType === "non_discretionary" ? "nonDiscretionary" : "discretionary";
        target[totalKey] += expenseValue;
        if (spendingTypeCategories) {
          spendingTypeCategories[spendingType][category] =
            (spendingTypeCategories[spendingType][category] || 0) + expenseValue;
        }
      } else if (classification === "income") {
        target.income += value;
      } else if (classification === "reimbursable") {
        target.reimbursable += amount >= 0 ? value : -value;
      } else if (classification === "reimbursement_received") {
        target.reimbursementsReceived += value;
      } else if (classification === "debt_payment" && amount > 0) {
        target.debtPayments += value;
      } else if (classification === "unresolved_credit" && amount < 0) {
        target.unresolvedCredits += value;
      } else if (classification === "transfer" && amount > 0) {
        target.transfersOut += value;
      } else if (classification === "ignore" && amount > 0) {
        target.ignoredOutflow += value;
      }
    }

    function analyzeTransactions(transactions, rawSettings, now, spendingAdjustments = [], expectedReimbursements = []) {
      const settings = sanitizeSettings(rawSettings);
      const learnedCategories = buildLearnedCategoryRules(transactions, settings);
      const range = rollingRange(settings.rollingDays, now);
      const totals = {
        income: 0,
        spending: 0,
        reimbursable: 0,
        reimbursementsReceived: 0,
        debtPayments: 0,
        unresolvedCredits: 0,
        transfersOut: 0,
        ignoredOutflow: 0,
        nonDiscretionary: 0,
        discretionary: 0
      };
      const categories = Object.create(null);
      const spendingTypeCategories = {
        non_discretionary: Object.create(null),
        discretionary: Object.create(null)
      };
      let transactionCount = 0;

      for (const transaction of transactions || []) {
        if (
          transaction?.status !== "posted" ||
          transaction.date < range.start ||
          transaction.date > range.end
        ) {
          continue;
        }
        transactionCount += 1;
        accumulateClassifiedTransaction(transaction, settings, learnedCategories, totals, categories, spendingTypeCategories);
      }

      let estimatedSpending = 0;
      for (const adjustment of spendingAdjustments || []) {
        const date = String(adjustment?.date || "").slice(0, 10);
        const amount = Math.max(0, toNumber(adjustment?.amount));
        if (!amount || date < range.start || date > range.end) continue;
        estimatedSpending += amount;
        addEstimatedSpending(totals, categories, amount, spendingTypeCategories);
      }

      for (const key of Object.keys(totals)) totals[key] = roundCents(totals[key]);
      for (const key of Object.keys(categories)) categories[key] = roundCents(categories[key]);
      for (const bucket of Object.values(spendingTypeCategories)) {
        for (const key of Object.keys(bucket)) bucket[key] = roundCents(bucket[key]);
      }
      estimatedSpending = roundCents(estimatedSpending);

      let reimbursedAmount = 0;
      for (const reimbursement of expectedReimbursements || []) {
        const date = String(reimbursement?.date || "").slice(0, 10);
        const amount = Math.max(0, toNumber(reimbursement?.amount));
        if (!amount || date < range.start || date > range.end) continue;
        reimbursedAmount += amount;
      }
      reimbursedAmount = roundCents(reimbursedAmount);

      return {
        range,
        totals: {
          ...totals,
          excludedOutflow: roundCents(totals.debtPayments + totals.transfersOut),
          net: roundCents(totals.income - totals.spending),
          spendingAfterReimbursements: roundCents(totals.spending - reimbursedAmount),
          reimbursableOutstanding: roundCents(totals.reimbursable - totals.reimbursementsReceived)
        },
        categories,
        spendingTypeCategories,
        transactionCount,
        estimatedSpending,
        expectedReimbursements: reimbursedAmount
      };
    }

    function matchTransactionsToLoans(transactions, loans, ambiguous = []) {
      const list = Array.isArray(transactions) ? transactions : [];
      const loanList = sanitizeManualLoans(loans);
      const byLoan = new Map(loanList.map((loan) => [loan.id, []]));
      if (!loanList.length) return byLoan;
      const known = new Set(loanList.map((loan) => loan.id));
      const rules = loanList.map((loan) => ({ loan, terms: loanMatchTerms(loan), lender: normalizeText(loan.lender).replace(/[^a-z0-9]+/g, " ").trim() }));

      for (const transaction of list) {
        const amount = toNumber(transaction.amount);
        if (!(amount > 0)) continue;
        if (transaction.status !== "posted" || transaction.accountSubtype === "credit_card") continue;
        if (transaction.confirmedTransfer === true) continue;

        const explicit = sanitizeLoanText(transaction.loanId, 64);
        if (explicit) {
          if (known.has(explicit)) byLoan.get(explicit).push(transaction);
          continue;
        }

        const text = transactionText(transaction);
        const descriptor = normalizeText([transaction.description, transaction.counterparty].filter(Boolean).join(" "));
        if (BANK_CHARGE_PATTERN.test(descriptor)) continue;
        if ((CARD_PAYMENT_PATTERN.test(descriptor) || words.cardNames.test(descriptor)) && !isLoanPayment(descriptor)) continue;
        const eligible = rules.filter(({ loan }) => !loan.accountId || transaction.accountId === loan.accountId);
        let candidates = eligible.filter(({ terms }) => terms.some((term) => text.includes(term)));
        if (!candidates.length && isLoanPayment(descriptor)) {
          const words = " " + descriptor.replace(/[^a-z0-9]+/g, " ").trim() + " ";
          candidates = eligible.filter(({ lender }) => lender.length >= 5 && words.includes(" " + lender + " "));
        }
        let match = candidates.length === 1 ? candidates[0] : null;
        if (candidates.length > 1 && isIsoDate(transaction.date) &&
            candidates.every(({ loan }) => loan.monthlyPayment > 0 && loan.dueDay)) {
          const [year, month, day] = transaction.date.split("-").map(Number);
          const lastDay = new Date(Date.UTC(year, month, 0)).getUTCDate();
          const scheduled = candidates.filter(({ loan }) =>
            roundCents(amount) === loan.monthlyPayment && Math.abs(day - Math.min(lastDay, loan.dueDay)) <= 3
          );
          if (scheduled.length === 1) match = scheduled[0];
        }
        if (match) byLoan.get(match.loan.id).push(transaction);
        else if (candidates.length > 1) ambiguous.push({ transaction, loanIds: candidates.map(({ loan }) => loan.id) });
      }

      for (const payments of byLoan.values()) {
        payments.sort((a, b) => String(a.date).localeCompare(String(b.date)));
      }
      return byLoan;
    }

    function withRecognizedLoanPayments(transactions, loans) {
      const matches = matchTransactionsToLoans(transactions, loans);
      const recognized = new Set([...matches.values()].flat());
      return transactions.map((transaction) => recognized.has(transaction)
        ? { ...transaction, recognizedLoanPayment: true }
        : transaction);
    }

    function isDelayedCardAccount(account) {
      return account?.subtype === "credit_card" && words.monthlyCards.test(String(account?.institution || ""));
    }

    function buildAccountTotalsCheck(accounts, options = {}) {
      const now = options.now;
      const today = localIsoDate(now);
      const displayed = options.displayed || summarizeAccountTotals(accounts);
      const issues = [];
      const notes = [];
      const describe = (account, amount, group) => {
        const asOf = String(account.balanceAt || account.balanceDate || "").slice(0, 10);
        const ageDays = asOf ? daysBetween(asOf, today) : null;
        const stale = ageDays === null || ageDays > STALE_BALANCE_DAYS;
        return {
          id: account.id,
          name: account.name || "Account",
          institution: account.institution || "",
          group,
          amount: roundCents(amount),
          asOf,
          ageDays,
          stale,
          delayed: isDelayedCardAccount(account)
        };
      };
      const cashRows = [];
      const cardRows = [];
      const excludedRows = [];
      for (const account of accounts || []) {
        if (account.type === "depository") cashRows.push(describe(account, accountBalance(account), "cash"));
        else if (account.subtype === "credit_card") cardRows.push(describe(account, creditCardDebt(account), "card"));
        else excludedRows.push(describe(account, accountBalance(account), "excluded"));
      }
      const cashFromRows = sumCents(cashRows.map((row) => row.amount));
      const debtFromRows = sumCents(cardRows.map((row) => row.amount));
      const available = cashRows.length + cardRows.length > 0;
      const checks = {
        cash: calculationStatus(displayed.cash, cashFromRows, available),
        cardDebt: calculationStatus(displayed.cardDebt, debtFromRows, available),
        position: calculationStatus(displayed.position, roundCents(cashFromRows - debtFromRows), available)
      };
      const differing = Object.values(checks).filter((check) => check.status === "difference");
      const calculation = !available
        ? calculationStatus(0, 0, false)
        : differing.length
          ? { status: "difference", label: "Difference to review", difference: differing[0].difference }
          : { status: "match", label: "Matches included accounts", difference: 0 };

      for (const row of [...cashRows, ...cardRows]) {
        if ((accounts || []).some((account) => account.id === row.id && account.syncMissing)) {
          issues.push({ severity: 2, kind: "stale_account", text: `${row.name} was not returned by the latest sync. Its last reported balance is still included.`, action: "accounts" });
        } else if (row.asOf && row.stale) {
          issues.push({ severity: 2, kind: "stale_account", text: `${row.name} balance is ${Math.round(row.ageDays)} days old (as of ${row.asOf}).`, action: "settings" });
        } else if (!row.asOf) {
          issues.push({ severity: 3, kind: "stale_account", text: `${row.name} has no balance date, so its freshness is unknown.`, action: "settings" });
        }
        if (row.delayed) {
          notes.push(`${row.name} updates monthly; its debt may not include recent purchases.`);
        }
      }
      for (const error of options.providerErrors || []) {
        issues.push({ severity: 2, kind: "provider_error", text: `Provider reported: ${String(error?.message || error?.code || "connection error").slice(0, 120)}`, action: "settings" });
      }
      if ((options.unsupportedAccounts || []).length) {
        issues.push({ severity: 2, kind: "unsupported_accounts", text: `${options.unsupportedAccounts.length} account(s) need a type and are not included in these totals.`, action: "settings" });
      }
      if (excludedRows.length) {
        notes.push(`${excludedRows.length} account(s) are neither cash nor credit cards and are not included.`);
      }
      const loans = options.loanCount || 0;
      notes.push(loans
        ? `Installment loans (${loans} in Plan) are not part of cash minus card debt.`
        : "Installment loans and other assets are not included; this is not net worth.");
      if (calculation.status === "difference") {
        issues.unshift({ severity: 0, kind: "calculation", text: `Account totals differ from their accounts by ${moneyText(roundCents(Math.abs(calculation.difference)))}.`, action: "check-accounts" });
      }
      return {
        displayed,
        rows: { cash: cashRows, card: cardRows, excluded: excludedRows },
        components: { cash: cashFromRows, cardDebt: debtFromRows, position: roundCents(cashFromRows - debtFromRows) },
        checks,
        calculation,
        notes,
        issues
      };
    }

    function loanPaymentsCountedAsSpending(transactions, rawSettings, loans, range) {
      const settings = sanitizeSettings(rawSettings);
      const ids = [];
      let amount = 0;
      if (!sanitizeManualLoans(loans).length) return { ids, amount };
      for (const payments of matchTransactionsToLoans(transactions, loans).values()) {
        for (const transaction of payments) {
          if (transaction.status !== "posted" || transaction.date < range.start || transaction.date > range.end) continue;
          if (classifyTransaction(transaction, settings).classification !== "expense") continue;
          ids.push(transaction.id);
          amount += toNumber(transaction.amount);
        }
      }
      return { ids, amount: roundCents(amount) };
    }

    function buildSpendingCheck(transactions, rawSettings, options = {}) {
      const settings = sanitizeSettings(rawSettings);
      const now = options.now;
      const range = monthRange(now);
      const spendingAdjustments = options.spendingAdjustments || [];
      const accounts = options.accounts || [];
      const learnedCategories = buildLearnedCategoryRules(transactions, settings);
      const headlineResult = analyzeTransactions(
        transactions, { ...settings, rollingDays: range.elapsedDays }, now, spendingAdjustments, []
      );
      const displayedTotal = options.displayedTotal ?? headlineResult.totals.spending;
      const accountById = new Map(accounts.map((account) => [account.id, account]));
      const delayedIds = new Set(accounts.filter(isDelayedCardAccount).map((account) => account.id));

      const purchases = [];
      const refunds = [];
      const pending = [];
      const uncategorized = [];
      const provisional = [];
      const excluded = Object.fromEntries(EXCLUDED_SPENDING_GROUPS.map((group) => [group.key, { ids: [], amount: 0 }]));
      for (const transaction of transactions || []) {
        if (!transaction || transaction.date < range.start || transaction.date > range.today) continue;
        if (transaction.status !== "posted") {
          if (transaction.status === "pending") pending.push(transaction);
          continue;
        }
        const amount = toNumber(transaction.amount);
        const { classification } = classifyTransaction(transaction, settings);
        if (classification === "expense") {
          (amount >= 0 ? purchases : refunds).push(transaction);
          if (transaction.provisional) provisional.push(transaction);
          if (amount > 0 && classifyExpenseCategoryLearned(transaction, settings, learnedCategories).classification === "uncategorized") {
            uncategorized.push(transaction);
          }
          continue;
        }
        const group = EXCLUDED_SPENDING_GROUPS.find((candidate) => candidate.test(classification));
        if (group) {
          excluded[group.key].ids.push(transaction.id);
          excluded[group.key].amount += Math.abs(amount);
        }
      }
      const estimates = spendingAdjustments
        .map((adjustment) => ({
          date: String(adjustment?.date || "").slice(0, 10),
          amount: roundCents(Math.max(0, toNumber(adjustment?.amount))),
          note: adjustment?.note || "",
          kind: adjustment?.kind || "manual"
        }))
        .filter((entry) => entry.amount > 0 && entry.date >= range.start && entry.date <= range.today);

      const purchaseTotal = sumCents(purchases.map((transaction) => toNumber(transaction.amount)));
      const refundTotal = sumCents(refunds.map((transaction) => Math.abs(toNumber(transaction.amount))));
      const estimateTotal = sumCents(estimates.map((entry) => entry.amount));
      const componentTotal = roundCents(purchaseTotal - refundTotal + estimateTotal);
      const hasRecords = (transactions || []).length > 0 || estimates.length > 0;
      const calculation = calculationStatus(displayedTotal, componentTotal, hasRecords);

      const categoryTotal = sumCents(Object.values(headlineResult.categories));
      const typeTotal = roundCents(headlineResult.totals.nonDiscretionary + headlineResult.totals.discretionary);
      const breakdowns = [
        { ...calculationStatus(displayedTotal, categoryTotal, hasRecords), key: "categories", label: "Categories", total: categoryTotal },
        { ...calculationStatus(displayedTotal, typeTotal, hasRecords), key: "types", label: "Needs + discretionary", total: typeTotal }
      ];

      const issues = [];
      const notes = [];
      if (calculation.status === "difference") {
        issues.push({ severity: 0, kind: "calculation", text: `Personal spending differs from its records by ${moneyText(Math.abs(calculation.difference))}.`, action: "check-spending" });
      }
      for (const breakdown of breakdowns) {
        if (breakdown.status === "difference") {
          issues.push({ severity: 0, kind: "calculation", text: `${breakdown.label} do not add to personal spending (off by ${moneyText(Math.abs(breakdown.difference))}).`, action: "check-spending" });
        }
      }

      const overlapIds = [];
      let overlapAmount = 0;
      for (const estimate of estimates) {
        notes.push(`Includes your ${moneyText(estimate.amount)} manual estimate (as of ${estimate.date}).`);
        for (const transaction of purchases) {
          const account = accountById.get(transaction.accountId);
          const isCard = (account?.subtype || transaction.accountSubtype) === "credit_card";
          const relevant = delayedIds.size ? delayedIds.has(transaction.accountId) : isCard;
          if (relevant && transaction.date <= estimate.date && !overlapIds.includes(transaction.id)) {
            overlapIds.push(transaction.id);
            overlapAmount += toNumber(transaction.amount);
          }
        }
      }
      if (overlapIds.length) {
        issues.push({ severity: 1, kind: "estimate_overlap", text: `Your manual estimate may overlap ${overlapIds.length} posted card purchase(s) totaling ${moneyText(roundCents(overlapAmount))}.`, action: "review-estimate", ids: overlapIds });
      }
      if (provisional.length) {
        issues.push({ severity: 2, kind: "provisional", text: `${provisional.length} provisional card-export row(s) are counted and may duplicate posted purchases.`, action: "records", ids: provisional.map((transaction) => transaction.id) });
      }
      for (const account of accounts.filter(isDelayedCardAccount)) {
        issues.push({ severity: 3, kind: "coverage_unknown", text: `${account.name || "Card"} purchase coverage is unknown; recent purchases may be missing.`, action: "cards" });
      }
      if (excluded.unresolved_credit.ids.length) {
        issues.push({ severity: 2, kind: "unresolved_credit", text: `${excluded.unresolved_credit.ids.length} card credit(s) are unclassified; spending may change after review.`, action: "records", ids: excluded.unresolved_credit.ids });
      }
      if (uncategorized.length) {
        issues.push({ severity: 4, kind: "uncategorized", text: `${uncategorized.length} purchase(s) this month are uncategorized.`, action: "records", ids: uncategorized.map((transaction) => transaction.id) });
      }
      const loanPayments = loanPaymentsCountedAsSpending(transactions, settings, options.loans, { start: range.start, end: range.today });
      if (loanPayments.ids.length) {
        issues.push({ severity: 1, kind: "loan_payment_as_spending", text: `${loanPayments.ids.length} loan payment(s) totaling ${moneyText(loanPayments.amount)} are counted as personal spending. Classify them as debt payments if they are only loan payments.`, action: "records", ids: loanPayments.ids });
      }
      if (pending.length) {
        notes.push(`${pending.length} pending transaction(s) are not counted until they post.`);
      }
      const offsets = (options.expectedReimbursements || []).filter((entry) => {
        const date = String(entry?.date || "").slice(0, 10);
        return date >= range.start && date <= range.today && toNumber(entry?.amount) > 0;
      });
      if (offsets.length) {
        notes.push(`Expected-reimbursement offsets (${moneyText(sumCents(offsets.map((entry) => toNumber(entry.amount))))}) are not subtracted here.`);
      }

      return {
        range,
        headline: roundCents(displayedTotal),
        components: { purchases: purchaseTotal, refunds: refundTotal, estimates: estimateTotal, total: componentTotal },
        records: {
          purchaseIds: purchases.map((transaction) => transaction.id),
          refundIds: refunds.map((transaction) => transaction.id),
          estimates,
          pendingCount: pending.length
        },
        excluded: EXCLUDED_SPENDING_GROUPS
          .map((group) => ({ key: group.key, label: group.label, count: excluded[group.key].ids.length, amount: roundCents(excluded[group.key].amount), ids: excluded[group.key].ids }))
          .filter((group) => group.count),
        breakdowns,
        calculation,
        notes,
        issues,
        result: headlineResult
      };
    }

    function buildNetWorth({ accounts = [], transactions = [], settings: rawSettings, loans, now } = {}) {
      const settings = sanitizeSettings(rawSettings);
      const profile = settings.profile;
      const totals = summarizeAccountTotals(accounts);
      const eligibleTransactions = (transactions || []).filter(transaction => transaction?.status === "posted" && isIsoDate(transaction.date) && transaction.date <= localIsoDate(now));
      let retirement = null;
      if (profile.retirementAsOf) {
        const paychecks = eligibleTransactions.filter((transaction) =>
          transaction?.status === "posted" && transaction.date > profile.retirementAsOf &&
          classifyTransaction(transaction, settings).classification === "income" &&
          profile.employerMatch && transactionText(transaction).includes(profile.employerMatch)).length;
        retirement = { asOf: profile.retirementAsOf, base: profile.retirementBalance, paychecks, estimate: roundCents(profile.retirementBalance + paychecks * profile.retirementPerPaycheck) };
      }
      const loanList = sanitizeManualLoans(loans);
      const matches = matchTransactionsToLoans(eligibleTransactions, loanList);
      const loanRows = loanList.map((loan) => ({
        name: loan.name,
        balance: applyPaymentsToLoan(loan, matches.get(loan.id) || []).currentBalance
      }));
      const loanTotal = sumCents(loanRows.map((row) => row.balance));
      const configured = Boolean(retirement) || loanRows.length > 0;
      return {
        configured,
        balanceFreshness: {
          oldest: accounts.map(account => account.balanceDate).filter(Boolean).sort()[0] || null,
          newest: accounts.map(account => account.balanceDate).filter(Boolean).sort().slice(-1)[0] || null,
          staleCount: accounts.filter(account => !account.balanceDate || account.balanceDate < shiftIsoDate(localIsoDate(now), -7)).length
        },
        cash: totals.cash,
        cardDebt: totals.cardDebt,
        retirement,
        loans: loanRows,
        loanTotal,
        netWorth: roundCents(totals.cash - totals.cardDebt + (retirement?.estimate || 0) - loanTotal)
      };
    }

    // Rows of the card payments the owner confirmed as pairs, if both rows still fit that decision.
    function confirmedCardPayments(accounts, transactions, overrides, decisions) {
      const accountById = new Map(accounts.map((account) => [account.id, account]));
      const rowById = new Map(transactions.map((row) => [row.id, row]));
      const issuer = (text) => words.cardIssuers.find((entry) => entry.words.test(text.toLowerCase()))?.name;
      const text = (row) => `${row.description || ""} ${row.counterparty || ""}`.toLowerCase();
      const cents = (row) => Math.round(Number(row.amount) * 100);
      const subtype = (row) => accountById.get(row.accountId)?.subtype || row.accountSubtype;
      const fits = (row) => row && row.status === "posted" && !row.provisional && String(row.id).trim() !== "" &&
        Number.isSafeInteger(cents(row)) && Number(row.amount) === cents(row) / 100 && isRealDay(row.date) &&
        (/\b(?:payment|pmt|epay|autopay)\b|\bpymt/.test(text(row)) || words.paymentCodes.test(text(row))) &&
        (!overrides[row.id] || ["debt_payment", "transfer"].includes(overrides[row.id]));
      const ids = new Set();
      for (const decision of Object.values(decisions || {})) {
        if (decision?.decision !== "confirmed") continue;
        const bank = rowById.get(decision.checkingId), card = rowById.get(decision.cardId);
        if (!fits(bank) || !fits(card) || !(cents(bank) > 0) || cents(bank) !== -cents(card)) continue;
        const account = accountById.get(card.accountId), from = issuer(text(bank));
        if (!from || from !== issuer(`${account?.institution || ""} ${account?.name || ""}`)) continue;
        if (!["checking", "savings"].includes(subtype(bank)) && accountById.get(bank.accountId)?.type !== "depository") continue;
        if (subtype(card) !== "credit_card" || daysBetween(bank.date, card.date) > 30) continue;
        if (/\b(?:refund|return|reversal|cashback|cash back|reward|merchant credit|statement credit)\b/.test(text(card))) continue;
        ids.add(bank.id).add(card.id);
      }
      return ids;
    }

    // A lender paid in two of the last three months, whose payments no longer cover this one.
    function detectMissedPayments(transactions, rawSettings, today) {
      const settings = sanitizeSettings(rawSettings);
      const lenders = new Map();
      for (const transaction of transactions || []) {
        if (transaction?.status !== "posted" || !isRealDay(transaction.date) || transaction.date > today) continue;
        if (transaction.accountSubtype === "credit_card") continue;
        const amount = toNumber(transaction.amount);
        const text = transactionText(transaction);
        if (!(amount > 0) || CARD_PAYMENT_PATTERN.test(text) || words.cardNames.test(text)) continue;
        if (classifyTransaction(transaction, settings).classification !== "debt_payment") continue;
        const key = merchantKey(transaction) || text;
        if (!lenders.has(key)) lenders.set(key, { name: String(transaction.description || key).replace(/\s+/g, " ").trim().slice(0, 40), payments: [] });
        lenders.get(key).payments.push({ id: transaction.id, date: transaction.date, amount });
      }
      const currentMonth = today.slice(0, 7);
      const recentMonths = [1, 2, 3].map((offset) => addMonthsIso(currentMonth, -offset));
      const issues = [];
      for (const lender of lenders.values()) {
        const payments = lender.payments.sort((a, b) => a.date.localeCompare(b.date));
        const last = payments[payments.length - 1];
        const monthsPaid = new Set(payments.map((payment) => payment.date.slice(0, 7)).filter((month) => recentMonths.includes(month)));
        if (monthsPaid.size < 2) continue;
        const amounts = payments.map((payment) => payment.amount).sort((a, b) => a - b);
        const median = amounts[Math.floor(amounts.length / 2)];
        if (payments.length >= 3 && last.amount > median * 3) continue;   // paid off
        const windowStart = addMonthsIso(currentMonth, -6);
        const regular = payments.filter((payment) => payment.date.slice(0, 7) >= windowStart &&
          Math.abs(payment.amount - median) <= median * 0.05);
        if (!regular.length) continue;
        const paidThrough = addMonthsIso(regular[0].date.slice(0, 7), regular.length - 1);
        const days = regular.map((payment) => Number(payment.date.slice(8, 10))).sort((a, b) => a - b);
        const dueMonth = addMonthsIso(paidThrough, 1);
        // A month without that day is due on its last one, never on a day such as 2026-11-31.
        const lastDay = new Date(Date.UTC(Number(dueMonth.slice(0, 4)), Number(dueMonth.slice(5, 7)), 0)).getUTCDate();
        const usualDay = String(Math.min(days[Math.floor(days.length / 2)], lastDay)).padStart(2, "0");
        const nextDue = `${dueMonth}-${usualDay}`;
        const overdueDays = Math.round(daysBetween(nextDue, today));
        if (today > nextDue && overdueDays > PAYMENT_GRACE_DAYS) {
          issues.push({ severity: 1, kind: "missed_payment", text: `No ${lender.name} payment seen since ${last.date}. Payments cover through ${paidThrough}; the next was due around ${nextDue}. Check it was paid.`, action: "records", ids: payments.map((payment) => payment.id) });
        }
      }
      return issues;
    }

    return { analyzeTransactions, matchTransactionsToLoans, withConfirmedTransfers, withRecognizedLoanPayments,
      buildAccountTotalsCheck, buildSpendingCheck, buildNetWorth, confirmedCardPayments, detectMissedPayments,
      automaticSpendingType, automaticExpenseCategory,
      classifyTransaction, isDelayedCardAccount, buildLearnedCategoryRules, classifyExpenseCategoryLearned };
  }

  // ---- The figures ----

  const LOAN_QUIET_DAYS = 45;
  const RETIREMENT_OLD_DAYS = 100;   // a statement every quarter
  const RECORDS_OLD_DAYS = 7;
  const RHYTHM_DAYS = 180;
  const QUIET_ACCOUNT_DAYS = 95;     // interest every quarter
  // The attention list is not finished without them. The page shows the bills, budget and runway of plan.js in cards of their own, but the list does not check them.
  const NOT_CHECKED = ["work trips and repayments", "the ledger by month", "late bills, budget and runway"];
  // Asked several times for every row, so without a Date, and remembered. Every day that a calendar has, and no other.
  const realDay = remembered((value) => {
    if (!/^\d{4}-\d\d-\d\d$/.test(value) || value.length !== 10) return false;
    const year = Number(value.slice(0, 4)), month = Number(value.slice(5, 7)), day = Number(value.slice(8));
    const days = month === 2 ? (year % 4 === 0 && (year % 100 !== 0 || year % 400 === 0) ? 29 : 28) : [4, 6, 9, 11].includes(month) ? 30 : 31;
    return month >= 1 && month <= 12 && day >= 1 && day <= days;
  });
  const isRealDay = (value) => typeof value === "string" && realDay(value);
  const isAmount = (value) => value !== null && value !== undefined && String(value).trim() !== "" &&
    Number.isFinite(Number(String(value).replace(/[$,\s]/g, "")));
  const issue = (kind, text, severity = 2) => ({ severity, kind, text, action: "accounts" });
  const figure = (value, unknown, doubts) => {
    const texts = [...new Set(doubts.map((entry) => entry.text))];
    return unknown.length ? { value: null, shown: "Not known", unknown, doubts: texts, complete: false }
      : { value: value(), unknown: [], doubts: texts, complete: texts.length === 0 };
  };

  function accountDoubts(accounts, words, missing, today) {
    const found = [];
    for (const account of accounts) {
      const name = account.name || "Account";
      const blank = String(account.ledger ?? "").trim() === "";
      if (!isAmount(account.ledger)) found.push(issue("no_balance", !blank ? `${name} has a balance that cannot be read and is counted as 0.` : isAmount(account.available)
        ? `${name} has no balance, so its available amount is used instead.` : `${name} has no balance and is counted as 0.`));
      if (!account.currency) found.push(issue("other_currency", `${name} does not say its currency and is counted as dollars.`));
      else if (account.currency !== "USD") found.push(issue("other_currency", `${name} is not in dollars and is counted as if it were.`));
      if (String(account.balanceAt || account.balanceDate || "").slice(0, 10) > shiftIsoDate(today, 1)) found.push(issue("future_balance", `${name} has a balance dated in the future.`));
      // The older app drops the sign of a card's balance, and so does the figure.
      if (account.subtype === "credit_card" && isAmount(account.ledger) && toNumber(account.ledger) > 0) found.push(issue("card_credit", `${name} was paid too much: its balance of ${moneyText(accountBalance(account))} is a credit, but it is counted as owed.`));
      if (account.type !== "depository" && account.subtype !== "credit_card") found.push(issue("excluded_account", `${name} is neither cash nor a credit card and is not included.`));
      if (account.subtype === "credit_card" && !missing.includes("words.monthlyCards") && words.monthlyCards.test(String(account.institution || ""))) {
        found.push(issue("monthly_card", `${name} reports once a month, so recent purchases may be missing.`, 3));
      }
    }
    if (missing.includes("words.monthlyCards") && accounts.some((account) => account.subtype === "credit_card")) {
      found.push(issue("monthly_card", "Which cards report only once a month is not known.", 3));
    }
    return found;
  }

  function loanDoubts(raw, loans, matches, ambiguous, today) {
    const found = [], lost = Object.keys(raw || {}).length - loans.length;
    if (lost) found.push(issue("unread_loan", `${lost} loan(s) could not be read and are not included.`));
    for (const entry of Object.values(raw || {})) {
      if (sanitizeLoan(entry) && !(isAmount(entry.apr) && toNumber(entry.apr) >= 0 && toNumber(entry.apr) <= 100)) found.push(issue("loan_rate", `${sanitizeLoan(entry).name} has no interest rate that can be right.`));
    }
    if (ambiguous.length) found.push(issue("ambiguous_payment", `${ambiguous.length} payment(s) fit more than one loan and were taken off none.`));
    for (const loan of loans) {
      const last = (matches.get(loan.id) || []).map((payment) => payment.date).filter((date) => date > loan.balanceAsOf).pop() || loan.balanceAsOf;
      if (!loan.balanceAsOf) found.push(issue("undated_loan", `${loan.name} has no date for its balance, so no payment was taken off.`));
      else if (loan.balanceAsOf > today) found.push(issue("undated_loan", `${loan.name} has a balance dated in the future.`));
      else if (daysBetween(last, today) > LOAN_QUIET_DAYS) found.push(issue("quiet_loan", `${loan.name} has had no payment or new balance for ${daysBetween(last, today)} days.`));
    }
    return found;
  }

  function retirementDoubts(profile, counted, today) {
    const day = String(profile.retirementAsOf || "").slice(0, 10), balance = profile.retirementBalance;
    if (!day && !toNumber(balance)) return [];
    const found = [], say = (text) => found.push(issue("retirement", `The retirement balance ${text}`));
    if (!isAmount(balance) || toNumber(balance) < 0) say("cannot be read and is counted as 0.");
    if (!isRealDay(day)) say(counted ? "has a date that does not exist." : "has no real date and is not counted.");
    else if (day > today) say("is dated in the future.");
    else if (daysBetween(day, today) > RETIREMENT_OLD_DAYS) say(`is ${daysBetween(day, today)} days old.`);
    if (!isAmount(profile.retirementPerPaycheck)) say("has no amount per paycheck, so nothing is added since.");
    return found;
  }

  // An account is late when it has been silent for longer than it ever was in the half year before.
  // With too few rows to know that, only after a quarter.
  function silent(days, today) {
    const newest = days[days.length - 1], recent = days.filter((day) => daysBetween(day, newest) <= RHYTHM_DAYS);
    const longest = recent.slice(1).reduce((most, day, i) => Math.max(most, daysBetween(recent[i], day)), 0);
    return daysBetween(newest, today) > (recent.length >= 4 ? Math.max(RECORDS_OLD_DAYS, longest) : QUIET_ACCOUNT_DAYS);
  }

  function spendingDoubts(transactions, accounts, range, today = range.end) {
    const found = [], known = new Set(accounts.map((account) => account.id)), used = new Set(transactions.map((row) => row.accountId));
    const inside = transactions.filter((row) => row.date >= range.start && row.date <= range.end);
    const say = (kind, rows, text) => { if (rows.length) found.push(issue(kind, `${rows.length} ${text}`)); };
    say("pending", inside.filter((row) => row.status === "pending"), "pending transaction(s) are not counted until they post.");
    say("provisional", inside.filter((row) => row.status === "posted" && row.provisional), "provisional card row(s) are counted and may be counted twice.");
    say("bad_status", inside.filter((row) => row.status !== "pending" && row.status !== "posted"), "transaction(s) are neither pending nor posted and are not counted.");
    say("bad_amount", inside.filter((row) => !isAmount(row.amount)), "transaction(s) have no amount and count as 0.");
    say("bad_date", transactions.filter((row) => !isRealDay(row.date)), "transaction(s) have no real date and may not be counted.");
    say("unknown_account", inside.filter((row) => !known.has(row.accountId)), "transaction(s) belong to an account that is not here.");
    say("future", transactions.filter((row) => isRealDay(row.date) && row.date > today), "transaction(s) are dated in the future and are not counted.");
    if (!inside.some((row) => row.status === "posted")) found.push(issue("empty_period", "No posted transaction is in this period."));
    const past = transactions.filter((row) => isRealDay(row.date) && row.date <= range.end), daysOf = new Map();
    for (const row of past) (daysOf.get(row.accountId) || daysOf.set(row.accountId, new Set()).get(row.accountId)).add(row.date);
    const newest = past.reduce((most, row) => row.date > most ? row.date : most, "");
    if (newest && daysBetween(newest, range.end) > RECORDS_OLD_DAYS) found.push(issue("old_records", `The newest transaction of all is from ${newest}.`));
    for (const account of accounts) {
      const days = [...(daysOf.get(account.id) || [])].sort();
      if (days.length && !account.closed && silent(days, range.end)) found.push(issue("silent_account", `${account.name || "Account"} has had no transaction since ${days[days.length - 1]}, which is longer than usual.`));
    }
    for (const account of accounts) if (!used.has(account.id)) found.push(issue("no_transactions", `${account.name || "Account"} has no transactions here.`));
    const first = transactions.reduce((least, row) => isRealDay(row.date) && row.date < least ? row.date : least, "9999-12-31");
    if (first > range.start) found.push(issue("short_records", `The records start on ${first}, after this period does.`));
    return found;
  }

  // The lists of plan.js. A mistake in them costs only the figures there that need them, so nothing is thrown.
  // ledger_settings.py still refuses such a file, before it is stored.
  const PLAN_LISTS = ["unlistedCards", "neverBills", "billWords"];
  function readPlan(given) {
    const lists = {}, missing = [], refused = {}, attempt = (key, run) => { try { run(); } catch (error) { if (!(error instanceof TypeError)) throw error; refused[key] = error.message; } };
    const raw = isRecord(given) ? given : {};
    if (given !== undefined && given !== null && !isRecord(given)) refused.plan = "plan has to hold the lists by name.";
    else attempt("plan", () => onlyKnown(raw, PLAN_LISTS, "plan"));
    for (const key of PLAN_LISTS) {
      if (raw[key] === undefined || raw[key] === null) missing.push(`plan.${key}`);
      else attempt(key, () => { lists[key] = anyOf(raw[key], `plan.${key}`); });
    }
    return { lists, missing, refused };
  }

  /**
   * records  the six files as GET /v1/ledger/records gives them, already parsed
   * owner    the private settings, in the form of owner.sample.json
   * now      a Date. Its day is the day in the time zone this runs in
   */
  function figures(records, owner, options) {
    return report(prepare(records, owner, options));
  }

  // Whoever holds records says that they, the settings and the time will not change, and asks many times over (SPEED-04). Then
  // the records are read once, for as long as they are kept. Nothing that reads them may change what was read.
  const held = new WeakMap();
  function hold(records, owner, { now } = {}) { held.set(records, { owner, now, base: prepare(records, owner, { now }) }); }

  // What figures() and plan.js both start from.
  function prepare(records, owner, { now } = {}) {
    const same = isRecord(records) ? held.get(records) : null;
    return same && same.owner === owner && same.now === now ? same.base : readRecords(records, owner, now);
  }

  let reads = 0;      // how often the records were read, for the speed check
  function readRecords(records, owner, now) {
    reads++;
    if (!(now instanceof Date) || !Number.isFinite(now.getTime())) throw new TypeError("Say what the time is.");
    const data = records?.["finance-data"];
    if (!isRecord(data) || !isRecord(data.accounts) || !isRecord(data.transactions)) throw new TypeError("These are not the finance records.");
    if (![...Object.values(data.accounts), ...Object.values(data.transactions)].every(isRecord)) throw new TypeError("The finance records hold an account or a transaction that cannot be read.");
    if (owner !== undefined && owner !== null && !isRecord(owner)) throw new TypeError("The owner's settings have to be one object.");
    onlyKnown(owner, ["profile", "words", "plan"], "The file");
    const plan = readPlan(owner?.plan);
    const { words, missing: noWords } = readWords(owner?.words);
    const { profile, missing: noProfile } = readProfile(records["analysis-settings"]?.profile, owner?.profile);
    const lacks = [...noProfile, ...noWords], has = (name) => !lacks.includes(name);
    const settings = sanitizeSettings({ ...records["analysis-settings"], profile });
    const older = calculator(words), today = localIsoDate(now);
    const accounts = Object.values(data.accounts), loans = sanitizeManualLoans(data.manualLoans);
    const noLoanWords = loans.length ? ["words.cardNames", "words.loanNames"].filter((name) => !has(name)) : [];
    const noLoanBalance = Object.values(data.manualLoans || {}).filter((entry) => sanitizeLoan(entry) && !(isAmount(entry.startingBalance) && toNumber(entry.startingBalance) >= 0))
      .map((entry) => `${sanitizeLoan(entry).name} has no balance that can be read.`);

    // The older app's steps, in its order. A later one depends on the one before.
    let transactions = older.withConfirmedTransfers(mergeTransactionOverrides(
      Object.values(data.transactions).map((row) => ({ ...row, accountSubtype: data.accounts[row.accountId]?.subtype || row.accountSubtype || "other" }))
        .sort((a, b) => String(b.date).localeCompare(String(a.date)) || String(b.id).localeCompare(String(a.id))),
      records["transaction-overrides"] || {}), settings);
    if (!noLoanWords.length) transactions = older.withRecognizedLoanPayments(transactions, loans);
    if (!lacks.length) {
      const paired = older.confirmedCardPayments(accounts, transactions, settings.overrides, records["card-payment-decisions"]);
      transactions = transactions.map((row) => paired.has(row.id) ? { ...row, confirmedCardPayment: true } : row);
    }

    const estimates = data.manualSpendingEstimate ? [{ ...data.manualSpendingEstimate, kind: "manual", estimated: true }] : [];
    const expected = Object.values(data.expectedReimbursements || {});
    const connected = accounts.some((account) => account.source !== "statements");
    const counted = has("words.monthlyCards") ? older : calculator({ ...words, monthlyCards: { test: () => false } });
    const totalsOf = (list) => counted.buildAccountTotalsCheck(list, { now, displayed: summarizeAccountTotals(list), providerErrors: data.providerErrors || [],
      unsupportedAccounts: Object.values(data.unsupportedAccounts || {}), loanCount: loans.length });
    const totals = totalsOf(accounts);

    const sync = syncFreshnessIssues({ lastSync: data.lastSync, connected, now });
    if (connected && data.lastSync && !(Date.parse(data.lastSync) <= now.getTime() + 86400000)) sync.push(issue("bad_sync", "The time of the last update cannot be right.", 1));
    const failed = data.lastSyncAttempt?.status === "failed" ? [issue("failed_sync", "The last update failed.", 1)] : [];
    // A closed account keeps its last balance for good, so its age is not a doubt.
    const old = [...sync, ...failed, ...totalsOf(accounts.filter((account) => !account.closed)).issues];
    const accountGaps = accountDoubts(accounts, words, noWords, today);
    const noAccounts = accounts.length ? [] : ["No accounts are here."];
    const raw = records["analysis-settings"] || {}, lists = ["rules", "spendingTypeRules", "expenseCategoryRules"], choices = ["overrides", "spendingTypeOverrides", "expenseCategoryOverrides"];
    const tooMany = lists.some((key) => (raw[key] || []).length > 250) || choices.some((key) => Object.keys(raw[key] || {}).length > 10000)
      ? [issue("too_many_rules", "There are more rules or choices than are read, so the last ones are not used.")] : [];
    const unknownSpending = [...lacks, ...(transactions.length ? [] : ["No transactions are here."])];
    const month = unknownSpending.length ? null : older.buildSpendingCheck(transactions, settings, { now, accounts, spendingAdjustments: estimates, expectedReimbursements: expected, loans });
    const thisMonth = monthRange(now);
    const guessed = (range) => estimates.filter((entry) => entry.date >= range.start && entry.date <= range.end && toNumber(entry.amount) > 0)
      .map((entry) => issue("estimate", `Includes your own estimate of ${moneyText(toNumber(entry.amount))}.`));
    const spent = (range) => [...old, ...tooMany, ...accountGaps.filter((entry) => entry.kind === "monthly_card"), ...guessed(range), ...spendingDoubts(transactions, accounts, range)];
    const review = (check) => (check?.issues || []).filter((entry) => !["uncategorized", "coverage_unknown", "provisional"].includes(entry.kind));
    const monthDoubts = [...spent({ start: thisMonth.start, end: thisMonth.today }), ...review(month)];
    return { records, data, now, today, plan, profile, lacks, words, settings, older, accounts, loans, noLoanWords, noLoanBalance, transactions, estimates, expected, connected,
      totals, sync, failed, old, accountGaps, noAccounts, tooMany, unknownSpending, month, monthDoubts, guessed, spent, review };
  }

  // What the rule for work travel decides, whether it is on or off: the payments it keeps out of spending, less the refunds
  // that spending would take off, and the refunds that would count as something else once it is off.
  function travelRows(rows, older, settings) {
    // Cleaned once here. A copy that is not would be cleaned again for every row.
    const under = (on) => sanitizeSettings({ ...settings, profile: { ...settings.profile, autoWorkTravel: on } }), on = under(true), off = under(false);
    const ruled = rows.filter((row) => { const found = older.classifyTransaction(row, on); return found.source === "setup" && found.classification === "reimbursable"; });
    const spent = ruled.filter((row) => older.classifyTransaction(row, off).classification === "expense"), paid = (row) => toNumber(row.amount) > 0;
    const stray = ruled.filter((row) => !paid(row) && ["income", "unresolved_credit"].includes(older.classifyTransaction(row, off).classification));
    return { rows: spent.filter(paid).length, refunds: spent.filter((row) => !paid(row)).length, total: sumCents(spent.map((row) => toNumber(row.amount))), stray: stray.length, strayTotal: sumCents(stray.map((row) => -toNumber(row.amount))) };
  }

  function report({ data, now, today, plan, profile, lacks, settings, older, accounts, loans, noLoanWords, noLoanBalance, transactions, estimates, expected, connected,
    totals, sync, failed, old, accountGaps, noAccounts, tooMany, unknownSpending, month, monthDoubts, guessed, spent, review }) {
    const paid = transactions.filter((row) => row.status === "posted" && isIsoDate(row.date) && row.date <= today), ambiguous = [];
    const matches = noLoanWords.length ? new Map() : older.matchTransactionsToLoans(paid, loans, ambiguous);
    const loanGaps = noLoanWords.length ? [] : loanDoubts(data.manualLoans, loans, matches, ambiguous, today);
    const noRetirement = settings.profile.retirementAsOf ? lacks : [];
    const retirementGaps = retirementDoubts(profile, Boolean(settings.profile.retirementAsOf), today);
    const unknownWorth = [...new Set([...noAccounts, ...noLoanWords, ...noLoanBalance, ...noRetirement])];

    const window = rollingRange(settings.rollingDays, now);
    const missed = unknownSpending.length ? [] : older.detectMissedPayments(transactions, settings, today);
    const rolling = unknownSpending.length ? null : older.analyzeTransactions(transactions, settings, now, estimates, expected);
    // Last month, by the same rules. The age of a balance says nothing about it, but an update before its end does.
    const lastEnd = new Date(now.getFullYear(), now.getMonth(), 0, 12), last = monthRange(lastEnd);
    // Worked out when first asked for: the top cards need none of last month, the travel rule or the list, which each go through many rows (SPEED-06).
    const once = (work) => { let made; return () => made === undefined ? (made = work()) : made; };
    const previous = once(() => unknownSpending.length ? null : older.buildSpendingCheck(transactions, settings, { now: lastEnd, accounts, spendingAdjustments: estimates, expectedReimbursements: expected, loans }));
    const synced = new Date(data.lastSync || NaN), syncDay = Number.isFinite(synced.getTime()) ? localIsoDate(synced) : "";
    const early = connected && syncDay <= last.end ? [issue("early_sync", "The last update was before this month was over.")] : [];
    const lasting = old.filter((entry) => ["provider_error", "unsupported_accounts", "bad_sync"].includes(entry.kind));
    const credits = rolling?.totals.unresolvedCredits ? [issue("unresolved_credit", `Card credits of ${moneyText(rolling.totals.unresolvedCredits)} are unclassified and not counted.`)] : [];

    const learned = lacks.length ? null : older.buildLearnedCategoryRules(transactions, settings);
    const listed = () => transactions.map((row) => {
      const kind = learned && older.classifyTransaction(row, settings).classification;
      return { id: row.id, date: row.date, text: row.counterparty || row.description || "", detail: row.description || "", accountId: row.accountId, account: data.accounts[row.accountId]?.name || "",
        amount: isAmount(row.amount) ? toNumber(row.amount) : null, status: row.status, provisional: Boolean(row.provisional), note: row.note || "",
        kind, category: kind === "expense" ? older.classifyExpenseCategoryLearned(row, settings, learned).classification : null };
    });

    const missing = lacks.length ? [issue("missing_settings", "Atlas lacks some private settings, so some figures are not known.", 1)] : [];
    const travel = once(() => lacks.length ? null : { on: settings.profile.autoWorkTravel, ...travelRows(transactions.filter((row) => row.status === "posted" && row.date <= today), older, settings) });
    const lastMonth = once(() => figure(() => {
      const { result, issues, ...rest } = previous();
      return { ...rest, categories: result.categories };
    }, unknownSpending, [...lasting, ...early, ...tooMany, ...accountGaps.filter((entry) => entry.kind === "monthly_card"), ...guessed(last), ...spendingDoubts(transactions, accounts, last, today), ...review(previous())]));
    const rows = once(listed);
    return {
      today,
      missing: lacks,
      // The rule that takes every hotel and flight for work travel: whether it is on, and what it is about. Null is not known.
      get travel() { return travel(); },
      refused: Object.values(plan.refused),
      labels: Object.fromEntries(settings.expenseCategories.map((category) => [category.id, category.label])),
      accounts: figure(() => ({ cash: totals.displayed.cash, cardDebt: totals.displayed.cardDebt, position: totals.displayed.position,
        rows: totals.rows, calculation: totals.calculation, notes: totals.notes }), noAccounts, [...old, ...accountGaps]),
      loans: figure(() => {
        const rows = loans.map((loan) => {
          const { currentBalance, paymentCount, lastPaymentDate } = applyPaymentsToLoan(loan, matches.get(loan.id));
          return { name: loan.name, balance: currentBalance, balanceAsOf: loan.balanceAsOf, paymentCount, lastPaymentDate };
        });
        return { rows, total: sumCents(rows.map((row) => row.balance)) };
      }, [...noLoanWords, ...noLoanBalance], [...(loans.length ? old : []), ...loanGaps]),
      netWorth: figure(() => {
        const { cash, cardDebt, retirement, loanTotal, netWorth } = older.buildNetWorth({ accounts, transactions, settings, loans, now });
        return { cash, cardDebt, retirement, loanTotal, netWorth };
      }, unknownWorth, [...old, ...accountGaps, ...loanGaps, ...retirementGaps]),
      spending: figure(() => rolling, unknownSpending, [...spent(window), ...credits]),
      month: figure(() => {
        const { result, issues, ...rest } = month;
        return { ...rest, categories: result.categories };
      }, unknownSpending, monthDoubts),
      get lastMonth() { return lastMonth(); },
      get transactions() { return rows(); },
      attention: {
        items: collectAttentionItems(totals.issues.filter((entry) => entry.kind === "calculation"), missed, sync, month?.issues.filter((entry) => entry.kind !== "calculation" && entry.kind !== "uncategorized") || [],
          totals.issues.filter((entry) => entry.kind !== "calculation"), missing, failed, accountGaps.filter((entry) => entry.kind !== "monthly_card"), loanGaps, noLoanBalance.map((text) => issue("unread_loan", text)), retirementGaps),
        notChecked: lacks.length ? ["missed payments", ...NOT_CHECKED] : NOT_CHECKED
      }
    };
  }

  // Whether the private settings can hold this name as a word that fits it, for the two lists the page asks about (FIN-18).
  function canName(name) {
    try { return anyOf([normalizeText(name)], "name").test(normalizeText(name)); } catch (error) { if (error instanceof TypeError) return false; throw error; }
  }

  return { figures, parts: { canName, anyOf, forget, RECORDS_OLD_DAYS, hold, reads: () => reads, prepare, figure, issue, spendingDoubts, accountBalance, summarizeAccountTotals, sanitizeSettings, moneySetting, monthRange, localIsoDate, isoDate, shiftIsoDate, addMonthsIso, daysBetween,
    isIsoDate, isRealDay, isAmount, isRecord, isTooGeneral, EVERYDAY, toNumber, roundCents, sumCents, moneyText, normalizeText, transactionText, merchantKey, creditCardDebt, DEFAULT_EXPENSE_CATEGORY_DEFINITIONS,
    sanitizeManualLoans, loanMatchTerms, applyPaymentsToLoan, loanDoubts } };
}));
