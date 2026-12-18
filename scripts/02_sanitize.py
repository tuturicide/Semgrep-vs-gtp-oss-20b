"""Copy sampled test cases into data/cases/ with identifying hints removed.

Both tools analyse exactly these sanitized files. Removed / neutralised:
  * every comment (the licence header names the OWASP Benchmark, and inline
    comments such as "assigns constant to bar on true condition" describe the
    data flow, which would hint the answer to an LLM but not to Semgrep);
  * the @WebServlet path, which encodes the category (e.g. "/sqli-00/...");
  * the class name BenchmarkTestNNNNN (also used as parameter/header/cookie names);
  * the org.owasp.benchmark package prefix and other "benchmark" identifiers.
Program semantics are unchanged (only comments and names are touched).
"""
import re
import pandas as pd
from common import TESTCODE, CASES, SAMPLE_CSV


def strip_java_comments(src: str) -> str:
    """Remove // and /* */ comments, respecting string, char and text-block literals."""
    out, i, n = [], 0, len(src)
    while i < n:
        c = src[i]
        if src.startswith('"""', i):                       # text block
            j = src.find('"""', i + 3)
            j = n if j == -1 else j + 3
            out.append(src[i:j]); i = j
        elif c in ('"', "'"):                              # string / char literal
            j = i + 1
            while j < n and src[j] != c:
                j += 2 if src[j] == "\\" else 1
            out.append(src[i:j + 1]); i = j + 1
        elif src.startswith("//", i):
            j = src.find("\n", i)
            i = n if j == -1 else j
        elif src.startswith("/*", i):
            j = src.find("*/", i + 2)
            i = n if j == -1 else j + 2
        else:
            out.append(c); i += 1
    text = "".join(out)
    text = "\n".join(line.rstrip() for line in text.splitlines())
    return re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"


def sanitize(src: str, cid: str) -> str:
    out = strip_java_comments(src)
    out = re.sub(r'@WebServlet\(value\s*=\s*"[^"]*"\)', f'@WebServlet(value = "/app/{cid}")', out)
    out = re.sub(r"BenchmarkTest\d{5}", cid, out)
    out = out.replace("org.owasp.benchmark", "com.example.app")
    out = re.sub(r"(?i)benchmark", "app", out)             # e.g. benchmarkprops, benchmark.properties
    return out


if __name__ == "__main__":
    sample = pd.read_csv(SAMPLE_CSV)
    CASES.mkdir(parents=True, exist_ok=True)
    for old in CASES.glob("*.java"):
        old.unlink()
    for _, row in sample.iterrows():
        cid = f"Case{row.case_id:03d}"
        src = (TESTCODE / f"{row.test_name}.java").read_text(encoding="utf-8")
        out = sanitize(src, cid)
        assert "benchmark" not in out.lower() and "owasp.benchmark" not in out
        assert "//" not in re.sub(r'"(?:\\.|[^"\\])*"', '""', out), f"comment left in {row.test_name}"
        (CASES / f"{cid}.java").write_text(out, encoding="utf-8")
    print(f"Wrote {len(sample)} sanitized files to {CASES}")
