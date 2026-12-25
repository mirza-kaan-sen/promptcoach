"""Turn experiment results into summary tables and charts.

Usage:  python experiments/analyze_results.py
Writes: experiments/results/summary.json and experiments/results/*.png
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

RES = Path(__file__).resolve().parent / "results"
DIMS = ["task", "role", "format", "context", "refinement"]
C_BEFORE, C_AFTER = "#C0504D", "#4F81BD"


def load(name):
    p = RES / name
    if not p.exists():
        return pd.DataFrame()
    raw = p.read_bytes()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        text = raw.decode("cp1252", errors="replace")
    return pd.DataFrame([json.loads(l) for l in text.splitlines() if l.strip()])


main = load("main_results.jsonl")
tech = load("technique_results.jsonl")
summary = {}

if not main.empty:
    for d in DIMS:
        main[f"{d}_before"] = main["analysis_before"].apply(lambda a: a.get("scores", {}).get(d, 0))
        main[f"{d}_after"] = main["analysis_after"].apply(lambda a: a.get("scores", {}).get(d, 0))
    main["winner"] = main["evaluation"].apply(lambda e: e.get("winner"))
    summary["n_prompts"] = int(len(main))
    summary["framework_before_mean"] = round(main.framework_before.mean(), 2)
    summary["framework_after_mean"] = round(main.framework_after.mean(), 2)
    summary["quality_before_mean"] = round(main.quality_before.mean(), 2)
    summary["quality_after_mean"] = round(main.quality_after.mean(), 2)
    summary["quality_gain_mean"] = round((main.quality_after - main.quality_before).mean(), 2)
    summary["improved_win_rate"] = round((main.winner == "improved").mean() * 100, 1)
    summary["original_win_rate"] = round((main.winner == "original").mean() * 100, 1)
    summary["tie_rate"] = round((main.winner == "tie").mean() * 100, 1)
    summary["iterations_mean"] = round(main.iterations.mean(), 2)
    summary["iterations_counts"] = {int(k): int(v) for k, v in main.iterations.value_counts().sort_index().items()}
    summary["reached_threshold_pct"] = round((main.quality_after >= 4.0).mean() * 100, 1)
    summary["dimensions"] = {d: {"before": round(main[f"{d}_before"].mean(), 2),
                                 "after": round(main[f"{d}_after"].mean(), 2)} for d in DIMS}
    by_dom = main.groupby("domain")[["framework_before", "framework_after", "quality_before", "quality_after"]].mean()
    summary["by_domain"] = by_dom.round(2).to_dict(orient="index")
    rub_keys = ["relevance", "specificity", "accuracy", "format_compliance", "usefulness"]
    summary["rubric"] = {k: {"before": round(main.evaluation.apply(lambda e: e["original"].get(k, 0)).mean(), 2),
                             "after": round(main.evaluation.apply(lambda e: e["improved"].get(k, 0)).mean(), 2)}
                         for k in rub_keys}

    # Figure: framework dimensions before/after
    fig, ax = plt.subplots(figsize=(8, 4), dpi=200)
    x = range(len(DIMS)); w = 0.38
    b = [summary["dimensions"][d]["before"] for d in DIMS]; a = [summary["dimensions"][d]["after"] for d in DIMS]
    ax.bar([i - w / 2 for i in x], b, w, label="Original prompt", color=C_BEFORE)
    ax.bar([i + w / 2 for i in x], a, w, label="Improved prompt", color=C_AFTER)
    for i, (vb, va) in enumerate(zip(b, a)):
        ax.text(i - w / 2, vb + 0.05, f"{vb:.1f}", ha="center", fontsize=8)
        ax.text(i + w / 2, va + 0.05, f"{va:.1f}", ha="center", fontsize=8)
    ax.set_xticks(list(x)); ax.set_xticklabels([d.title() for d in DIMS]); ax.set_ylim(0, 5.5)
    ax.set_ylabel("Mean score (1–5)"); ax.set_title(f"Five-Step Framework scores (n={len(main)})")
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=2); ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(); fig.savefig(RES / "fig_framework.png"); plt.close(fig)

    # Figure: output quality rubric before/after
    fig, ax = plt.subplots(figsize=(8, 4), dpi=200)
    x = range(len(rub_keys))
    b = [summary["rubric"][k]["before"] for k in rub_keys]; a = [summary["rubric"][k]["after"] for k in rub_keys]
    ax.bar([i - w / 2 for i in x], b, w, label="Original output", color=C_BEFORE)
    ax.bar([i + w / 2 for i in x], a, w, label="Improved output", color=C_AFTER)
    for i, (vb, va) in enumerate(zip(b, a)):
        ax.text(i - w / 2, vb + 0.05, f"{vb:.1f}", ha="center", fontsize=8)
        ax.text(i + w / 2, va + 0.05, f"{va:.1f}", ha="center", fontsize=8)
    ax.set_xticks(list(x)); ax.set_xticklabels([k.replace("_", " ").title() for k in rub_keys])
    ax.set_ylim(0, 5.5); ax.set_ylabel("Mean judge score (1–5)")
    ax.set_title(f"Output quality judged by the Evaluator agent (n={len(main)})")
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=2); ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(); fig.savefig(RES / "fig_quality.png"); plt.close(fig)

if not tech.empty:
    t = tech.groupby("technique").agg(quality_after=("quality_after", "mean"),
                                      quality_before=("quality_before", "mean"),
                                      win_rate=("winner", lambda s: (s == "improved").mean() * 100))
    order = [o for o in ["zero-shot", "few-shot", "chain-of-thought"] if o in t.index]
    t = t.loc[order]
    summary["techniques"] = t.round(2).to_dict(orient="index")
    summary["techniques_n_prompts"] = int(tech.id.nunique())
    fig, ax = plt.subplots(figsize=(7, 3.8), dpi=200)
    ax.bar(order, t.quality_after, color=["#9BBB59", "#F79646", "#8064A2"][:len(order)])
    ax.axhline(t.quality_before.mean(), color=C_BEFORE, ls="--", lw=1.2, label=f"Original prompt (mean {t.quality_before.mean():.2f})")
    for i, v in enumerate(t.quality_after):
        ax.text(i, v - 0.35, f"{v:.2f}", ha="center", fontsize=11, color="white", weight="bold")
    ax.set_ylim(0, 5.5); ax.set_ylabel("Mean judge score (1–5)")
    ax.set_title(f"Refinement technique comparison (n={tech.id.nunique()} prompts)")
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=2); ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(); fig.savefig(RES / "fig_techniques.png"); plt.close(fig)

(RES / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
print(json.dumps(summary, indent=2))
