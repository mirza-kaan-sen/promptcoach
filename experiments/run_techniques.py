"""Experiment 2: compare zero-shot, few-shot and chain-of-thought refinements.

For a subset of prompts, the Refiner is forced to use one technique (single iteration),
then the Evaluator judges original vs. refined output.
Usage:  python experiments/run_techniques.py
Writes: experiments/results/technique_results.jsonl
"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dotenv import load_dotenv  # noqa: E402

from promptcoach import LLM, PromptCoach, RUBRIC  # noqa: E402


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
OUT = HERE / "results" / "technique_results.jsonl"
OUT.parent.mkdir(exist_ok=True)
SUBSET = [1, 6, 11, 16, 21, 27]  # 6 prompts, two per domain
TECHNIQUES = ["zero-shot", "few-shot", "chain-of-thought"]

prompts = {p["id"]: p for p in json.loads((HERE / "test_prompts.json").read_text(encoding="utf-8"))}
done = {(r["id"], r["technique"]) for r in _load_lines(OUT)}

coach = PromptCoach(LLM())
for pid in SUBSET:
    item = prompts[pid]
    if all((pid, t) in done for t in TECHNIQUES):
        continue
    try:
        analysis = coach.analyze(item["prompt"])
        original_output = coach.run(item["prompt"])
    except Exception as e:
        print(f"[{pid:>2}] ERROR, skipped: {str(e)[:200]}", flush=True)
        continue
    for t in TECHNIQUES:
        if (pid, t) in done:
            continue
        try:
            ref = coach.refine(item["prompt"], analysis, technique=t)
            improved = ref.get("improved_prompt", item["prompt"])
            out = coach.run(improved)
            ev = coach.evaluate(item["prompt"], original_output, out)
        except Exception as e:
            print(f"[{pid:>2}] {t} ERROR, skipped: {str(e)[:200]}", flush=True)
            continue
        q = sum(ev["improved"].get(k, 0) for k in RUBRIC) / len(RUBRIC)
        q0 = sum(ev["original"].get(k, 0) for k in RUBRIC) / len(RUBRIC)
        row = {**item, "technique": t, "improved_prompt": improved, "quality_before": round(q0, 2),
               "quality_after": round(q, 2), "winner": ev["winner"], "evaluation": ev}
        with OUT.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(f"[{pid:>2}] {t:<16} quality {q0:.2f} -> {q:.2f}  winner={ev['winner']}", flush=True)
print("API calls:", coach.llm.calls, flush=True)
os._exit(0)
