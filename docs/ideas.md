# Nidhi Wealth Ideas & Parking Lot

Uncommitted feature ideas, `Not planned` candidates, and open implementation decisions live here so the [Project Roadmap](roadmap.md) and [Feature Catalog](features.md) stay focused on active and committed work.

## How ideas graduate

1. **Capture** new ideas or open questions here without cluttering the roadmap.
2. **Commit** when ready to build: move the item to [docs/features.md](features.md) as `Planned` and slot it into a phase in [docs/roadmap.md](roadmap.md).
3. **Ship:** mark it `Done` in both `features.md` and `roadmap.md`, and update [README.md](../README.md) if setup or public endpoints changed.

---

## Uncommitted / Not-planned backlog candidates

| Feature area | Difficulty | Status | Idea | Notes |
|---|---|---|---|---|
| SMS and statement import | Easy | Not planned | Android text share target | Share text into the manual SMS review flow. |
| SMS and statement import | Hard | Not planned | Statement reconciliation | Compare imports and surface likely duplicates, missing entries, card payments, and ambiguous transfers. |
| Transactions and balances | Hard | Not planned | Receipt photos & OCR transaction matching | Optionally attach receipt photos to transactions and suggest dates, merchants, totals, and matching entries for review. |
| Calendar and reminders | Hard | Not planned | Two-way calendar sync | Evaluate after the prefilled Add to Calendar action is usable. |

---

## Short-term candidate follow-ons

| Idea | Where it fits | First usable scope |
|---|---|---|
| Remind me later | Bills & Reminders | Snooze a bill or renewal reminder until tomorrow, next week, or a chosen date. Keep the bill unpaid and replace the scheduled reminder. |
| Weekly finance check-in | Overview | Show upcoming bills/renewals due this week and bank alerts awaiting review. Open each item in its existing view. |
| Find past expenses | Finance | Search ledger descriptions and filter by account or date. |

---

## Long-term candidate follow-ons

### Investments & savings

*(EPF balance tracking is already committed as `Planned` in [docs/features.md](features.md).)*

| Idea | Where it fits | First usable scope |
|---|---|---|
| Stocks & Mutual Funds (MF) | Investments + Net Worth | Track equity and mutual fund holdings, invested cost, latest valuation, and realized/unrealized P&L feeding into overall Net Worth. |
| SIPs & dividends | Investments + Reminders | Track recurring SIP schedules (linked to bank debits and calendar projections) and log dividend/interest payouts. |
| Fixed Deposits (FD) & Recurring Deposits (RD) | Investments + Reminders | Record principal, bank, interest rate, maturity date, maturity value, and auto-renewal or maturity reminders. |
| Indian govt & retirement schemes | Investments + Net Worth | Track PPF, NPS, Sukanya Samriddhi (SSY), NSC, Post Office schemes, and Sovereign Gold Bonds (SGB) with contribution and maturity tracking. |
| Gold & precious metals | Investments + Net Worth | Track physical and digital gold/silver holdings (grams, purchase cost, estimated current value). |
| Real estate & refundable deposits | Investments + Finance | Track property valuation estimates, rental income, and refundable security deposits given or held. |

### Insurance & warranties

| Idea | Where it fits | First usable scope |
|---|---|---|
| Life insurance policies | Finance + Reminders | Track term, endowment, and ULIP policies with insurer, policy number, sum assured, premium amount/frequency, renewal and maturity dates, nominee notes, and `80C` tax flag. |
| Health insurance policies | Finance + Reminders | Track individual, family floater, super top-up, and personal accident policies with renewal date, sum insured, no-claim bonus, deductible, TPA details, and `80D` tax flag. |
| Vehicle, home, gadget & travel insurance | Finance + Reminders | Store policy details, coverage dates, and renewal reminders (linking vehicle policies to the planned `Vehicles and renewals` module). |
| Appliance & electronics warranties / AMCs | Finance + Reminders | Track purchase cost, warranty/AMC expiry dates, and periodic maintenance reminders (AC service, RO filter change, inverter battery, laptop/phone extended warranty). |

### Loans, EMIs & liabilities

| Idea | Where it fits | First usable scope |
|---|---|---|
| Loans (home, car/bike, personal, education, gold) | Finance + Net Worth + Reminders | Track outstanding principal, interest rate, EMI amount, due date, remaining tenure, and prepayment logs so Net Worth reflects liabilities accurately. |
| Credit card & no-cost EMIs | Finance + Reminders | Track active installment schedules separately from regular monthly credit card spends. |
| Informal lending & borrowing (IOUs) | Finance | Track money lent to or borrowed from friends/family with partial repayment history and settlement status. |

### Deeper vehicle lifecycle tracking

*(Base vehicle details, linked spending, and insurance/PUC/service dates are already committed as `Planned` under `Vehicles and renewals` in [docs/features.md](features.md).)*

| Idea | Where it fits | First usable scope |
|---|---|---|
| Fuel efficiency & running cost analytics | Vehicles + Finance | Compute mileage (`km/L`) and cost-per-km from odometer readings and logged fuel/maintenance/repair spends. |
| Parts & consumables log | Vehicles + Reminders | Track tyre, battery, brake pad, and oil-change dates, odometer readings, and part warranties. |
| Tolls, parking & compliance renewals | Vehicles + Reminders | Track FASTag balance/tolls, parking passes, road tax, and RC / Driving Licence / PUC / fitness renewal dates. |

### Recurring obligations, subscriptions & taxes

| Idea | Where it fits | First usable scope |
|---|---|---|
| Utilities & housing bills | Finance + Reminders | Track recurring rent, society maintenance, electricity, PNG/LPG gas, broadband, and mobile postpaid/prepaid bills with due dates and payment links. |
| Subscriptions & memberships | Finance + Reminders | Track amount, billing cycle, next charge/renewal date, and pre-renewal reminders for OTT, cloud storage, gym, software, and domain/hosting renewals. |
| India tax & compliance tracker | Finance + Reminders | Track advance tax dates, property tax, ITR filing deadlines, and `80C` / `80D` / `NPS` / `HRA` deduction progress derived from tagged transactions (ELSS, PPF, EPF, insurance premiums). |

### Sinking funds & financial goals

| Idea | Where it fits | First usable scope |
|---|---|---|
| Annual renewal sinking funds | Finance | Set monthly set-aside targets for lumpy annual expenses (car/bike insurance, health insurance, annual vehicle servicing, property tax) so renewal months do not distort monthly budgets. |
| Savings goals & emergency fund | Finance | Set a target amount and date, and show progress from recorded contributions. |

---

## Decisions to confirm during implementation

- **Uptime:** Decide whether the desktop can stay on reliably or should move to an always-on local machine. OCI provides the public entry point. When the local host is unavailable, Android can queue supported SMS captures until it reconnects.
- **Distribution:** Install a private APK on the owner's Galaxy with Android CLI. Verify the installed build can request and lose inbox access.
- **Backup:** Set an automatic backup schedule, retention window, and restore verification cadence. Decide how to protect sensitive archives and recover access after a device loss.

*(Personal journal, habits, general tasks, item photos, voice notes, and Colab ideas have been moved to `/home/sptr/code/smruthi-journal/docs/ideas.md`.)*
