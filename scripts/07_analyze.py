"""Descriptive metrics, McNemar's test, SPSS export and figures.

Works with Semgrep alone (pilot) or with both tools once llm_verdicts.csv exists.
Outputs:
  results/metrics.csv            confusion counts + metrics per tool (with 95 % Wilson CIs)
  results/per_category.csv       accuracy / TPR / FPR per category per tool
  results/mcnemar.json           2x2 table of correct/incorrect + exact and chi2 McNemar
  results/spss_dataset.csv       one row per case, ready for IBM SPSS (Analyze > Descriptive
                                 Statistics > Crosstabs > Statistics > McNemar)
  figures/*.png
"""
import json
import numpy as np
import pandas as pd
from scipy.stats import binomtest, chi2
from statsmodels.stats.proportion import proportion_confint
from common import RESULTS, FIGURES, SAMPLE_CSV

LLM_LABEL = "gpt-oss-20b"
BLUE, ORANGE, INK, INK2, GRID = "#257de0", "#f47230", "#191919", "#666666", "#e6e6e6"


def metrics(truth: pd.Series, pred: pd.Series) -> dict:
    tp = int(((pred == 1) & (truth == 1)).sum()); fp = int(((pred == 1) & (truth == 0)).sum())
    tn = int(((pred == 0) & (truth == 0)).sum()); fn = int(((pred == 0) & (truth == 1)).sum())
    n = tp + fp + tn + fn
    div = lambda a, b: a / b if b else float("nan")
    prec, rec = div(tp, tp + fp), div(tp, tp + fn)
    ci = lambda k, m: proportion_confint(k, m, method="wilson") if m else (np.nan, np.nan)
    acc_lo, acc_hi = ci(tp + tn, n)
    return {
        "n": n, "TP": tp, "FP": fp, "TN": tn, "FN": fn,
        "accuracy": div(tp + tn, n), "accuracy_ci_low": acc_lo, "accuracy_ci_high": acc_hi,
        "precision": prec,
        "recall_TPR": rec,
        "FPR": div(fp, fp + tn),
        "FNR": div(fn, fn + tp),
        "specificity_TNR": div(tn, tn + fp),
        "F1": div(2 * prec * rec, prec + rec) if prec == prec and rec == rec else float("nan"),
        "youden_TPR_minus_FPR": rec - div(fp, fp + tn),
    }


def mcnemar(a_ok: pd.Series, b_ok: pd.Series, a: str, b: str) -> dict:
    both = int((a_ok & b_ok).sum()); neither = int((~a_ok & ~b_ok).sum())
    only_a = int((a_ok & ~b_ok).sum()); only_b = int((~a_ok & b_ok).sum())
    disc = only_a + only_b
    exact_p = binomtest(only_a, disc, 0.5).pvalue if disc else 1.0
    chi2_cc = (abs(only_a - only_b) - 1) ** 2 / disc if disc else 0.0
    return {
        "table": {f"{a}_correct&{b}_correct": both, f"{a}_correct&{b}_incorrect": only_a,
                  f"{a}_incorrect&{b}_correct": only_b, f"{a}_incorrect&{b}_incorrect": neither},
        "discordant_pairs": disc,
        "exact_binomial_p": exact_p,
        "chi2_continuity_corrected": chi2_cc, "chi2_df": 1,
        "chi2_p": float(chi2.sf(chi2_cc, 1)),
        "accuracy_difference": (only_a - only_b) / len(a_ok),
        "odds_ratio_discordant": only_a / only_b if only_b else float("inf"),
    }


