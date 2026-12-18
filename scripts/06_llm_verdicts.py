"""Convert the LLM's raw JSON answers into one binary verdict per test case.

Rule (fixed before looking at results), identical to Semgrep's:
  verdict = 1 if at least one reported cwe_id is in the accepted CWE set of the case's
            category (config/cwe_map.json), else 0.
  The primary verdict is run 1 (temperature 0, fixed seed). Extra runs, if any, are used
  only to measure stability (share of cases whose verdict matches run 1).
  A run whose text is not valid JSON, or that did not finish normally (done_reason != "stop",
  e.g. the token limit was hit), counts as 0 = "no detection" and is reported separately.
"""
import json
from collections import defaultdict
import pandas as pd
from common import RESULTS, SAMPLE_CSV, verdict_from_cwes


def parse_run(rec: dict) -> tuple[list[int], bool]:
    """-> (reported CWE ids, parse_ok)."""
    if rec.get("done_reason") != "stop":
        return [], False
    try:
        obj = json.loads(rec["text"])
        return [int(f["cwe_id"]) for f in obj.get("findings", [])], True
    except (ValueError, KeyError, TypeError):
        return [], False


def main():
    sample = pd.read_csv(SAMPLE_CSV).set_index("case_id")
    runs = defaultdict(dict)
    for line in (RESULTS / "llm_raw.jsonl").read_text().splitlines():
        rec = json.loads(line)
        if rec["run"] >= 1:
            runs[rec["case_id"]][rec["run"]] = rec

    rows = []
    for cid, by_run in sorted(runs.items()):
        if 1 not in by_run:
            continue
        cat = sample.loc[cid, "category"]
        parsed = {r: parse_run(rec) for r, rec in by_run.items()}
        verdicts = {r: verdict_from_cwes(cat, cwes) for r, (cwes, _) in parsed.items()}
        extra = [verdicts[r] == verdicts[1] for r in verdicts if r != 1]
        cwes1, ok1 = parsed[1]
        rows.append({
            "case_id": cid,
            "llm_verdict": verdicts[1],
            "llm_any_finding": int(bool(cwes1)),
            "llm_cwes": ";".join(map(str, sorted(set(cwes1)))),
            "llm_parse_failure": int(not ok1),
            "llm_extra_runs": len(extra),
            "llm_extra_runs_agree": sum(extra),
            "llm_latency_s": by_run[1].get("latency_s"),
        })
    out = pd.DataFrame(rows)
    out.to_csv(RESULTS / "llm_verdicts.csv", index=False)
    rep = out[out.llm_extra_runs > 0]
    stab = (f"{rep.llm_extra_runs_agree.sum()}/{rep.llm_extra_runs.sum()} repeated runs "
            f"gave the same verdict as run 1" if len(rep) else "no repeated runs yet")
    print(f"{len(out)} cases; {out.llm_verdict.sum()} flagged; "
          f"{out.llm_parse_failure.sum()} unparseable/unfinished; {stab}; "
          f"median latency {out.llm_latency_s.median():.0f} s")


if __name__ == "__main__":
    main()
