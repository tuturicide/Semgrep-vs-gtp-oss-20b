"""Query a local open-weight LLM through Ollama once per (case, run) and store every raw response.

Standardised settings (also written into every output record):
  model         gpt-oss:20b (override with --model; the exact weights digest is recorded)
  thinking      think="medium" (gpt-oss reasoning level; the model's default)
  temperature   0 and a fixed seed -> repeated runs should give the same answer
  output        JSON constrained by a JSON schema (Ollama "format")
  prompt        config/prompt.md, identical for all cases, no category hint
  context       num_ctx 8192, num_predict 8192 (covers thinking + answer)

Usage (Ollama must be running: `ollama serve`, and the model pulled: `ollama pull gpt-oss:20b`):
  python 05_run_llm.py --check                 # checks the server, the model, and one test call
  python 05_run_llm.py --limit 3               # pilot on 3 cases: look at results/llm_raw.jsonl
  python 05_run_llm.py                         # run 1 on all 220 cases (resumes if interrupted)
  python 05_run_llm.py --runs 2 --limit 30     # stability check: run 2 on the first 30 cases
"""
import argparse
import json
import sys
import time
import urllib.request
from datetime import datetime, timezone

import pandas as pd
from common import ROOT, CASES, RESULTS, SAMPLE_CSV

DEFAULT_MODEL = "gpt-oss:20b"
THINK = "low"
SEED = 2026
OPTIONS = {"temperature": 0, "seed": SEED, "num_ctx": 8192, "num_predict": 8192}
PROMPT_TEMPLATE = (ROOT / "config" / "prompt.md").read_text(encoding="utf-8")
OUT = RESULTS / "llm_raw.jsonl"

SCHEMA = {
    "type": "object",
    "properties": {
        "vulnerable": {"type": "boolean"},
        "findings": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "cwe_id": {"type": "integer"},
                    "vulnerability_type": {"type": "string"},
                    "line": {"type": "integer"},
                    "explanation": {"type": "string"},
                },
                "required": ["cwe_id", "vulnerability_type", "line", "explanation"],
            },
        },
    },
    "required": ["vulnerable", "findings"],
}


def post(host: str, path: str, body: dict | None = None, timeout: int = 1800) -> dict:
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(f"{host}{path}", data=data,
                                 headers={"Content-Type": "application/json"},
                                 method="GET" if body is None else "POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def build_prompt(code: str) -> str:
    numbered = "\n".join(f"{i:3d}  {line}" for i, line in enumerate(code.splitlines(), 1))
    return PROMPT_TEMPLATE.replace("{code}", numbered)


def model_info(host: str, model: str) -> dict:
    tags = post(host, "/api/tags")["models"]
    match = [m for m in tags if m["name"] == model or m["model"] == model]
    if not match:
        sys.exit(f"Model {model} not found locally. Run: ollama pull {model}")
    version = post(host, "/api/version").get("version")
    return {"model_digest": match[0]["digest"], "ollama_version": version,
            "model_size_bytes": match[0].get("size")}


def call(host: str, model: str, info: dict, case_id: int, run: int) -> dict:
    code = (CASES / f"Case{case_id:03d}.java").read_text(encoding="utf-8")
    t0 = time.time()
    resp = post(host, "/api/chat", {
        "model": model,
        "messages": [{"role": "user", "content": build_prompt(code)}],
        "format": SCHEMA,
        "think": THINK,
        "options": OPTIONS,
        "stream": False,
        "keep_alive": "30m",
    })
    return {
        "case_id": case_id, "run": run,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "model": model, **info, "think": THINK, "options": OPTIONS,
        "done_reason": resp.get("done_reason"),
        "prompt_tokens": resp.get("prompt_eval_count"), "output_tokens": resp.get("eval_count"),
        "latency_s": round(time.time() - t0, 1),
        "thinking": resp.get("message", {}).get("thinking", ""),
        "text": resp.get("message", {}).get("content", ""),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--host", default="http://localhost:11434")
    ap.add_argument("--runs", type=int, default=1, help="run numbers 1..N to make sure exist")
    ap.add_argument("--limit", type=int, default=None, help="only the first N cases")
    ap.add_argument("--check", action="store_true", help="test the setup on case 1 and exit")
    args = ap.parse_args()

    try:
        info = model_info(args.host, args.model)
    except OSError as e:
        sys.exit(f"Cannot reach Ollama at {args.host} ({e}). Start it with: ollama serve")

    if args.check:
        print(f"Ollama {info['ollama_version']}, model {args.model}, digest {info['model_digest'][:12]}")
        rec = call(args.host, args.model, info, 1, 0)
        print(f"Case001 answered in {rec['latency_s']} s, done_reason={rec['done_reason']}, "
              f"{rec['prompt_tokens']} prompt + {rec['output_tokens']} output tokens")
        print("Answer:", rec["text"][:600])
        json.loads(rec["text"])
        print("OK: valid JSON. Estimated time for 220 cases: "
              f"{rec['latency_s'] * 220 / 3600:.1f} h")
        return

    case_ids = pd.read_csv(SAMPLE_CSV).case_id.tolist()[: args.limit]
    done = set()
    if OUT.exists():
        for line in OUT.read_text().splitlines():
            r = json.loads(line)
            done.add((r["case_id"], r["run"]))
    todo = [(c, r) for r in range(1, args.runs + 1) for c in case_ids if (c, r) not in done]
    print(f"{len(done)} calls already stored, {len(todo)} to do with {args.model}")

    RESULTS.mkdir(exist_ok=True)
    t_start = time.time()
    with OUT.open("a") as f:
        for i, (c, r) in enumerate(todo, 1):
            try:
                rec = call(args.host, args.model, info, c, r)
            except OSError as e:
                print(f"case {c} run {r}: {e}; rerun the script to retry")
                continue
            f.write(json.dumps(rec) + "\n"); f.flush()
            eta = (time.time() - t_start) / i * (len(todo) - i) / 60
            print(f"{i}/{len(todo)}  Case{c:03d} run {r}  {rec['latency_s']} s  "
                  f"{rec['done_reason']}  ~{eta:.0f} min left")


if __name__ == "__main__":
    main()
