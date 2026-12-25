# 🧭 PromptCoach

**An Agentic AI Assistant for Automatic Prompt Analysis, Refinement, and Evaluation**

SE421 Prompt Engineering – Final Project · Üsküdar University · Fall 2026–2027
Author: Mirza Kaan Şen (230201061)

PromptCoach takes a weak prompt (e.g. *"Tell me about stress management."*), diagnoses it with the
**Five-Step Framework** (Task, Role, Format, Context, Refinement), rewrites it, runs both versions and
lets an impartial judge agent compare the answers. If the result is not good enough, it loops back and
refines again.

```
User prompt ─► 🔍 Analyzer ─► ✍️ Refiner ─► run prompt ─► ⚖️ Evaluator ─► result
                                 ▲                              │
                                 └──── feedback (score < 4.0) ──┘   (max 3 iterations)
```

| Agent | Job | Output |
|---|---|---|
| Analyzer | Scores the prompt 1–5 on the five framework steps, lists issues | JSON scores + issues |
| Refiner | Rewrites the prompt (role, task, format, context, few-shot / CoT / constraints) | Improved prompt + explanation |
| Evaluator | Blind LLM-as-a-judge: compares original vs improved output on 5 criteria (A/B order randomised) | Scores, winner, feedback |

## Quick start

```bash
git clone https://github.com/<your-username>/promptcoach.git
cd promptcoach
pip install -r requirements.txt
cp .env.example .env        # put your free Gemini key in .env  (https://aistudio.google.com/apikey)
streamlit run app.py
```

## Reproduce the experiments

```bash
python experiments/run_experiment.py     # 30 weak prompts, full agentic loop
python experiments/run_techniques.py     # zero-shot vs few-shot vs chain-of-thought (6 prompts)
python experiments/analyze_results.py    # summary.json + charts in experiments/results/
```

## Results (30 weak prompts, Gemini 3.5 Flash-Lite)

| Metric | Original | Improved |
|---|---|---|
| Five-Step Framework score (1–5) | 1.03 | **4.56** |
| Answer quality by blind judge (1–5) | **4.87** | 4.67 |
| Judge preferred | **70%** | 20% (10% ties) |

The agents reliably fix the prompt structure, but for a strong current model this did not make answers to
general questions better: when a one-line prompt contains no real context, the Refiner has to invent an audience
or a length limit, which narrows the answer. For concrete tasks (e.g. *"Find insights in customer reviews."*) the
feedback loop helped (2.0 → 4.8). Technique comparison (6 prompts): zero-shot 4.87, chain-of-thought 4.87
(most wins, 33%), few-shot 4.27. See `experiments/results/` for raw data and charts.

![Framework scores](experiments/results/fig_framework.png)
![Answer quality](experiments/results/fig_quality.png)

## Windows shortcuts
- `start_app.bat` – start the web app
- `run_all.bat` – run both experiments and the analysis

## Project structure

```
app.py                      Streamlit web interface
promptcoach/llm.py          Gemini API wrapper (JSON mode, rate-limit retry)
promptcoach/agents.py       Analyzer, Refiner, Evaluator agents and the feedback loop
experiments/test_prompts.json   30 weak prompts (education, psychology, data analysis)
experiments/*.py            Experiment and analysis scripts
experiments/results/        Raw results (JSONL), summary and figures
```

## Tech stack
Python 3.10+, Google Gemini API (`gemini-3.5-flash-lite`), Streamlit, pandas, matplotlib.
