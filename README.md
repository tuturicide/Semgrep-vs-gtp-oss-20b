# SAST vs LLM: Semgrep vs gpt-oss-20b on the OWASP Benchmark

Research Methods in Cybersecurity — Nathan Jeannot & Arthur Drahy, Jönköping University.

**RQ.** Is there a statistically significant difference in vulnerability-classification accuracy
between Semgrep and a locally run open-weight LLM (gpt-oss-20b) when both analyse the same
OWASP Benchmark Java test cases?

## Pinned inputs

| Item | Version |
|---|---|
| OWASP Benchmark (BenchmarkJava) | commit `10dfcc54ad02dcfcb358b0ba4a0fef8c919a6d17`, `expectedresults-1.2.csv` |
| Semgrep CE | 1.187.0 (`pip install semgrep==1.187.0`) |
| Ruleset | `semgrep/semgrep-rules` commit `a5ad1714f00c9f7fde980cab0ea1d6dc6d414fd2`, directory `java/` (113 rules) |
| LLM | `gpt-oss:20b` via Ollama, `think="medium"`, temperature 0, seed 2026, JSON-schema output; weights digest and Ollama version logged with every answer |
| Sample | 220 cases, stratified 11 categories × {vulnerable, safe} × 10, seed 2026 |

## Setup

```bash
# 1. Benchmark and Semgrep rules (pinned)
mkdir ext && cd ext
git clone https://github.com/OWASP-Benchmark/BenchmarkJava.git
git -C BenchmarkJava checkout 10dfcc54ad02dcfcb358b0ba4a0fef8c919a6d17
git clone https://github.com/semgrep/semgrep-rules.git
git -C semgrep-rules checkout a5ad1714f00c9f7fde980cab0ea1d6dc6d414fd2
cd ..
pip install -r requirements.txt

# 2. Ollama (https://ollama.com/download) and the model (~14 GB download, needs ~16 GB RAM)
ollama pull gpt-oss:20b
```

## Testing the LLM setup (do this first)

```bash
cd scripts
python 05_run_llm.py --check      # server reachable? model present? one call -> valid JSON? time estimate
python 05_run_llm.py --limit 3    # three real cases; read results/llm_raw.jsonl
python 06_llm_verdicts.py         # verdicts for those three cases
```


## Full pipeline (`scripts/`)

| Step | Script | Output |
|---|---|---|
| 1 | `01_sample.py` | `data/sample.csv` – stratified random sample |
| 2 | `02_sanitize.py` | `data/cases/CaseNNN.java` – comments, category-revealing paths and "Benchmark" names removed; both tools read these files |
| 3 | `03_run_semgrep.sh` | `results/semgrep_raw.json` |
| 4 | `04_semgrep_verdicts.py` | `results/semgrep_verdicts.csv` |
| 5 | `05_run_llm.py` (then `--runs 2 --limit 30` for the stability check) | `results/llm_raw.jsonl` (resumable) |
| 6 | `06_llm_verdicts.py` | `results/llm_verdicts.csv` |
| 7 | `07_analyze.py` | `results/metrics.csv`, `per_category.csv`, `mcnemar.json`, `spss_dataset.csv`, `figures/` |