def plot(metric_df: pd.DataFrame, per_cat: pd.DataFrame, tools: list[str]):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": INK2,
                         "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2})
    colors = {"Semgrep": BLUE, LLM_LABEL: ORANGE}
    FIGURES.mkdir(exist_ok=True)

    def bars(ax, labels, series, ylabel):
        x = np.arange(len(labels)); w = 0.8 / len(series)
        for i, (name, vals) in enumerate(series.items()):
            pos = x - 0.4 + w * (i + 0.5)
            ax.bar(pos, vals, w - 0.02, color=colors[name], label=name, zorder=2)
            for p, v in zip(pos, vals):
                ax.text(p, v + 0.015, f"{v:.2f}", ha="center", va="bottom", fontsize=7, color=INK)
        ax.set_xticks(x, labels); ax.set_ylim(0, 1.1); ax.set_ylabel(ylabel)
        ax.yaxis.grid(True, color=GRID, zorder=0); ax.set_axisbelow(True)
        for s in ("top", "right"): ax.spines[s].set_visible(False)
        if len(series) > 1: ax.legend(frameon=False, loc="upper right", ncol=len(series))

    keys = ["accuracy", "precision", "recall_TPR", "FPR", "FNR", "F1"]
    labels = ["Accuracy", "Precision", "Recall", "FPR", "FNR", "F1"]
    fig, ax = plt.subplots(figsize=(6.5, 3.0))
    bars(ax, labels, {t: metric_df.loc[t, keys].astype(float).values for t in tools}, "Value")
    fig.tight_layout(); fig.savefig(FIGURES / "fig1_metrics.png", dpi=200); plt.close(fig)

    cats = sorted(per_cat.category.unique())
    fig, ax = plt.subplots(figsize=(6.5, 3.0))
    bars(ax, cats, {t: per_cat[per_cat.tool == t].set_index("category").loc[cats, "accuracy"].values
                    for t in tools}, "Accuracy (n = 20 per category)")
    ax.tick_params(axis="x", rotation=30)
    fig.tight_layout(); fig.savefig(FIGURES / "fig2_accuracy_by_category.png", dpi=200); plt.close(fig)


def main():
    df = pd.read_csv(SAMPLE_CSV).merge(pd.read_csv(RESULTS / "semgrep_verdicts.csv"), on="case_id")
    tools = {"Semgrep": "semgrep_verdict"}
    llm_file = RESULTS / "llm_verdicts.csv"
    if llm_file.exists():
        df = df.merge(pd.read_csv(llm_file), on="case_id", how="inner")
        tools[LLM_LABEL] = "llm_verdict"
    truth = df.real_vulnerability

    m = pd.DataFrame({t: metrics(truth, df[c]) for t, c in tools.items()}).T
    m.to_csv(RESULTS / "metrics.csv", float_format="%.4f")
    print(m[["n", "TP", "FP", "TN", "FN", "accuracy", "precision", "recall_TPR", "FPR", "FNR", "F1"]].round(3))

    rows = []
    for t, c in tools.items():
        for cat, g in df.groupby("category"):
            mm = metrics(g.real_vulnerability, g[c])
            rows.append({"tool": t, "category": cat, **{k: mm[k] for k in
                         ["TP", "FP", "TN", "FN", "accuracy", "recall_TPR", "FPR"]}})
    per_cat = pd.DataFrame(rows)
    per_cat.to_csv(RESULTS / "per_category.csv", index=False, float_format="%.3f")

    # Sensitivity analysis: cases whose ground truth depends on an algorithm name read from
    # benchmark.properties (not visible to either tool) are excluded.
    import re
    from common import CASES
    df["needs_external_config"] = [
        int(bool(re.search(r'getProperty\("(hash|crypto)Alg', (CASES / f"Case{c:03d}.java").read_text())))
        for c in df.case_id]
    sub = df[df.needs_external_config == 0]
    ms = pd.DataFrame({t: metrics(sub.real_vulnerability, sub[c]) for t, c in tools.items()}).T
    ms.to_csv(RESULTS / "metrics_excl_external_config.csv", float_format="%.4f")
    print(f"\nExcluding {df.needs_external_config.sum()} cases that depend on benchmark.properties:")
    print(ms[["n", "TP", "FP", "TN", "FN", "accuracy", "precision", "recall_TPR", "FPR", "F1"]].round(3))

    spss = df[["case_id", "test_name", "category", "real_vulnerability", "needs_external_config"]].copy()
    for t, c in tools.items():
        short = "semgrep" if t == "Semgrep" else "llm"
        spss[f"{short}_verdict"] = df[c]
        spss[f"{short}_correct"] = (df[c] == truth).astype(int)
    spss.to_csv(RESULTS / "spss_dataset.csv", index=False)

    if len(tools) == 2:
        res = mcnemar(spss.semgrep_correct.astype(bool), spss.llm_correct.astype(bool),
                      "semgrep", "llm")
        (RESULTS / "mcnemar.json").write_text(json.dumps(res, indent=2))
        print(json.dumps(res, indent=2))

    plot(m, per_cat, list(tools))


if __name__ == "__main__":
    main()
