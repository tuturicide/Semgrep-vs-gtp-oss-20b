"""Draw a stratified random sample of OWASP Benchmark v1.2 test cases.

Strata = category (11) x ground truth (vulnerable / not vulnerable) = 22 cells.
Equal allocation: N_PER_CELL cases per cell, drawn without replacement with a
fixed seed, so the sample is reproducible and balanced (50 % vulnerable).
"""
import argparse
import pandas as pd
from common import EXPECTED, SAMPLE_CSV, DATA

ap = argparse.ArgumentParser()
ap.add_argument("--per-cell", type=int, default=10)
ap.add_argument("--seed", type=int, default=2026)
args = ap.parse_args()

df = pd.read_csv(EXPECTED, comment=None, skiprows=1, header=None,
                 names=["test_name", "category", "real_vulnerability", "cwe"])
df["real_vulnerability"] = df["real_vulnerability"].astype(str).str.strip().str.lower().eq("true").astype(int)

assert df.groupby(["category", "real_vulnerability"]).size().min() >= args.per_cell
sample = (df.groupby(["category", "real_vulnerability"])
            .sample(n=args.per_cell, random_state=args.seed)
            .sort_values("test_name")
            .reset_index(drop=True))
sample.insert(0, "case_id", range(1, len(sample) + 1))

DATA.mkdir(exist_ok=True)
sample.to_csv(SAMPLE_CSV, index=False)
print(f"Population: {len(df)} test cases; sample: {len(sample)} (seed={args.seed}, {args.per_cell}/cell)")
print(sample.groupby(["category", "real_vulnerability"]).size().unstack())
