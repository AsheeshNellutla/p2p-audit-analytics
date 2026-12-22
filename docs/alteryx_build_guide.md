# Alteryx Build Guide

This rebuilds the Python pipeline as an Alteryx Designer workflow. Build it yourself so you can explain every tool in an interview. Check your results against the Python outputs: the exception counts per test should match.

**Getting Alteryx:** apply for a free learner license through the Alteryx SparkED program, or use the 30-day free trial of Designer. Once built, consider the free Alteryx Designer Core certification exam.

Save the workflow as `alteryx/p2p_audit_analytics.yxmd` in this repo and add a screenshot of the canvas to `docs/`.

---

## Section 1: Load and clean

1. **Input Data**: point to `Payments.csv`. In the configuration, set "First Row Contains Field Names."
2. **Select**: rename fields to `Voucher`, `Amount_Raw`, `Check_Date_Raw`, `Department`, `Contract`, `Vendor`, `Cashed`.
3. **Formula** (create these fields):
   - `Amount` (Double): `ToNumber(REGEX_Replace([Amount_Raw], "[$,]", ""))`
   - `CheckDate` (Date): `DateTimeParse([Check_Date_Raw], "%m/%d/%Y")`
   - `Vendor` (update): `Uppercase(Trim([Vendor]))`
   - `Department` (update): `IIF(IsEmpty([Department]), "UNKNOWN", Uppercase(Trim([Department])))`
4. **Filter**: `!IsNull([CheckDate]) AND [Amount] > 0`
   - True output = test population. False output = rolled-up and excluded records. Connect a **Browse** to the False output and note the count for your memo.
5. **Record ID**: add `RowID` so every exception can be traced back.

## Section 2: Control tests

Run each test as a separate branch from the Record ID output. Each branch ends with a **Formula** tool that adds `TestID`, `TestName`, and `Detail` fields, so all branches can be stacked later.

**D1: Exact duplicate**
1. **Summarize**: Group By `Vendor`, `Amount`, `CheckDate`; Count Distinct `Voucher` as `VoucherCount`.
2. **Filter**: `[VoucherCount] > 1`
3. **Join** back to the population on `Vendor`, `Amount`, `CheckDate` (use the J output).
4. **Formula**: `TestID = "D1"`, `TestName = "Exact duplicate payment"`

**D2: Near duplicate (within 7 days)**
1. **Sort**: `Vendor`, `Amount`, `CheckDate` ascending.
2. **Multi-Row Formula** (create `NearDupFlag`, Int):
   ```
   IIF([Row-1:Vendor] = [Vendor] AND [Row-1:Amount] = [Amount]
       AND [Row-1:Voucher] != [Voucher]
       AND DateTimeDiff([CheckDate], [Row-1:CheckDate], "days") >= 1
       AND DateTimeDiff([CheckDate], [Row-1:CheckDate], "days") <= 7, 1, 0)
   ```
3. **Filter**: `[NearDupFlag] = 1`. This catches the later payment in each pair; to also capture the earlier one, add a second Multi-Row Formula using `[Row+1:...]` and union the two.
4. Remove rows already flagged in D1 with a **Join** on `RowID` (keep the L output).

**S1: Possible split payment** (repeat for each threshold, or use a **Text Input** of thresholds with an **Append Fields** tool)
1. **Summarize**: Group By `Vendor`, `CheckDate`; Count `Voucher` as `DayCount`, Sum `Amount` as `DayTotal`, Max `Amount` as `DayMax`.
2. **Filter**: `[DayCount] >= 2 AND [DayMax] < 10000 AND [DayTotal] >= 10000`
3. **Join** back to the population on `Vendor`, `CheckDate`.

**T1: Just below threshold**
- **Filter**: `([Amount] >= 9500 AND [Amount] < 10000) OR ([Amount] >= 23750 AND [Amount] < 25000) OR ([Amount] >= 95000 AND [Amount] < 100000)`

**R1: Round dollar**
- **Filter**: `[Amount] >= 1000 AND Mod([Amount], 1000) = 0`

**W1: Weekend**
- **Filter**: `DateTimeFormat([CheckDate], "%a") IN ("Sat", "Sun")`

## Section 3: Combine and score

1. **Union** all six test branches (Auto Config by Name) into one exceptions table.
2. **Output Data**: write `exceptions.csv` (or a Tableau `.hyper` file, which Alteryx can write directly).
3. **Formula**: `Points = Switch([TestID], 0, "D1", 5, "D2", 3, "S1", 4, "T1", 2, "R1", 1, "W1", 1)`
4. **Summarize** by `Vendor`: Sum `Points` as `RiskPoints`, Count `RowID` as `Exceptions`.
5. **Join** to a Summarize of the population by `Vendor` (Count as `Payments`, Sum `Amount` as `TotalPaid`).
6. **Formula**: `PointsPer100 = [RiskPoints] / [Payments] * 100`
7. **Output Data**: `vendor_risk.csv`

## Section 4: Benford's Law

1. **Filter** population: `[Amount] >= 10`
2. **Formula**: `FirstDigit = ToNumber(Left(ToString(Floor([Amount])), 1))`
3. **Summarize**: Group By `FirstDigit`; Count as `Actual`.
4. **Formula**:
   - `Total` via a separate **Summarize** + **Append Fields**, then
   - `ActualPct = [Actual] / [Total]`
   - `ExpectedPct = Log10(1 + 1 / [FirstDigit])`
   - `AbsDiff = Abs([ActualPct] - [ExpectedPct])`
5. **Summarize**: Average `AbsDiff` as `MAD`. Compare against: ≤ 0.006 close, ≤ 0.012 acceptable, ≤ 0.015 marginal, above that nonconformity.
6. **Output Data**: `benford_distribution.csv`

## Section 5: Validate

Use a **Summarize** on the unioned exceptions (Group By `TestID`, Count) and compare against `output/test_summary.csv` from the Python run. Small differences in D2 can come from how the earlier row in each pair is captured; explain any gap in your README rather than forcing a match.
