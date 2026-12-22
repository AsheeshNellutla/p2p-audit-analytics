"""
Procure-to-Pay (P2P) Audit Analytics
------------------------------------
Runs SOX-style payment control tests on the City of Chicago "Payments" dataset
(data.cityofchicago.org, dataset id s4vu-giwb) and writes Tableau-ready outputs.

Note: a city government is not subject to SOX. These are the same analytics an
internal audit or SOX team runs over accounts payable, applied to public data.

Usage:
    python src/audit_analytics.py --input data/Payments.csv --output output/
"""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import chisquare

# ---------------------------------------------------------------------------
# Configuration (edit to change test sensitivity)
# ---------------------------------------------------------------------------
NEAR_DUP_WINDOW_DAYS = 7          # same vendor + amount within N days
ROUND_DOLLAR_MIN = 1_000          # only flag round amounts at or above this
APPROVAL_THRESHOLDS = [10_000, 25_000, 100_000]  # illustrative, not the City's actual policy
JUST_BELOW_PCT = 0.05             # within 5% below a threshold
BENFORD_MIN_AMOUNT = 10           # exclude tiny amounts from Benford's test

TEST_WEIGHTS = {                  # points per exception, used in vendor risk score
    "D1": 5,   # exact duplicate
    "D2": 3,   # near duplicate
    "S1": 4,   # possible split payment
    "T1": 2,   # just below approval threshold
    "R1": 1,   # round-dollar amount
    "W1": 1,   # weekend payment date
}

TEST_NAMES = {
    "D1": "Exact duplicate payment",
    "D2": "Near-duplicate payment",
    "S1": "Possible split payment",
    "T1": "Just below approval threshold",
    "R1": "Round-dollar amount",
    "W1": "Weekend payment date",
}

# Nigrini (2012) first-digit MAD conformity ranges
MAD_RANGES = [(0.006, "Close conformity"), (0.012, "Acceptable conformity"),
              (0.015, "Marginally acceptable"), (np.inf, "Nonconformity")]


# ---------------------------------------------------------------------------
# Load and clean
# ---------------------------------------------------------------------------
def load_payments(path: Path) -> tuple[pd.DataFrame, dict]:
    raw = pd.read_csv(path, dtype=str)
    raw.columns = (raw.columns.str.strip().str.lower()
                   .str.replace(r"[^a-z0-9]+", "_", regex=True).str.strip("_"))

    required = ["voucher_number", "amount", "check_date", "vendor_name"]
    missing = [c for c in required if c not in raw.columns]
    if missing:
        raise ValueError(f"Missing expected columns: {missing}. Found: {list(raw.columns)}")

    df = raw.copy()
    for col in ["department_name", "contract_number", "cashed"]:
        if col not in df.columns:
            df[col] = pd.NA

    df["amount"] = pd.to_numeric(
        df["amount"].str.replace(r"[$,\s]", "", regex=True), errors="coerce")
    # Older records are rolled up and dated by year only; those fail this parse.
    df["check_date"] = pd.to_datetime(df["check_date"], format="%m/%d/%Y", errors="coerce")
    df["vendor_name"] = df["vendor_name"].str.strip().str.upper()
    df["department_name"] = df["department_name"].fillna("UNKNOWN").str.strip().str.upper()

    profile = {
        "rows_loaded": int(len(df)),
        "rows_rolled_up_or_undated": int(df["check_date"].isna().sum()),
        "rows_non_positive_or_missing_amount": int((~(df["amount"] > 0)).sum()),
    }

    # Transaction-level population: real date, positive amount
    df = df[df["check_date"].notna() & (df["amount"] > 0)].copy()
    df = df.reset_index(drop=True)
    df["row_id"] = df.index

    profile.update({
        "rows_in_test_population": int(len(df)),
        "population_amount": float(df["amount"].sum()),
        "date_min": df["check_date"].min().strftime("%Y-%m-%d") if len(df) else None,
        "date_max": df["check_date"].max().strftime("%Y-%m-%d") if len(df) else None,
        "vendors": int(df["vendor_name"].nunique()),
        "departments": int(df["department_name"].nunique()),
    })
    return df, profile


