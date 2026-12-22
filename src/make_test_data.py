"""
Generates a synthetic file in the same schema as the City of Chicago Payments
export, with known anomalies planted. Used only to verify the tests work.
It is NOT real data and should not be used for findings.
"""
import numpy as np
import pandas as pd

rng = np.random.default_rng(42)
N = 20_000
vendors = [f"VENDOR {i:04d} INC" for i in range(800)]
depts = ["DEPARTMENT OF TRANSPORTATION", "DEPARTMENT OF FINANCE", "CHICAGO POLICE DEPARTMENT",
         "DEPARTMENT OF STREETS AND SANITATION", "DEPARTMENT OF AVIATION", "DEPARTMENT OF WATER MANAGEMENT"]

# business days only, so weekend flags come only from planted rows
dates = pd.bdate_range("2024-01-01", "2025-12-31")
amounts = np.round(np.exp(rng.uniform(np.log(20), np.log(500_000), N)), 2)  # log-uniform ~ Benford
df = pd.DataFrame({
    "VOUCHER NUMBER": [f"PV{rng.integers(10**10, 10**11)}" for _ in range(N)],
    "AMOUNT": amounts,
    "CHECK DATE": rng.choice(dates, N),
    "DEPARTMENT NAME": rng.choice(depts, N),
    "CONTRACT NUMBER": "",
    "VENDOR NAME": rng.choice(vendors, N),
    "CASHED": "Yes",
})
# avoid accidental round thousands in the clean data
df.loc[df["AMOUNT"] % 1000 == 0, "AMOUNT"] += 0.37

planted = []
def add(rows, tag):
    for r in rows:
        r.setdefault("CONTRACT NUMBER", ""); r.setdefault("CASHED", "Yes")
        r.setdefault("DEPARTMENT NAME", depts[0])
        planted.append((tag, r["VOUCHER NUMBER"]))
    return pd.DataFrame(rows)

d = pd.Timestamp
extra = [
    add([{"VOUCHER NUMBER": "PVDUP1A", "AMOUNT": 48213.55, "CHECK DATE": d("2025-03-12"), "VENDOR NAME": "ACME PAVING CO"},
         {"VOUCHER NUMBER": "PVDUP1B", "AMOUNT": 48213.55, "CHECK DATE": d("2025-03-12"), "VENDOR NAME": "ACME PAVING CO"}], "D1"),
    add([{"VOUCHER NUMBER": "PVNEAR1A", "AMOUNT": 7311.20, "CHECK DATE": d("2025-05-05"), "VENDOR NAME": "LAKESIDE SUPPLY LLC"},
         {"VOUCHER NUMBER": "PVNEAR1B", "AMOUNT": 7311.20, "CHECK DATE": d("2025-05-09"), "VENDOR NAME": "LAKESIDE SUPPLY LLC"}], "D2"),
    add([{"VOUCHER NUMBER": "PVSPLIT1A", "AMOUNT": 9200.00 + 0.15, "CHECK DATE": d("2025-06-17"), "VENDOR NAME": "NORTH SHORE CONSULTING"},
         {"VOUCHER NUMBER": "PVSPLIT1B", "AMOUNT": 8100.40, "CHECK DATE": d("2025-06-17"), "VENDOR NAME": "NORTH SHORE CONSULTING"}], "S1"),
    add([{"VOUCHER NUMBER": "PVBELOW1", "AMOUNT": 24_850.00 + 0.10, "CHECK DATE": d("2025-07-08"), "VENDOR NAME": "MIDWAY ELECTRIC"}], "T1"),
    add([{"VOUCHER NUMBER": "PVROUND1", "AMOUNT": 15000.00, "CHECK DATE": d("2025-08-04"), "VENDOR NAME": "LOOP MEDIA GROUP"}], "R1"),
    add([{"VOUCHER NUMBER": "PVWKND1", "AMOUNT": 3412.77, "CHECK DATE": d("2025-09-13"), "VENDOR NAME": "WEST SIDE TOWING"}], "W1"),
]
df = pd.concat([df] + extra, ignore_index=True)

# rolled-up historical rows (year only), which the pipeline should exclude
rolled = pd.DataFrame({"VOUCHER NUMBER": ["2001001", "2001002"], "AMOUNT": [125000.0, 98000.0],
                       "CHECK DATE": ["2019", "2018"], "DEPARTMENT NAME": ["", ""],
                       "CONTRACT NUMBER": ["11879", "11879"], "VENDOR NAME": ["OLD VENDOR CO"] * 2, "CASHED": ["", ""]})

df["CHECK DATE"] = pd.to_datetime(df["CHECK DATE"]).dt.strftime("%m/%d/%Y")
df["AMOUNT"] = df["AMOUNT"].map("${:,.2f}".format)
df = pd.concat([df, rolled], ignore_index=True)
df.to_csv("data/synthetic_test_payments.csv", index=False)
pd.DataFrame(planted, columns=["test_id", "voucher_number"]).to_csv("data/planted_anomalies.csv", index=False)
print(f"Wrote {len(df):,} rows, {len(planted)} planted anomalies")
