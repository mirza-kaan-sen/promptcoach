"""Experiment 1: run the full PromptCoach loop on the 30-prompt test set.

Usage:  python experiments/run_experiment.py
Writes: experiments/results/main_results.jsonl (one line per prompt, resumable)
"""
import json
import os
import sys
from dataclasses import asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dotenv import load_dotenv  # noqa: E402

from promptcoach import LLM, PromptCoach  # noqa: E402


def _load_lines(path):
    """Read JSONL robustly (older Windows runs wrote cp1252); rewrite it as UTF-8."""
    if not path.exists():
        return []
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        text = raw.decode("cp1252", errors="replace")
        path.write_text(text, encoding="utf-8")
    return [json.loads(l) for l in text.splitlines() if l.strip()]


load_dotenv()
HERE = Path(__file__).resolve().parent
OUT = HERE / "results" / "main_results.jsonl"
OUT.parent.mkdir(exist_ok=True)

prompts = json.loads((HERE / "test_prompts.json").read_text(encoding="utf-8"))
done = {r["id"] for r in _load_lines(OUT)}
coach = PromptCoach(LLM())

for item in prompts:
    if item["id"] in done:
        continue
    print(f"[{item['id']:>2}/30] {item['prompt']}", flush=True)
    try:
        r = coach.coach(item["prompt"])
    except Exception as e:  # skip this prompt, it can be resumed later
        print(f"      ERROR, skipped: {str(e)[:200]}", flush=True)
        continue
    row = {**item, **asdict(r),
           "framework_before": r.framework_before, "framework_after": r.framework_after,
           "quality_before": r.quality_before, "quality_after": r.quality_after}
    with OUT.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"      framework {r.framework_before} -> {r.framework_after} | quality {r.quality_before} -> "
          f"{r.quality_after} | iters {r.iterations} | winner {r.evaluation.get('winner')}", flush=True)
print("API calls:", coach.llm.calls, flush=True)
os._exit(0)  # do not hang on background HTTP threads