# ---------------------------------------------------------------------------
# Control tests
# ---------------------------------------------------------------------------
def _flag(df: pd.DataFrame, mask, test_id: str, detail) -> pd.DataFrame:
    out = df.loc[mask, ["row_id", "voucher_number", "vendor_name", "department_name",
                        "check_date", "amount"]].copy()
    out["test_id"] = test_id
    out["test_name"] = TEST_NAMES[test_id]
    out["detail"] = detail if isinstance(detail, str) else detail[mask].values
    return out


def test_exact_duplicates(df):
    """D1: same vendor, amount, and date on different vouchers."""
    keys = ["vendor_name", "amount", "check_date"]
    grp = df.groupby(keys)["voucher_number"].transform("nunique")
    mask = grp > 1
    detail = "Same vendor, amount, and date as " + (grp - 1).astype(str) + " other voucher(s)"
    return _flag(df, mask, "D1", detail)


def test_near_duplicates(df, exact_ids):
    """D2: same vendor and amount within N days on different vouchers (excl. exact dups)."""
    d = df.sort_values(["vendor_name", "amount", "check_date"])
    same = (d["vendor_name"].eq(d["vendor_name"].shift())
            & d["amount"].eq(d["amount"].shift())
            & d["voucher_number"].ne(d["voucher_number"].shift()))
    gap = (d["check_date"] - d["check_date"].shift()).dt.days
    hit = same & gap.between(1, NEAR_DUP_WINDOW_DAYS)
    # flag both the later payment and the one it matched
    ids = set(d.loc[hit, "row_id"]) | set(d.loc[hit.shift(-1, fill_value=False), "row_id"])
    ids -= set(exact_ids)
    mask = df["row_id"].isin(ids)
    return _flag(df, mask, "D2",
                 f"Same vendor and amount within {NEAR_DUP_WINDOW_DAYS} days on a different voucher")


def test_split_payments(df):
    """S1: same vendor, same day, each payment below a threshold but combined above it."""
    frames = []
    g = df.groupby(["vendor_name", "check_date"])
    day_total = g["amount"].transform("sum")
    day_count = g["amount"].transform("count")
    day_max = g["amount"].transform("max")
    for t in APPROVAL_THRESHOLDS:
        mask = (day_count >= 2) & (day_max < t) & (day_total >= t)
        if mask.any():
            detail = (day_count.astype(str) + f" same-day payments, each under ${t:,.0f}, totaling $"
                      + day_total.map("{:,.2f}".format))
            frames.append(_flag(df, mask, "S1", detail))
    if not frames:
        return _flag(df, pd.Series(False, index=df.index), "S1", "")
    # keep the lowest threshold breached per row
    return pd.concat(frames).drop_duplicates("row_id", keep="first")


def test_just_below_threshold(df):
    """T1: amount within X% below an approval threshold."""
    frames = []
    for t in APPROVAL_THRESHOLDS:
        mask = (df["amount"] < t) & (df["amount"] >= t * (1 - JUST_BELOW_PCT))
        frames.append(_flag(df, mask, "T1",
                            f"Within {JUST_BELOW_PCT:.0%} below ${t:,.0f} threshold"))
    return pd.concat(frames).drop_duplicates("row_id")


def test_round_dollar(df):
    """R1: round thousands at or above the minimum."""
    mask = (df["amount"] >= ROUND_DOLLAR_MIN) & (np.isclose(df["amount"] % 1000, 0))
    return _flag(df, mask, "R1", "Exact multiple of $1,000")


def test_weekend(df):
    """W1: payment dated on a Saturday or Sunday."""
    dow = df["check_date"].dt.dayofweek
    mask = dow >= 5
    return _flag(df, mask, "W1", df["check_date"].dt.day_name())


