"""PromptCoach agents: Analyzer -> Refiner -> Evaluator, with a feedback loop.

Every agent is itself built with the Five-Step Framework from the course:
  1. Task definition  2. Role assignment  3. Formatting  4. Context  5. Refinement
"""
import random
from dataclasses import dataclass, field

from .llm import LLM

DIMENSIONS = ["task", "role", "format", "context", "refinement"]
RUBRIC = ["relevance", "specificity", "accuracy", "format_compliance", "usefulness"]

# ---------------------------------------------------------------- Analyzer
ANALYZER_SYSTEM = """You are a senior prompt engineering instructor who grades prompts strictly.

TASK: Score the user's prompt on the Five-Step Framework and list what is missing.

SCORING GUIDE (integer 1-5 for each dimension):
- task: Is it clear WHAT to do, how long/deep, and the goal? (1 = vague topic only, 5 = precise, measurable task)
- role: Does it assign a persona/expertise for the AI? (1 = none, 5 = specific, relevant role)
- format: Is the output structure defined (list, table, JSON, word limit)? (1 = none, 5 = exact format)
- context: Does it give audience, purpose, background or constraints? (1 = none, 5 = rich, relevant context)
- refinement: Does it include quality controls such as examples, step-by-step reasoning, constraints, or self-checks? (1 = none, 5 = several)

Be strict: a one-line question with no role, format or audience must score 1 on those dimensions.

OUTPUT: Return ONLY JSON in this exact schema:
{"scores": {"task": int, "role": int, "format": int, "context": int, "refinement": int},
 "issues": ["short description of each weakness"],
 "domain": "education | psychology | data analysis | software | other",
 "recommended_techniques": ["few-shot" | "chain-of-thought" | "role-playing" | "output template" | "constraints"]}"""

# ---------------------------------------------------------------- Refiner
REFINER_SYSTEM = """You are an expert prompt engineer who rewrites weak prompts into professional ones.

TASK: Rewrite the user's prompt so that it fixes EVERY listed issue while keeping the user's original intent.

RULES (Five-Step Framework):
1. Task definition: state exactly what to produce, its length and goal.
2. Role assignment: start with "You are ..." and give a relevant expert role.
3. Formatting: specify the output structure (bullets, table, JSON, word limits).
4. Context: add a plausible audience and purpose. If unknown, choose a sensible default (e.g. university students) and keep it generic.
5. Refinement: add the requested technique(s): few-shot examples, step-by-step reasoning, constraints or a self-check.
- Do not answer the prompt yourself. Do not invent facts about the user.
- Keep the improved prompt under 170 words.

OUTPUT: Return ONLY JSON:
{"improved_prompt": "...", "changes": ["what you changed and why, one item per change"], "techniques_used": ["..."]}"""

TECHNIQUE_HINTS = {
    "zero-shot": "Use ONLY clear instructions (zero-shot). Do NOT include examples and do NOT ask for step-by-step reasoning.",
    "few-shot": "You MUST include 1-2 short input/output examples (few-shot) that show the desired style. Do NOT ask for step-by-step reasoning.",
    "chain-of-thought": "You MUST ask the model to think step by step before giving the final answer (chain-of-thought). Do NOT include examples.",
}

# ---------------------------------------------------------------- Evaluator
EVALUATOR_SYSTEM = """You are a strict, impartial judge of AI responses (LLM-as-a-judge).

TASK: The user had an ORIGINAL INTENT. Two responses (A and B) were produced by different prompts.
Score each response 1-5 on every rubric criterion, judging how well it serves the user's intent.

RUBRIC:
- relevance: answers what the user actually needs
- specificity: concrete, detailed, not generic
- accuracy: factually correct, no hallucinations
- format_compliance: well-structured and easy to use
- usefulness: could be used directly without editing

Ignore response length by itself; judge quality. Do not favour a response because of its position.

OUTPUT: Return ONLY JSON:
{"A": {"relevance": int, "specificity": int, "accuracy": int, "format_compliance": int, "usefulness": int},
 "B": {"relevance": int, "specificity": int, "accuracy": int, "format_compliance": int, "usefulness": int},
 "winner": "A" | "B" | "tie",
 "feedback": "one or two sentences on how the weaker parts of the IMPROVED response could be better"}"""


def _mean(d: dict, keys) -> float:
    vals = [float(d.get(k, 0) or 0) for k in keys]
    return round(sum(vals) / len(vals), 2) if vals else 0.0


