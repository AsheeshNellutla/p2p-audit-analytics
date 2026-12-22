# Tableau Dashboard Build Guide

Build in **Tableau Public** (free desktop app) and publish to your Tableau Public profile so you have a live link for your resume, portfolio, and GitHub.

## Data sources

Connect to these files from `output/` (each as its own data source):

| File | Use |
|---|---|
| `exceptions.csv` | Exception counts, amounts, detail table |
| `test_summary.csv` | KPI tiles |
| `vendor_risk.csv` | Vendor risk ranking |
| `benford_distribution.csv` | Benford chart |
| `payments_clean.csv` | Population totals and trend context |

## Sheets

**1. KPI tiles** (from `test_summary.csv` and `payments_clean.csv`)
Four tiles: payments tested, total value tested, total exceptions, amount flagged. Use a large number with a small label underneath.

**2. Exceptions by test** (bar chart)
Rows: `Test Name`. Columns: `COUNT(Row Id)`. Sort descending. Color by test. Add `SUM(Amount)` to the tooltip.

**3. Benford's Law** (combined bar and line)
Filter `Group = ALL`. Columns: `First Digit` (discrete). Rows: `Actual Pct` as bars and `Expected Pct` as a line on a dual axis; synchronize the axes. Add the MAD value and conformity label from `benford_summary.csv` as a caption.
Optional: add a `Group` filter so viewers can switch to individual departments.

**4. Top 15 vendors by risk** (bar chart)
Rows: `Vendor Name`. Columns: `Risk Score`. Filter `Risk Points > 0`, top 15 by score. Color by `Risk Tier`. Tooltip: payments, total paid, flagged amount, and each test count.

**5. Exceptions over time** (line chart)
Columns: `MONTH(Check Date)`. Rows: `COUNT(Row Id)`. Color by `Test Name`.

**6. Exception detail** (table)
Columns: voucher number, vendor, department, date, amount, test name, detail. This is what an auditor would pull samples from.

## Dashboard layout

```
+-------------------------------------------------------------+
|  Title: Accounts Payable Audit Analytics | data source note |
+-----------+-----------+-----------+-------------------------+
|  KPI 1    |  KPI 2    |  KPI 3    |  KPI 4                  |
+-----------+-----------+-----------+-------------------------+
|  Exceptions by test   |  Benford's Law: actual vs expected  |
+-----------------------+-------------------------------------+
|  Top vendors by risk  |  Exceptions over time               |
+-----------------------+-------------------------------------+
|  Exception detail table (filtered by clicks above)          |
+-------------------------------------------------------------+
```

**Interactivity:** add a Filter dashboard action from "Exceptions by test" and "Top vendors" to the detail table, so clicking a bar shows the underlying payments. Add `Department Name` and `Test Name` as dashboard filters.

**Footnote on the dashboard:** "Public City of Chicago vendor payment data. Exceptions are indicators for follow-up, not findings of error or fraud. Approval thresholds are illustrative."

## Publish

File → Save to Tableau Public. Copy the link into the README, your portfolio project card, and your resume.
