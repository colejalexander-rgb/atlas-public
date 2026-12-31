// SUBS-01. The charges that come again and again, which of them cost more than before and which are easy to have forgotten.
// figures.js reads the records and says what each row counts as, and plan.js knows what the owner entered. Both have to be
// loaded before this file. These rules are Atlas's own, not the older app's. What they are is in SUBSCRIPTIONS.md.
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory(require("./figures.js"), require("./plan.js"));
  else root.FinanceSubscriptions = factory(root.FinanceFigures, root.FinancePlan);
}(typeof globalThis === "object" ? globalThis : this, (figuresModule, planModule) => {
  "use strict";
  const { prepare, figure, issue, spendingDoubts, shiftIsoDate, addMonthsIso, daysBetween, isRealDay, isRecord, isTooGeneral, toNumber, normalizeText, transactionText, merchantKey } = figuresModule.parts;
  const { sanitizeRunway, sanitizeManualBills, commitmentMatches, monthEnd } = planModule.parts;

  // The days between two charges, how late one may be before it has stopped, how many come in a year and how many are needed.
  // Of a pace with "two", two charges are enough when the merchant charged nothing else.
  const PACES = [
    { id: "week", usual: 7, days: 7, min: 6, max: 8, late: 5, times: 52, need: 4 },
    { id: "two_weeks", usual: 14, days: 14, min: 12, max: 16, late: 7, times: 26, need: 4 },
    { id: "month", usual: 30.4, months: 1, min: 25, max: 36, late: 10, times: 12, need: 3, two: true, skips: true },
    { id: "two_months", usual: 61, months: 2, min: 55, max: 67, late: 15, times: 6, need: 3 },
    { id: "quarter", usual: 91, months: 3, min: 84, max: 98, late: 20, times: 4, need: 3, two: true },
    { id: "half_year", usual: 182.5, months: 6, min: 172, max: 192, late: 30, times: 2, need: 3, two: true },
    { id: "year", usual: 365, months: 12, min: 350, max: 380, late: 30, times: 1, need: 3, two: true },
  ];
  const FOUR_WEEKS = { id: "four_weeks", days: 28, late: 10, times: 13 };
  const SHOPS = new Set(["groceries", "dining", "alcohol", "transportation"]);
  const BILLS = new Set(["housing", "utilities", "insurance", "car", "health", "fees_interest"]);
  const NOT_SMALL = new Set(["housing", "utilities", "insurance"]);
  const NEVER = /\b(?:atm|epayment|e payment|interest charge)\b/;   // as in plan.js
  const MOST_TWICE = 2;            // a price that jumps further is not the same charge,
  const MOST_ALONE = 5;            // or this far, when many charges or a bill are all the merchant has and keep one pace
  const WAY_NEED = 6, VARY_NEED = 6, BILL_VARY_NEED = 4;
  const LARGEST = 1e10;            // in cents. More than this is not a purchase
  const JITTER = 0.01;             // a difference up to this share is the same price
  const AT_ONCE = 3;               // more charges of one price at a time are shopping
  const SHOP_NEED = 5;
  const DAY_ROOM = 5, CLOSE_ROOM = 3, DAY_MAY_MOVE = 6;
  const REFUND_DAYS = 60, BREAK_DAYS = 380;
  const SMALL = 1500, YEAR_BACK = 350, LONG_DAYS = 180, NEW_DAYS = 60, CARD_DAYS = 90, SHORT_RECORDS = 385, LOOK_BACK = 5 * 366, STOPPED_DAYS = 365;

  const dollars = (n) => n / 100;
  const total = (list, of) => list.reduce((sum, entry) => sum + of(entry), 0);
  const samePrice = (a, b) => Math.abs(a - b) <= Math.max(a, b) * JITTER;
  const within = (a, b, most = MOST_TWICE) => Math.max(a, b) <= Math.min(a, b) * most;
  const changesIn = (charges) => charges.slice(1).filter((charge, i) => !samePrice(charges[i].cents, charge.cents)).length;
  // A price that is mostly the same, or only ever goes one way. Shorter paces need some charges to tell that from chance.
  function steady({ pace, charges }) {
    const steps = charges.length - 1, changes = changesIn(charges);
    if (steps < 2 || changes < 2 || changes * 3 <= steps) return true;
    const moves = charges.slice(1).map((charge, i) => samePrice(charges[i].cents, charge.cents) ? 0 : Math.sign(charge.cents - charges[i].cents)).filter(Boolean);
    return moves.every((move) => move === moves[0]) && (pace.times <= 4 || charges.length >= WAY_NEED);
  }

  // ---- Which rows ----

  const merchantOf = (row) => merchantKey({ counterparty: normalizeText(row.counterparty), description: row.description }).trim();

  function readCharges({ older, settings, transactions, today }, items, loans, dismissed, never) {
    const learned = older.buildLearnedCategoryRules(transactions, settings), groups = new Map(), refunds = [];
    const texts = [...new Set(items.filter((item) => !item.matchAmount).map((item) => normalizeText(item.match)))].filter((text) => text && !isTooGeneral(text)).sort((a, b) => b.length - a.length);
    const isLoan = (cents, text) => loans.some((item) => (item.matchAmount || !isTooGeneral(normalizeText(item.match))) && commitmentMatches(item, normalizeText(item.match), cents / 100, text));
    let nameless = 0;
    for (const row of transactions) {
      const cents = Math.round(toNumber(row.amount) * 100);
      if (row.status !== "posted" || !isRealDay(row.date) || row.date > today || row.date < shiftIsoDate(today, -LOOK_BACK) || !cents || Math.abs(cents) > LARGEST) continue;
      const kind = older.classifyTransaction(row, settings).classification, text = transactionText(row), merchant = merchantOf(row);
      const entered = cents > 0 && kind === "transfer" && items.some((item) => commitmentMatches(item, normalizeText(item.match), cents / 100, text));   // such as a rent
      if (cents > 0 && (kind !== "expense" && !entered || isLoan(cents, text))) continue;
      if (!merchant) { if (cents > 0) nameless++; continue; }
      if (NEVER.test(merchant) || never?.test(merchant)) continue;
      // What the owner entered finds its charges also under another name of the merchant.
      const found = texts.find((one) => text.includes(one)), key = found ? `=${found}` : merchant;
      if (cents < 0) { refunds.push({ key, cents: -cents, date: row.date }); continue; }
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push({ id: row.id, date: row.date, day: Date.parse(`${row.date}T00:00:00Z`) / 86400000, cents, text, accountId: row.accountId, merchant,
        name: String(normalizeText(row.counterparty) ? row.counterparty : row.description).replace(/\s+/g, " ").trim().slice(0, 60), category: () => older.classifyExpenseCategoryLearned(row, settings, learned).classification });
    }
    for (const group of groups.values()) group.sort((a, b) => a.day - b.day || String(a.id).localeCompare(String(b.id)));
    takeRefunded(groups, refunds);
    joinRenamed(groups, items);
    // One charge can have had several names. The owner leaves it out by any of them.
    for (const [key, group] of groups) if (!group.length || group.some((charge) => dismissed.has(charge.merchant))) groups.delete(key);
    return { groups, nameless };
  }

  // An entry whose amount has to fit finds its charges after the merchant's name changed: one name ends before the next begins.
  function joinRenamed(groups, items) {
    for (const item of items.filter((one) => one.matchAmount)) {
      const match = normalizeText(item.match);
      if (!match || isTooGeneral(match)) continue;
      const names = [...groups].filter(([, group]) => group.some((charge) => commitmentMatches(item, match, charge.cents / 100, charge.text))).sort((a, b) => a[1][0].day - b[1][0].day);
      for (let i = 1, into = names[0]; i < names.length; i++) {
        if (names[i][1][0].day <= into[1][into[1].length - 1].day) { into = names[i]; continue; }
        into[1].push(...names[i][1]);
        groups.delete(names[i][0]);
      }
    }
  }

  // A refund takes away the newest charge of exactly its amount in the days before it.
  function takeRefunded(groups, refunds) {
    const byPrice = new Map();
    for (const refund of refunds.sort((a, b) => a.date.localeCompare(b.date))) {
      const group = groups.get(refund.key);
      if (!group) continue;
      const at = `${refund.key}|${refund.cents}`;
      if (!byPrice.has(at)) byPrice.set(at, group.filter((charge) => charge.cents === refund.cents));
      const same = byPrice.get(at);
      let i = same.length - 1;
      while (i >= 0 && (same[i].date > refund.date || same[i].refunded)) i--;
      if (i >= 0 && daysBetween(same[i].date, refund.date) <= REFUND_DAYS) same[i].refunded = true;
    }
    for (const [key, group] of groups) if (group.some((charge) => charge.refunded)) groups.set(key, group.filter((charge) => !charge.refunded));
  }

  // ---- Which of them come again ----

  const fits = (pace, gap) => gap >= pace.min && gap <= pace.max;
  const skipFits = (pace, gap) => pace.skips && gap >= pace.min * 2 + 5 && gap <= pace.max * 2 - 5;
  const fewSkips = (skips, steps) => skips * 4 <= steps;

  // All charges of a merchant as one, if each comes when the pace says.
  function wholeGroup(group) {
    const most = group.length >= WAY_NEED || BILLS.has(group[group.length - 1].category()) ? MOST_ALONE : MOST_TWICE;
    for (const pace of PACES) {
      let skips = 0;
      const fit = group.slice(1).every((charge, i) => { const gap = charge.day - group[i].day; return within(charge.cents, group[i].cents, most) && (fits(pace, gap) || skipFits(pace, gap) && ++skips > 0); });
      if (fit && fewSkips(skips, group.length - 1)) return pace;
    }
    return null;
  }

  // One on the 1st and one on the 16th, and not one every 14 days.
  function twiceAMonth(charges) {
    if (charges.length < 6) return null;
    const month = PACES.find((pace) => pace.id === "month"), gaps = charges.slice(1).map((charge, i) => charge.day - charges[i].day);
    if (gaps.some((gap) => gap < 10 || gap > 20) || gaps.filter((gap) => gap === 14).length * 5 > gaps.length * 3) return null;
    const halves = [0, 1].map((turn) => charges.filter((_, i) => i % 2 === turn));
    return halves.every((half) => half.slice(1).every((charge, i) => fits(month, charge.day - half[i].day)) && !everyFourWeeks(half) && nearOneDay(half) && steady({ pace: month, charges: half }))
      ? halves.map((half) => ({ pace: month, charges: half })) : null;
  }

  // Two charges that take turns, such as one on the 5th and one on the 20th, look like one that comes twice as often.
  function takingTurns(group, pace) {
    const slower = PACES.find((other) => other.id === { two_weeks: "month", month: "two_months", quarter: "half_year", half_year: "year" }[pace.id]);
    if (!slower || group.length < 4) return null;
    const halves = [0, 1].map((turn) => group.filter((_, i) => i % 2 === turn)), changes = changesIn(halves[0]) + changesIn(halves[1]);
    const keeps = halves.every((half) => half.slice(1).every((charge, i) => fits(slower, charge.day - half[i].day)) && oneDay(slower, half));
    const ownPrices = changesIn(group) * 2 > group.length - 1 && changes * 3 <= group.length - 2;
    return keeps && ownPrices ? halves.map((charges) => ({ pace: slower, charges })) : null;
  }

  // The charge that follows this one at the pace: the nearest to the day it is due. One payment may be missing.
  function following(pace, charges, at) {
    let found = null, skipped = null;
    for (let i = at + 1; i < charges.length; i++) {
      const gap = charges[i].day - charges[at].day;
      if (gap > pace.max && (found !== null || !pace.skips || gap > pace.max * 2)) break;
      const off = (usual) => Math.abs(gap - usual);
      if (fits(pace, gap)) { if (found === null || off(pace.usual) < Math.abs(charges[found].day - charges[at].day - pace.usual)) found = i; }
      else if (skipped === null && skipFits(pace, gap)) skipped = i;
    }
    return found !== null ? { at: found, skip: 0 } : skipped !== null ? { at: skipped, skip: 1 } : null;
  }

  // Charges of one price that keep a pace. The longest first, then what is left.
  function runsOf(charges) {
    const turns = twiceAMonth(charges);
    if (turns) return turns;
    const runs = [], span = charges[charges.length - 1].day - charges[0].day;
    if (charges.length > AT_ONCE * (span / PACES[0].min + 1)) return runs;
    let left = charges;
    while (left.length > 1 && runs.length < AT_ONCE * 2) {
      let best = null;
      for (const pace of PACES) for (let start = 0; start < left.length - (best ? best.charges.length : 1); start++) {
        const chain = [left[start]];
        let skips = 0;
        for (let next = following(pace, left, start); next; next = following(pace, left, next.at)) { chain.push(left[next.at]); skips += next.skip; }
        if (chain.length > 1 && fewSkips(skips, chain.length - 1) && (!best || chain.length > best.charges.length)) best = { pace, charges: chain };
      }
      if (!best) break;
      runs.push(best);
      const taken = new Set(best.charges);
      left = left.filter((charge) => !taken.has(charge));
    }
    // One price paid at many other times too is shopping. Among many charges some keep a pace by chance, so those have to keep it closely.
    const close = runs.length < 2 && !left.length ? runs : runs.filter(({ pace, charges: kept }) => pace.months ? nearOneDay(kept, CLOSE_ROOM) : kept.slice(1).every((charge, i) => Math.abs(charge.day - kept[i].day - pace.days) <= 1));
    return total(close, (run) => run.charges.length) * 4 >= charges.length * 3 ? close : [];
  }

  // Several things of one merchant: first those of one price, then a price that takes over from another.
  function severalOf(group) {
    const prices = new Map();
    for (const charge of group) (prices.get(charge.cents) || prices.set(charge.cents, []).get(charge.cents)).push(charge);
    const runs = [...prices.values()].flatMap((charges) => charges.length > 1 ? runsOf(charges) : []).sort((a, b) => a.charges[0].day - b.charges[0].day);
    const inRuns = new Set(runs.flatMap((run) => run.charges)), loose = group.filter((charge) => !inRuns.has(charge));
    // One loose charge is taken for a new price only where hardly anything else is bought.
    const singles = loose.length * 5 <= group.length ? loose.map((charge) => ({ pace: null, charges: [charge] })) : [];
    const waiting = new Set([...runs, ...singles]), found = [];
    for (const run of [...waiting].sort((a, b) => a.charges[0].day - b.charges[0].day)) {
      if (!waiting.has(run)) continue;
      waiting.delete(run);
      const charges = [...run.charges];
      let pace = run.pace, broken = false;
      for (;;) {
        const last = charges[charges.length - 1];
        const next = [...waiting].filter((other) => (pace || other.pace) && (!pace || !other.pace || pace === other.pace) && fits(pace || other.pace, other.charges[0].day - last.day) && within(last.cents, other.charges[0].cents))
          .sort((a, b) => b.charges.length - a.charges.length || Math.abs(a.charges[0].cents - last.cents) - Math.abs(b.charges[0].cents - last.cents))[0];
        // The same price again after a break is the same charge.
        const again = next ? null : [...waiting].find((other) => pace?.months && charges.length >= pace.need && other.pace === pace && other.charges[0].cents === last.cents && other.charges[0].day - last.day > pace.max && other.charges[0].day - last.day <= BREAK_DAYS && oneDay(pace, charges) && oneDay(pace, other.charges));
        if (again) { waiting.delete(again); charges.push(...again.charges); broken = true; continue; }
        if (!next) break;
        waiting.delete(next);
        pace = pace || next.pace;
        charges.push(...next.charges);
      }
      if (pace) found.push({ pace, charges, broken });
    }
    return found;
  }

  // Whether all fall near one day of the month, or 28 days apart. A long monthly run may have moved to another day once.
  function oneDay(pace, charges) {
    if (!pace.months || pace.months === 1 && (charges.length >= DAY_MAY_MOVE || everyFourWeeks(charges))) return true;
    return nearOneDay(charges);
  }
  function nearOneDay(charges, room = DAY_ROOM) {
    const days = charges.map((charge) => Number(charge.date.slice(8)));
    return days.some((day) => days.every((other) => Math.min(Math.abs(other - day), 30.4 - Math.abs(other - day)) <= room));
  }
  const everyFourWeeks = (charges) => charges.slice(1).every((charge, i) => [27, 0, 1].includes((charge.day - charges[i].day) % 28));

  function seriesOf(group) {
    if (group.length < 2) return [];
    const pace = wholeGroup(group);
    const alone = Boolean(pace), candidates = twiceAMonth(group) || (pace ? takingTurns(group, pace) || [{ pace, charges: group }] : severalOf(group));
    return candidates.filter(({ pace, charges, broken }) => {
      const n = charges.length, category = charges[n - 1].category(), shop = SHOPS.has(category), even = steady({ pace, charges });
      if (!broken && !oneDay(pace, charges)) return false;
      // Something bought in a shop a few times a year is not a subscription yet.
      if (!alone && pace.times <= 6 && category !== "subscriptions") return false;
      if (n === 2) return pace.two && !shop && (pace.id === "year" && within(charges[0].cents, charges[1].cents) || samePrice(charges[0].cents, charges[1].cents)) && (alone || category === "subscriptions");
      if (shop && (!even || pace.times > 13 || n < SHOP_NEED)) return false;
      return n >= (even ? pace.need : BILLS.has(category) || pace.times <= 4 ? BILL_VARY_NEED : VARY_NEED);
    }).map(({ pace, charges }) => ({ pace: pace.id === "month" && charges.length > 3 && everyFourWeeks(charges) ? FOUR_WEEKS : pace, charges, even: steady({ pace, charges }) }));
  }

  // ---- What each one is ----

  // The same day again. After the last day of a short month it is the day of the charges before.
  function nextAfter(charges, pace) {
    const { date } = charges[charges.length - 1];
    if (pace.days) return shiftIsoDate(date, pace.days);
    const month = addMonthsIso(date.slice(0, 7), pace.months), ends = date === monthEnd(date.slice(0, 7));
    const usual = ends ? charges.slice(-4).map((charge) => charge.date.slice(8)).sort().pop() : date.slice(8);
    return [`${month}-${usual}`, monthEnd(month)].sort()[0];
  }

  const percent = (from, to) => Math.round((to - from) * 1000 / from) / 10;

  function describe({ pace, charges, even }, items, bills, through) {
    const first = charges[0], last = charges[charges.length - 1], yearAgo = shiftIsoDate(last.date, -YEAR_BACK);
    const recent = charges.filter((charge) => charge.date > yearAgo), average = Math.round(total(recent, (charge) => charge.cents) / recent.length);
    const cents = even ? last.cents : average, next = nextAfter(charges, pace), category = last.category();
    const changes = even ? charges.slice(1).flatMap((charge, i) => samePrice(charges[i].cents, charge.cents) ? [] : [{ date: charge.date, from: charges[i].cents, to: charge.cents }]) : [];
    // The price a year before the last charge. Small steps add up here, though none of them is a change by itself.
    const before = charges.filter((charge) => charge.date <= yearAgo).pop() || first, up = changes.filter((change) => change.to > change.from && change.date > before.date).pop();
    const rose = even && last.cents > before.cents && !samePrice(before.cents, last.cents);
    const texts = items.map((item) => ({ item, match: normalizeText(item.match) })).filter(({ item, match }) => match && (item.matchAmount || !isTooGeneral(match)));
    // The longest text says most. Of equal ones the nearest amount.
    const entryFor = (charge) => texts.filter((one) => commitmentMatches(one.item, one.match, charge.cents / 100, charge.text))
      .sort((a, b) => b.match.length - a.match.length || Math.abs(a.item.amount * 100 - charge.cents) - Math.abs(b.item.amount * 100 - charge.cents))[0]?.item || null;
    let item = null;
    for (let i = charges.length - 1; i >= 0 && !item; i--) item = entryFor(charges[i]);
    const words = (text) => ` ${normalizeText(text).replace(/[^\p{L}\p{N}]+/gu, " ").trim()} `;
    const named = (one) => !isTooGeneral(one.name) && words(last.text).includes(words(one.name));
    item = item || items.find((one) => !one.match && named(one)) || null;
    const bill = item ? null : bills.find(named) || null;
    const kind = item ? (item.kind === "subscription" ? "subscription" : "bill") : BILLS.has(category) ? "bill" : "subscription";
    return { cents, last, first, charges, pace, item, bill, category, even, value: {
      id: `${last.merchant}|${pace.id}|${last.id}`, key: last.merchant, name: item?.name || last.name, kind, category, every: pace.id, amount: dollars(cents), varies: even ? null : { low: dollars(Math.min(...recent.map((charge) => charge.cents))), high: dollars(Math.max(...recent.map((charge) => charge.cents))) },
      times: charges.length, onlyTwice: charges.length === 2, first: first.date, last: last.date, next, active: through <= shiftIsoDate(next, pace.late),
      perYear: dollars(cents * pace.times), perMonth: dollars(Math.round(cents * pace.times / 12)),
      changes: changes.map((change) => ({ date: change.date, from: dollars(change.from), to: dollars(change.to) })),
      rise: rose ? { from: dollars(before.cents), to: dollars(last.cents), since: up?.date || last.date, percent: percent(before.cents, last.cents), perYear: dollars((last.cents - before.cents) * pace.times) } : null,
      entered: item ? { name: item.name, amount: item.amount, everyMonths: item.everyMonths, decision: item.decision } : bill ? { name: bill.name, amount: bill.amount, everyMonths: 1, decision: "keep" } : null,
      ids: charges.map((charge) => charge.id), reasons: [] } };
  }

  // ---- Easy to have forgotten ----

  function findReasons(all, base, first, through) {
    const cards = new Map(base.accounts.filter((account) => account.subtype === "credit_card").map((account) => [account.id, account.name || "a card"])), bought = new Map();
    for (const row of base.transactions) {
      if (!cards.has(row.accountId) || row.status !== "posted" || !isRealDay(row.date) || row.date > through || row.date <= shiftIsoDate(through, -CARD_DAYS) || !(toNumber(row.amount) > 0)) continue;
      bought.set(row.accountId, (bought.get(row.accountId) || new Set()).add(row.id));
    }
    for (const one of all) {
      const { value, item, last, pace } = one, say = (kind, text) => value.reasons.push({ kind, text }), kept = value.entered?.decision === "keep";
      if (item?.decision === "cancelled" && isRealDay(item.cancelledOn) && last.date > item.cancelledOn) say("after_cancel", `Charged on ${last.date}, after you marked it cancelled on ${item.cancelledOn}.`);
      if (!value.active) continue;
      if (all.some((other) => other !== one && other.value.active && other.last.merchant === last.merchant && other.pace === pace && other.last.cents === last.cents)) say("twice", "The same merchant charges this price twice.");
      if (kept) continue;
      const mine = new Set(value.ids), onCard = bought.get(last.accountId);
      if (onCard && [...onCard].every((id) => mine.has(id))) say("lone_card", `Nothing else was bought with ${cards.get(last.accountId)} in ${CARD_DAYS} days.`);
      if (value.entered) continue;
      if (pace.times <= 4) say("rare", `It comes only ${pace.times === 4 ? "every quarter" : pace.times === 2 ? "twice a year" : "once a year"}, next around ${value.next}.`);
      else if (value.perMonth * 100 <= SMALL && !NOT_SMALL.has(one.category) && daysBetween(value.first, last.date) >= LONG_DAYS) say("small", `It is small and has come since ${value.first === first ? "before the records start" : value.first}.`);
    }
  }

  /**
   * records, owner and now  as for figures() in figures.js
   * The figure has the same form as there. Never show it without its doubts.
   */
  function subscriptions(records, owner, { now } = {}) {
    const base = prepare(records, owner, { now });
    const { today, transactions, accounts, old, tooMany, unknownSpending } = base, { lists } = base.plan;
    const settings = isRecord(records["analysis-settings"]) ? records["analysis-settings"] : {};
    const entered = sanitizeRunway(isRecord(settings.runway) ? settings.runway : {}).items, items = entered.filter((item) => item.kind !== "loan"), bills = sanitizeManualBills(settings.manualBills);
    const dismissed = new Set((Array.isArray(settings.dismissedBills) ? settings.dismissedBills : []).slice(0, 300).map((entry) => normalizeText(entry).slice(0, 120)).filter(Boolean));
    const days = transactions.filter((row) => row.status === "posted" && isRealDay(row.date) && row.date <= today).map((row) => row.date);
    const through = days.reduce((most, day) => day > most ? day : most, ""), first = days.reduce((least, day) => day < least ? day : least, today);
    const unknown = [...unknownSpending, ...(unknownSpending.length || through ? [] : ["No posted transaction is here."])], doubts = [...old, ...tooMany];

    const work = () => {
      const { groups, nameless } = readCharges(base, items, entered.filter((item) => item.kind === "loan"), dismissed, lists.neverBills);
      const all = [...groups.values()].flatMap(seriesOf).map((series) => describe(series, items, bills, through))
        .sort((a, b) => b.value.perYear - a.value.perYear || a.value.name.localeCompare(b.value.name) || a.value.id.localeCompare(b.value.id));
      findReasons(all, base, first, through);
      if (nameless) doubts.push(issue("nameless", `${nameless} purchase(s) have no name and cannot be told apart.`));
      const listed = all.filter(({ value }) => value.active).map(({ value }) => value);
      const sum = (list) => { const perYear = total(list, (one) => Math.round(one.perYear * 100)); return { count: list.length, perYear: dollars(perYear), perMonth: dollars(Math.round(perYear / 12)) }; };
      return { through, since: first, listed,
        stopped: all.map(({ value }) => value).filter((value) => !value.active && value.last >= shiftIsoDate(through, -STOPPED_DAYS)).sort((a, b) => b.last.localeCompare(a.last)),
        rises: listed.filter((one) => one.rise).sort((a, b) => b.rise.perYear - a.rise.perYear).map((one) => one.id),
        forgotten: listed.filter((one) => one.reasons.length).map((one) => one.id),
        started: listed.filter((one) => one.first > shiftIsoDate(through, -NEW_DAYS) && first < shiftIsoDate(one.first, -31)).map((one) => one.id),
        totals: { all: sum(listed), subscriptions: sum(listed.filter((one) => one.kind === "subscription")), bills: sum(listed.filter((one) => one.kind === "bill")) } };
    };
    const value = unknown.length ? null : work();
    if (value) {
      const start = [first, shiftIsoDate(today, -SHORT_RECORDS)].sort()[1];
      if (first > shiftIsoDate(today, -SHORT_RECORDS)) doubts.push(issue("short_records", `The records start on ${first}, so a charge that comes once a year cannot be recognised yet.`));
      if (!lists.neverBills) doubts.push(issue("missing_settings", "plan.neverBills was not supplied, so something that is not a bill may be listed."));
      if (!lists.unlistedCards) doubts.push(issue("missing_settings", "Which cards leave purchases out of their feed is not known."));
      else for (const account of accounts) if (account.subtype === "credit_card" && !account.closed && lists.unlistedCards.test(normalizeText(account.institution))) doubts.push(issue("card_gap", `${account.name || "A card"} can leave purchases out, so a subscription paid with it may be missing.`));
      doubts.push(...spendingDoubts(transactions, accounts, { start, end: today }));
    }
    return { today, missing: base.lacks, subscriptions: figure(() => value, unknown, doubts) };
  }

  return { subscriptions };
}));