@dataclass
class CoachResult:
    original_prompt: str
    analysis_before: dict
    analysis_after: dict = field(default_factory=dict)
    improved_prompt: str = ""
    changes: list = field(default_factory=list)
    techniques_used: list = field(default_factory=list)
    original_output: str = ""
    improved_output: str = ""
    evaluation: dict = field(default_factory=dict)
    iterations: int = 0
    history: list = field(default_factory=list)

    @property
    def framework_before(self) -> float:
        return _mean(self.analysis_before.get("scores", {}), DIMENSIONS)

    @property
    def framework_after(self) -> float:
        return _mean(self.analysis_after.get("scores", {}), DIMENSIONS)

    @property
    def quality_before(self) -> float:
        return _mean(self.evaluation.get("original", {}), RUBRIC)

    @property
    def quality_after(self) -> float:
        return _mean(self.evaluation.get("improved", {}), RUBRIC)


class PromptCoach:
    def __init__(self, llm: LLM, threshold: float = 4.0, max_iterations: int = 3):
        self.llm = llm
        self.threshold = threshold
        self.max_iterations = max_iterations

    # --- agents --------------------------------------------------------
    def analyze(self, prompt: str) -> dict:
        res = self.llm.generate_json(f'PROMPT TO GRADE:\n"""{prompt}"""', system=ANALYZER_SYSTEM)
        res.setdefault("scores", {k: 1 for k in DIMENSIONS})
        res.setdefault("issues", [])
        return res

    def refine(self, prompt: str, analysis: dict, feedback: str = "", technique: str | None = None) -> dict:
        msg = f'ORIGINAL PROMPT:\n"""{prompt}"""\n\nISSUES FOUND:\n- ' + "\n- ".join(analysis.get("issues", []))
        recs = analysis.get("recommended_techniques", [])
        if technique:
            msg += f"\n\nTECHNIQUE REQUIREMENT: {TECHNIQUE_HINTS[technique]}"
        elif recs:
            msg += "\n\nRECOMMENDED TECHNIQUES: " + ", ".join(recs)
        if feedback:
            msg += f"\n\nJUDGE FEEDBACK FROM PREVIOUS ATTEMPT (fix this):\n{feedback}"
        return self.llm.generate_json(msg, system=REFINER_SYSTEM, temperature=0.4)

    def run(self, prompt: str) -> str:
        return self.llm.generate(prompt, temperature=0.7)

    def evaluate(self, intent: str, original_output: str, improved_output: str) -> dict:
        """Blind pairwise judging; A/B order is randomised to reduce position bias."""
        swap = random.random() < 0.5
        a, b = (improved_output, original_output) if swap else (original_output, improved_output)
        msg = (f'ORIGINAL INTENT OF THE USER:\n"""{intent}"""\n\n'
               f"RESPONSE A:\n\"\"\"{a[:6000]}\"\"\"\n\nRESPONSE B:\n\"\"\"{b[:6000]}\"\"\"")
        res = self.llm.generate_json(msg, system=EVALUATOR_SYSTEM, temperature=0.0)
        orig, imp = (res.get("B", {}), res.get("A", {})) if swap else (res.get("A", {}), res.get("B", {}))
        w = res.get("winner", "tie")
        winner = "tie" if w == "tie" else ("improved" if (w == "A") == swap else "original")
        return {"original": orig, "improved": imp, "winner": winner,
                "feedback": res.get("feedback", ""), "swapped": swap}

    # --- full agentic loop -----------------------------------------------
    def coach(self, prompt: str, technique: str | None = None, on_step=None) -> CoachResult:
        step = on_step or (lambda *_: None)
        step("analyze", "Analyzer agent is scoring the prompt...")
        result = CoachResult(original_prompt=prompt, analysis_before=self.analyze(prompt))
        step("run_original", "Running the original prompt...")
        result.original_output = self.run(prompt)

        feedback = ""
        for i in range(1, self.max_iterations + 1):
            step("refine", f"Refiner agent is rewriting the prompt (iteration {i})...")
            ref = self.refine(prompt, result.analysis_before, feedback, technique)
            improved = ref.get("improved_prompt", "").strip() or prompt
            step("run_improved", f"Running the improved prompt (iteration {i})...")
            output = self.run(improved)
            step("evaluate", f"Evaluator agent is judging both answers (iteration {i})...")
            ev = self.evaluate(prompt, result.original_output, output)
            q = _mean(ev["improved"], RUBRIC)
            result.history.append({"iteration": i, "improved_prompt": improved, "quality": q,
                                   "feedback": ev.get("feedback", "")})
            # keep the best attempt
            if not result.evaluation or q >= _mean(result.evaluation.get("improved", {}), RUBRIC):
                result.improved_prompt, result.improved_output, result.evaluation = improved, output, ev
                result.changes = ref.get("changes", [])
                result.techniques_used = ref.get("techniques_used", [])
            result.iterations = i
            if q >= self.threshold:
                break
            feedback = ev.get("feedback", "")

        step("analyze_after", "Analyzer agent is scoring the improved prompt...")
        result.analysis_after = self.analyze(result.improved_prompt)
        step("done", "Done")
        return result
