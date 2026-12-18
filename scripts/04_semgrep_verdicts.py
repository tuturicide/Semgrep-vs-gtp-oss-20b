"""Convert Semgrep JSON findings into one binary verdict per test case."""
import json
from pathlib import Path
import pandas as pd
from common import RESULTS, SAMPLE_CSV, parse_cwe, verdict_from_cwes

raw = json.loads((RESULTS / "semgrep_raw.json").read_text())
if raw.get("errors"):
    print(f"Semgrep reported {len(raw['errors'])} errors (see semgrep_raw.json)")

cwes_by_case, rules_by_case = {}, {}
for r in raw["results"]:
    case = Path(r["path"]).stem
    cwes = r.get("extra", {}).get("metadata", {}).get("cwe", [])
    cwes = cwes if isinstance(cwes, list) else [cwes]
    cwes_by_case.setdefault(case, set()).update(parse_cwe(c) for c in cwes)
    rules_by_case.setdefault(case, set()).add(r["check_id"].split(".")[-1])

sample = pd.read_csv(SAMPLE_CSV)
rows = []
for _, s in sample.iterrows():
    cid = f"Case{s.case_id:03d}"
    cwes = sorted(c for c in cwes_by_case.get(cid, set()) if c is not None)
    rows.append({
        "case_id": s.case_id,
        "semgrep_any_finding": int(cid in cwes_by_case),
        "semgrep_cwes": ";".join(map(str, cwes)),
        "semgrep_rules": ";".join(sorted(rules_by_case.get(cid, []))),
        "semgrep_verdict": verdict_from_cwes(s.category, cwes),
    })
out = pd.DataFrame(rows)
out.to_csv(RESULTS / "semgrep_verdicts.csv", index=False)
print(f"{out.semgrep_verdict.sum()} / {len(out)} cases flagged (CWE-matched); "
      f"{out.semgrep_any_finding.sum()} with any finding")
