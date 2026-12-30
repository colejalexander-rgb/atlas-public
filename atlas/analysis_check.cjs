// Runs the older finance app's own calculations on one set of its record files and prints the answers.
//   node analysis_check.cjs ANALYSIS.js RECORDS.json
// ANALYSIS.js is that app's file. It is not part of Atlas. RECORDS.json holds the six files as one object.
const path = require("path"), fs = require("fs");
const a = require(path.resolve(process.argv[2])), files = JSON.parse(fs.readFileSync(process.argv[3], "utf8"));
const now = new Date("2026-12-30T18:00:00Z"), data = files["finance-data"];
// The same steps as the older app takes before it calculates anything.
const settings = a.sanitizeSettings(files["analysis-settings"] || {}), loans = a.sanitizeManualLoans(data.manualLoans), accounts = Object.values(data.accounts);
const transactions = a.withRecognizedLoanPayments(a.withConfirmedTransfers(a.mergeTransactionOverrides(
  Object.values(data.transactions).map((t) => ({ ...t, accountSubtype: data.accounts[t.accountId]?.subtype || t.accountSubtype || "other" }))
    .sort((x, y) => y.date.localeCompare(x.date) || y.id.localeCompare(x.id)), files["transaction-overrides"] || {}), settings), loans);
const estimate = data.manualSpendingEstimate ? [{ ...data.manualSpendingEstimate, kind: "manual", estimated: true }] : [];
const owed = Object.values(data.expectedReimbursements || {}), options = { accounts, now, months: 12 };
console.log(JSON.stringify({
  transactions, settings, loans,
  spending: a.analyzeTransactions(transactions, settings, now, estimate, owed),
  series: a.analyzeTimeSeries(transactions, settings, { now }),
  history: a.buildMonthlyHistory(transactions, accounts, settings, loans, { now, historyImports: data.historyImports }),
  ledger: a.buildMonthlyLedger(transactions, settings, options),
  bills: a.detectRecurringBills(transactions, settings, now),
  budget: a.buildBudgetReport(transactions, a.sanitizeBudgetSettings(files["budget-settings"], settings), settings, now, estimate),
  worth: a.buildNetWorth({ accounts, transactions, settings, loans, now }),
  worthByMonth: a.buildNetWorthHistory(accounts, transactions, loans, settings, { now, historyImports: data.historyImports }),
  runway: a.buildRunway(transactions, accounts, settings, { now, cardBalanceSnapshots: data.cardBalanceSnapshots }),
  work: a.buildWorkReconciliation(transactions, settings, { now }),
  projection: a.sanitizeProjectionSettings(files["projection-settings"], {})
}));