def benford_first_digit(df, by=None, min_n=500):
    """First-digit Benford's Law test, overall or by a grouping column."""
    d = df[df["amount"] >= BENFORD_MIN_AMOUNT].copy()
    d["first_digit"] = d["amount"].astype(str).str.lstrip("0.").str[0].astype(int)
    digits = np.arange(1, 10)
    expected_p = np.log10(1 + 1 / digits)

    groups = [("ALL", d)] if by is None else [(k, g) for k, g in d.groupby(by) if len(g) >= min_n]
    dist_rows, summary_rows = [], []
    for name, g in groups:
        counts = g["first_digit"].value_counts().reindex(digits, fill_value=0).values
        n = counts.sum()
        actual_p = counts / n
        mad = float(np.mean(np.abs(actual_p - expected_p)))
        chi2, p = chisquare(counts, expected_p * n)
        verdict = next(label for limit, label in MAD_RANGES if mad <= limit)
        summary_rows.append({"group": name, "n": int(n), "mad": round(mad, 5),
                             "chi_square": round(float(chi2), 2), "p_value": float(p),
                             "conformity": verdict})
        for dg, c, a, e in zip(digits, counts, actual_p, expected_p):
            dist_rows.append({"group": name, "first_digit": int(dg), "count": int(c),
                              "actual_pct": round(a, 5), "expected_pct": round(e, 5),
                              "difference": round(a - e, 5)})
    return pd.DataFrame(dist_rows), pd.DataFrame(summary_rows)


# ---------------------------------------------------------------------------
# Vendor risk scoring
# ---------------------------------------------------------------------------
def vendor_risk(df, exceptions):
    base = df.groupby("vendor_name").agg(
        payments=("row_id", "count"), total_paid=("amount", "sum"))
    ex = exceptions.copy()
    ex["points"] = ex["test_id"].map(TEST_WEIGHTS)
    pivot = ex.pivot_table(index="vendor_name", columns="test_id",
                           values="row_id", aggfunc="count", fill_value=0)
    for t in TEST_WEIGHTS:
        if t not in pivot.columns:
            pivot[t] = 0
    pivot = pivot[list(TEST_WEIGHTS)]
    pivot.columns = [f"{c}_count" for c in pivot.columns]
    pts = ex.groupby("vendor_name")["points"].sum().rename("risk_points")
    flagged_amt = (ex.drop_duplicates("row_id").groupby("vendor_name")["amount"]
                   .sum().rename("flagged_amount"))

    out = base.join(pivot).join(pts).join(flagged_amt).fillna(0)
    int_cols = list(pivot.columns) + ["risk_points"]
    out[int_cols] = out[int_cols].astype(int)
    # Rate-adjusted so large vendors aren't flagged just for volume
    out["points_per_100_payments"] = (out["risk_points"] / out["payments"] * 100).round(2)
    out["risk_score"] = (out["risk_points"].rank(pct=True) * 50
                         + out["points_per_100_payments"].rank(pct=True) * 50).round(1)
    out.loc[out["risk_points"] == 0, "risk_score"] = 0
    out["risk_tier"] = pd.cut(out["risk_score"], [-1, 0, 60, 85, 100],
                              labels=["None", "Low", "Medium", "High"])
    return out.sort_values("risk_score", ascending=False).reset_index()


