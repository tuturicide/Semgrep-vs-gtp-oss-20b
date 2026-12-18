"""Shared paths and helpers for the SAST-vs-LLM pipeline."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BENCH = ROOT / "ext" / "BenchmarkJava"
TESTCODE = BENCH / "src" / "main" / "java" / "org" / "owasp" / "benchmark" / "testcode"
EXPECTED = BENCH / "expectedresults-1.2.csv"
DATA = ROOT / "data"
CASES = DATA / "cases"
RESULTS = ROOT / "results"
FIGURES = ROOT / "figures"
SAMPLE_CSV = DATA / "sample.csv"

CWE_MAP = {k: set(v) for k, v in json.loads((ROOT / "config" / "cwe_map.json").read_text()).items()
           if not k.startswith("_")}


def parse_cwe(value) -> int | None:
    """'CWE-89: SQL Injection' / 'CWE-89' / 89 / '89' -> 89."""
    if value is None:
        return None
    if isinstance(value, int):
        return value
    m = re.search(r"(\d+)", str(value))
    return int(m.group(1)) if m else None


def verdict_from_cwes(category: str, cwes) -> int:
    """1 = tool says 'vulnerable for this case's category', 0 otherwise."""
    accepted = CWE_MAP[category]
    return int(any(c in accepted for c in cwes if c is not None))
