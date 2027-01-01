# Loans until they are paid off, and the cash with them

*Last edited 31 December 2026.*

*State: installed. Waits for the owner's own use.*

## FIN-11 v2

31 December 2026. Requested by the owner on 30 December 2026 as the step after [FIN-10](FIN-10.md). Follows [FIN-02](FIN-02.md) for a loan's balance and [FIN-03](FIN-03.md) for the runway. Owner acceptance is pending. Version 2 changes LOAN-2, LOAN-4, LOAN-5 and LOAN-6 after an independent review: version 1 could take a commitment for a loan's payment that it is not, and leave a loan out of the cash.

**Outcome.** The owner sees for each loan when it is paid off and what interest is still to come, what a larger payment would change, and what the cash does over the next 24 months when every loan is counted and stops when it is paid.

**Affected files.** finance/loans.js, finance/test_loans.js, finance/LOANS.md, atlas/page/script/216-loans.js, atlas/page/style/070-finance.css, atlas/page/libraries.json, atlas/Dockerfile, .dockerignore, atlas/smoke_loans.py, verify.py.

**Exclusions.** No figure of figures.js, plan.js or pace.js changes. They may only export a helper. No loan is added or changed in Atlas: that is a step of its own. No route, table or stored value. No advice on which loan to pay first. The older app has a loan forecast too. Its rules are private and were not compared.

1. LOAN-1. Schedule. It starts from the balance the net worth uses, which is the one after the last payment. Interest grows by the day at the yearly rate over 365, and is rounded to the cent at each payment, as in FIN-02. A payment falls on the loan's due day, or on the last day of a shorter month, and otherwise on the day of the month of the last payment. The amount is the monthly payment entered, or the last one paid, with a doubt. The first one is the next due day from today on. A due day between the last payment and today without a payment is not counted as paid, and is a doubt. The last payment is only what is left. Example: 1,000.00 at 0 percent with 300.00 a month is four payments, the last of 100.00.
2. LOAN-2. Each loan gives the balance, the payment, the number of payments left, the day of the last one, and the interest still to come. A payment that does not cover the interest never pays the loan off, and that is said and not a date. The same holds after 600 payments. A loan with nothing left is paid off. If clearly more was paid than was left, that is a doubt, and its commitment stays in the cash.
3. LOAN-3. A larger payment. For an amount on top of the monthly payment, from the next payment on, each loan gives the day it would then be paid off, how many payments fewer and how much less interest. On the page the owner types the amount. It is not kept or sent.
4. LOAN-4. Cash. It starts from the cash less cards of the runway and goes 24 months ahead with the runway's own parts: the income entered, everyday spending and every commitment that is not cancelled already. Every loan is in it once, with its own payments on its own days until the last one. The commitment that pays a loan is taken out for it, so that nothing is counted twice. A payment due today that was not seen is taken off at once. The day the cash ends is given, or that it does not within the 24 months, and the same without the loans' end, to compare.
5. LOAN-5. A commitment is taken for the payment of a loan only when it points to that loan and its amount is alike. It points to one by its text in the loan's own texts or lender, in whole words, by a charge that the records matched to that loan, or, for a commitment of the kind loan, by its name or amount. Two halves of the kind loan count together. One commitment stands for one loan, and one loan for one commitment or its halves. A commitment of another kind has to come to the same amount, and is a doubt also then. A commitment that points to a loan and does not have its amount stays, the loan is counted as well, and a doubt says that this may be too much. The cash is never made better by a guess without a doubt that says so.
6. LOAN-6. Missing or old never looks complete. The form of a figure is that of FIN-02. A loan without a balance, a date for it, a payment or a rate that can be right is Not known by itself, and the others stand. In the cash such a loan is counted for all 24 months if its payment and due day are known. Otherwise it is left out, and the card says so in the open. Without commitments, accounts or private settings the cash is Not known. The doubts of the loans in FIN-02 and of the runway in FIN-03 are given too.
7. LOAN-7. The page has one card for the loans and one for the cash with them, after the cards for bills and budget. PACEVIEW-4 to PACEVIEW-6 of [FIN-09](FIN-09.md) hold for them. Without a loan in the records there is no card.
8. LOAN-8. 100 loans over 20,000 rows finish inside ten seconds. It loads in Node and in a page, reaches no network, file or clock, and does not change what it is given.

**Rollback target.** Revert the implementation commit. No record, setting or stored shape changes.