# ---------------------------------------------------------------------------
# Findings memo
# ---------------------------------------------------------------------------
def write_memo(path, profile, summary, benford_all, benford_dept, top_vendors):
    b = benford_all.iloc[0]
    lines = [
        "# Findings Memo: Accounts Payable Analytics, City of Chicago Vendor Payments",
        "",
        f"**Population tested:** {profile['rows_in_test_population']:,} transaction-level payments "
        f"totaling ${profile['population_amount']:,.0f}, dated {profile['date_min']} to {profile['date_max']}, "
        f"across {profile['vendors']:,} vendors.",
        "",
        f"**Excluded:** {profile['rows_rolled_up_or_undated']:,} rolled-up or undated records "
        f"(the City summarizes payments older than two years by vendor and contract) and "
        f"{profile['rows_non_positive_or_missing_amount']:,} records with zero, negative, or missing amounts.",
        "",
        "## Results by test",
        "",
        "| Test | Description | Exceptions | Amount flagged | % of population |",
        "|---|---|---:|---:|---:|",
    ]
    for _, r in summary.iterrows():
        lines.append(f"| {r['test_id']} | {r['test_name']} | {r['exceptions']:,} | "
                     f"${r['amount_flagged']:,.0f} | {r['pct_of_population']:.2%} |")
    lines += [
        "",
        "## Benford's Law (first digit)",
        "",
        f"Overall MAD of {b['mad']:.4f} ({b['conformity'].lower()}), "
        f"chi-square {b['chi_square']:,.1f} on n = {b['n']:,}. With samples this large, chi-square "
        "flags small deviations as significant, so MAD is the primary measure.",
        "",
    ]
    if len(benford_dept):
        worst = benford_dept.sort_values("mad", ascending=False).head(5)
        lines += ["Departments with the weakest conformity (minimum 500 payments):", "",
                  "| Department | Payments | MAD | Conformity |", "|---|---:|---:|---|"]
        for _, r in worst.iterrows():
            lines.append(f"| {r['group']} | {r['n']:,} | {r['mad']:.4f} | {r['conformity']} |")
        lines.append("")
    lines += ["## Highest-risk vendors", "",
              "| Vendor | Payments | Total paid | Risk points | Risk score |",
              "|---|---:|---:|---:|---:|"]
    for _, r in top_vendors.head(10).iterrows():
        lines.append(f"| {r['vendor_name']} | {int(r['payments']):,} | ${r['total_paid']:,.0f} | "
                     f"{int(r['risk_points'])} | {r['risk_score']:.1f} |")
    lines += [
        "",
        "## Interpretation and next steps",
        "",
        "These are exceptions, not findings of error or fraud. Many will have valid explanations "
        "(recurring fixed-fee contracts, legitimate installment payments, batch processing dates). "
        "In a real engagement, each exception would be traced to supporting documentation "
        "(invoice, purchase order, receiving record, approval) before being reported.",
        "",
        "Recommended follow-up, in priority order: (1) vouch exact duplicates to invoices to confirm "
        "whether the vendor was paid twice; (2) review possible split payments against approval "
        "limits; (3) review the high-risk vendors above; (4) investigate departments with weak "
        "Benford conformity.",
        "",
        "## Limitations",
        "",
        "Public data has no invoice numbers, PO lines, approvers, or receiving records, so "
        "three-way match and segregation-of-duties tests are not possible. Approval thresholds "
        "are illustrative and do not reflect the City's actual policy.",
    ]
    Path(path).write_text("\n".join(lines), encoding="utf-8")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def run(input_path, output_dir):
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    df, profile = load_payments(Path(input_path))

    d1 = test_exact_duplicates(df)
    tests = [d1, test_near_duplicates(df, d1["row_id"]), test_split_payments(df),
             test_just_below_threshold(df), test_round_dollar(df), test_weekend(df)]
    exceptions = pd.concat(tests, ignore_index=True)

    summary = (exceptions.groupby(["test_id", "test_name"])
               .agg(exceptions=("row_id", "count"), amount_flagged=("amount", "sum"))
               .reindex(pd.MultiIndex.from_tuples(TEST_NAMES.items(),
                                                  names=["test_id", "test_name"]), fill_value=0)
               .reset_index())
    summary["pct_of_population"] = summary["exceptions"] / max(len(df), 1)

    benford_dist, benford_all = benford_first_digit(df)
    benford_dept_dist, benford_dept = benford_first_digit(df, by="department_name")
    risk = vendor_risk(df, exceptions)

    exceptions.to_csv(out / "exceptions.csv", index=False)
    summary.to_csv(out / "test_summary.csv", index=False)
    pd.concat([benford_dist, benford_dept_dist]).to_csv(out / "benford_distribution.csv", index=False)
    pd.concat([benford_all, benford_dept]).to_csv(out / "benford_summary.csv", index=False)
    risk.to_csv(out / "vendor_risk.csv", index=False)
    df.to_csv(out / "payments_clean.csv", index=False)
    (out / "data_profile.json").write_text(json.dumps(profile, indent=2))
    write_memo(out / "findings_memo.md", profile, summary, benford_all, benford_dept, risk)

    print(json.dumps(profile, indent=2))
    print(summary.to_string(index=False))
    print(benford_all.to_string(index=False))
    return df, exceptions, summary, risk


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True, help="Path to the Payments CSV")
    ap.add_argument("--output", default="output", help="Output folder")
    args = ap.parse_args()
    run(args.input, args.output)
