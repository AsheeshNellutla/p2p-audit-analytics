## Accounts Payable Audit Analytics: City of Chicago Vendor Payments

### Disclaimer

This project uses the **Payments** dataset published by the **City of Chicago** on its open data portal (data.cityofchicago.org). The data is publicly available and is used here subject to the portal's terms of use. It has not been modified except for the cleaning, filtering, and masking steps documented in the notebooks.

This is an independent, educational project created to demonstrate audit analytics methods. It is **not an audit** and is not affiliated with, endorsed by, or conducted on behalf of the City of Chicago or any other organization.

The tests identify **exceptions**: payments with patterns that would normally be reviewed further. An exception is not a finding of error, fraud, or wrongdoing. Most exceptions are likely to have legitimate explanations that cannot be seen in public data, such as invoices, contracts, approvals, or settlement agreements. **No conclusion about any vendor, payee, or City employee should be drawn from this analysis.**

Payees who appear to be private individuals are masked in the dashboard and exported files. The analysis may contain errors; if you notice one, please open an issue or contact me.
SOX-style control testing on every City of Chicago vendor payment from 2025 to 2026: duplicate and near-duplicate detection, split-payment and approval-threshold testing, round-dollar analysis, Benford's Law, and vendor risk scoring.

**[View the interactive dashboard on Tableau Public](https://public.tableau.com/app/profile/asheesh.nellutla/viz/p2p_audit_dashboard/APAuditAnalytics)**

> A city government is not subject to SOX. This project applies the testing approach used by internal audit and SOX teams to public data to demonstrate the method. All results are exceptions for review, not confirmed errors or fraud.

---

## Why this project

Auditors traditionally test payment controls by **sampling**: pulling 25 to 60 payments out of tens of thousands and checking them by hand. If duplicate payments or split purchases are hiding elsewhere, sampling is likely to miss them.

This project tests **100% of the population** instead, then uses prioritization to narrow thousands of raw exceptions down to a short list a reviewer can realistically investigate.

## Data and scope

**Source:** City of Chicago Payments dataset (data.cityofchicago.org), about 497K records.

**Scoping decision:** The City summarizes older contract payments into yearly totals. A completeness check showed almost no contract payments at transaction level for 2022–2024 (0, 62, and 59 per year) compared with about 70,000 per year in 2025–2026. Testing all years together would make earlier years look artificially clean, so the period under review is limited to **January 2, 2025 to December 16, 2026**, where both contract payments and direct vouchers are complete.

**Population:** 225,379 payments worth \$20.92B to 26,513 vendors.

The voucher-level table used for testing reconciles exactly to the population:

| Step | Amount |
|---|---:|
| Population (2025–2026) | \$20,924,528,830 |
| Less: pension fund contributions | \$4,091,560,534 |
| Less: "Multiple" placeholder rows (no traceable voucher) | \$3,838,273 |
| Less: identical repeated rows | \$270,660,361 |
| Less: vouchers repeated under multiple vendor names | \$492,249,743 |
| **Voucher table (190,095 vouchers)** | **\$16,066,219,919** |

## Control tests and results

Each test maps to a risk, control, and assertion in the [risk and control matrix](docs/control_matrix.md).

| Test | What it checks | Result |
|---|---|---|
| **D1** Exact duplicates | Same vendor, amount, and date on different vouchers | 10 high-priority pairs (\$21.2M) |
| **D2** Near duplicates | Same vendor and amount within 7 days | 15 high-priority matches (\$1.75M) |
| **S1** Split payments | Same-day vouchers to one vendor, each under a limit but together over it | 17 high-priority sets (\$0.6M) |
| **T1** Just below threshold | Payments clustering just under approval limits | No clustering found |
| **R1** Round dollar | Payments in exact thousands | 3.07% of vouchers, mostly to payee types where round amounts are expected |
| **W1** Weekend and holiday | Payments dated outside business days | No exceptions |
| **BF** Benford's Law | Whether first digits follow the natural pattern | Deviation explained by standardized amounts |

### What the analysis found

**1. Raw results needed judgment.** The exact-duplicate test first flagged 10,373 payments with \$1.52B in potential overpayment. Four payees that appear to be employee pension funds accounted for \$1.41B; their identical same-day payments are consistent with scheduled contributions, so they were excluded as likely false positives.

**2. The published data double-counts some payments.** 16,337 voucher numbers appear more than once (24% of rows), mostly multi-line vouchers. Separately, 2,316 vouchers are listed once under each spelling of a vendor's name, which overstates totals calculated directly from the data by about \$0.49B. Recounting by unique voucher reduced D1 potential overpayment from \$116.9M to \$107.5M. The high-priority list did not change, which supports its reliability.

**3. 169 vendors exist under two name records** (e.g., "CANON U.S.A., INC" and "CANON U.S.A., INC."), covering 7,302 payments. Duplicate vendor records can let the same invoice be paid twice without triggering duplicate checks. A duplicate test run across name variants found no additional duplicate payments.

**4. Exposure is concentrated.** 227 vendors have high- or medium-priority exceptions totaling \$107.1M in flagged value; 21 vendors account for 80% of it. One law firm accounts for 38% (\$41.0M), including a pair of \$20M payments on the same day.

**5. Benford's Law deviation has a clear explanation.** Contract payments show close conformity (MAD 0.0050), while direct vouchers do not (MAD 0.0254), driven by excess amounts starting with 5 and 7. 65 amounts paid to 50 or more different payees (such as \$50, \$500, \$750, and \$775) make up 35.9% of direct vouchers; with them removed, the remaining direct vouchers show close conformity (MAD 0.0032).

**6. No clustering below approval thresholds.** After adjusting for payments exactly at a threshold, the ratio of payments just below to just above each threshold was 1.03, 0.95, and 1.09, close to the level expected without manipulation.

### Prioritization

Each test's exceptions were ranked using pattern (one-off vs. recurring), payment type (direct vouchers rank higher, since they have no approved contract behind them), and size. Vendors are then presented in two views:

- **Composite risk score:** vendors flagged frequently and across several tests
- **Flagged exposure:** where the most money sits in high- and medium-priority exceptions

Rather than tuning one score until the ranking matched expectations, both views are shown, since each answers a different question.

## Repository structure

```
p2p-audit-analytics/
├── notebooks/
│   ├── 01_data_profiling.ipynb       # Population, completeness check, scoping
│   ├── 02_control_tests.ipynb        # All seven tests, data-quality findings
│   └── 03_risk_scoring_and_exports.ipynb  # Combined exceptions, risk scoring, Tableau exports
├── src/
│   ├── audit_analytics.py            # Reusable test functions
│   └── make_test_data.py             # Synthetic data with planted anomalies for testing
├── docs/
│   ├── control_matrix.md             # Risk and control matrix
│   ├── tableau_build_guide.md
│   └── alteryx_build_guide.md        # Planned Alteryx version of the pipeline
├── output/tableau/                   # Dashboard data (individual payees masked)
└── tableau/                          # Tableau workbook
```

## How to run

1. Download the Payments dataset as CSV from the [City of Chicago data portal](https://data.cityofchicago.org/d/s4vu-giwb) and save it as `data/Payments.csv`
2. Install dependencies: `pip install -r requirements.txt`
3. Run the notebooks in order (01, 02, 03)

The raw data is not included in this repository because of its size; it is publicly available from the link above.

## Privacy

The data is public, but some payees are private individuals (for example, refund recipients). Names that appear to belong to individuals are shown as "Individual payee" in the dashboard and exported files, so no person is named next to a risk indicator.

## Limitations

- **No supporting documents.** Confirming any exception would require invoices, contracts, settlement agreements, approvals, or disbursement records, which are not in the public data.
- **Illustrative thresholds.** S1 and T1 use approval limits of \$10K, \$25K, and \$100K; the City's actual limits are not published in the dataset.
- **Payment dates reflect payment runs.** W1 found no weekend or holiday payments, but the dates appear to be when payments were released, so the test cannot detect approvals made at unusual times.
- **Tests not possible with public data:** three-way match, segregation of duties, and vendor-to-employee matching. The control matrix lists what would be tested with full accounts payable data.

## Tools

Python (pandas, NumPy, SciPy), Jupyter, Tableau Public.

## Next steps

- Rebuild the pipeline as a repeatable Alteryx workflow for continuous monitoring ([build guide](docs/alteryx_build_guide.md))
- Rerun S1 and T1 with the City's actual approval limits
- Verify a sample of high-priority exceptions against the City's public payment search, which shows check numbers

---

**Asheesh Nellutla** · [Portfolio](https://asheeshnellutla.github.io/AsheeshNellutla/) · [LinkedIn](https://www.linkedin.com/in/asheesh-nellutla/)
