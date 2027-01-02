// FIN-19. Cash what-ifs: the runway's own cash, commitments and loan payments, with pay, spending and temporary
// earnings as the owner tries them. Nothing is read from the records here and nothing is kept. plan.js and loans.js
// have to be loaded before this file.
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory(require("./figures.js"), require("./plan.js"));
  else root.FinancePreview = factory(root.FinanceFigures, root.FinancePlan);
}(typeof globalThis === "object" ? globalThis : this, (figuresModule, planModule) => {
  "use strict";
  const { shiftIsoDate, addMonthsIso, daysBetween, isRealDay, roundCents, sumCents } = figuresModule.parts;
  const { commitmentDueDates, monthEnd } = planModule.parts;

  const EVERY = { once: 0, week: 7, "2weeks": 14, month: -1 };
  const MOST = 10000000;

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
    if (!(series.amount > 0) || series.amount > MOST) return `${what}: enter an amount.`;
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
      if (!(value >= 0) || value > MOST) problems.push(`${what}: enter an amount such as 250, or leave it empty.`);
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
    // A commitment that pays a loan is counted as the loan, which cancelling does not end.
    const left = base.items.filter((item) => !items.includes(item)).map((item) => item.name);
    const stays = choice.leaveOut ? (base.planned || []).filter((name) => !left.includes(name)) : [];
    if (stays.length) notes.push(`${stays.join(", ")}: it pays a loan, so it still counts.`);

    const commitments = sumCents(items.filter((item) => item.decision).map((item) => item.amount / item.everyMonths));
    return {
      today, until: end, months, problems, notes, income, everyday, left,
      asSaved: walk(base.cash, base.items, base.everyday, base.income, [], today, end),
      tried: walk(base.cash, items, everyday, income, events, today, end),
      events: events.sort((a, b) => a.date.localeCompare(b.date)),
      monthly: { commitments, everyday, loans: base.loanMonthly, buffer, total: sumCents([commitments, everyday, base.loanMonthly, buffer]) }
    };
  }

  return { preview, start };
}));
