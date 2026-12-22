# Risk and Control Matrix: Accounts Payable (Procure-to-Pay)

This matrix maps each analytic test to the risk it addresses and the control it supports, in the format SOX 404 and internal audit teams use to document testing. A city government is not subject to SOX; the framework is applied here to public data to demonstrate the approach.

| Risk ID | Risk | Control objective | Typical control | Assertion | Analytic test | Test ID |
|---|---|---|---|---|---|---|
| P2P-01 | A vendor is paid twice for the same invoice | Each invoice is paid only once | AP system blocks duplicate invoice numbers; AP supervisor reviews duplicate-payment report | Existence, Accuracy | Same vendor, amount, and date on different vouchers | D1 |
| P2P-02 | A duplicate payment is processed a few days apart to avoid detection | Each invoice is paid only once | Periodic duplicate-payment review across a date window | Existence, Accuracy | Same vendor and amount within 7 days | D2 |
| P2P-03 | Purchases are split to stay under approval limits | Payments above approval limits receive the required authorization | Approval matrix enforced in the purchasing system; review of same-day vendor totals | Authorization | Same vendor, same day, each payment under a threshold but combined above it | S1 |
| P2P-04 | Amounts are set just under an approval limit to avoid review | Payments above approval limits receive the required authorization | Approval matrix; review of payments clustering below limits | Authorization | Amount within 5% below an approval threshold | T1 |
| P2P-05 | Payments are estimated, fabricated, or not supported by an invoice | Payments are supported by valid invoices | Three-way match (PO, receipt, invoice) before payment | Existence, Occurrence | Exact multiples of $1,000 | R1 |
| P2P-06 | Payments are processed outside normal controlled processing | Payments are processed through authorized payment runs | Scheduled payment runs; system access restrictions | Occurrence, Authorization | Payment dated on a weekend | W1 |
| P2P-07 | Payment data has been manipulated or contains systematic errors | Payment records are complete and accurate | Reconciliation of AP subledger to general ledger | Accuracy, Completeness | Benford's Law first-digit test, overall and by department | BF |

## Tests not possible with public data

| Risk | Test that would be run with full AP data | Data needed |
|---|---|---|
| Payment without a valid purchase order or receipt | Three-way match exception testing | PO lines, receiving records, invoice lines |
| One person can create a vendor and approve its payments | Segregation-of-duties conflict analysis | User IDs for vendor setup, invoice entry, and approval |
| Payments to fictitious vendors | Vendor master vs. employee master matching (address, bank account, tax ID) | Vendor master file, HR master file |
| Invoices paid late or early | Payment timing vs. invoice terms | Invoice dates and payment terms |

## How exceptions would be handled on an engagement

Each exception is a starting point, not a finding. The auditor selects exceptions (all exact duplicates, a sample of the rest), obtains supporting documentation from the client, and concludes whether the control operated effectively. Confirmed issues are rated by severity (control deficiency, significant deficiency, material weakness) and reported with a remediation recommendation.
