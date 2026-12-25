"""PromptCoach – Streamlit web interface.

Run:  streamlit run app.py
"""
import os

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from promptcoach import LLM, PromptCoach, DIMENSIONS, RUBRIC

load_dotenv()
st.set_page_config(page_title="PromptCoach", page_icon="🧭", layout="wide")

# ------------------------------------------------------------------ sidebar
with st.sidebar:
    st.title("🧭 PromptCoach")
    st.caption("Agentic prompt analysis, refinement and evaluation")
    api_key = st.text_input("Gemini API key", value=os.getenv("GEMINI_API_KEY", ""), type="password",
                            help="Free key: https://aistudio.google.com/apikey")
    model = st.selectbox("Model", ["gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-2.5-flash"])
    technique = st.selectbox("Technique", ["auto", "zero-shot", "few-shot", "chain-of-thought"],
                             help="'auto' lets the Analyzer agent choose")
    threshold = st.slider("Quality threshold (stop when reached)", 3.0, 5.0, 4.0, 0.1)
    max_iter = st.slider("Max refinement iterations", 1, 3, 3)
    st.divider()
    st.markdown("**Agents**\n1. 🔍 Analyzer – scores the 5 framework steps\n"
                "2. ✍️ Refiner – rewrites the prompt\n3. ⚖️ Evaluator – blind LLM-as-a-judge\n\n"
                "Loop: if quality < threshold → refine again")

st.header("Improve your prompt with the Five-Step Framework")
examples = ["Tell me about stress management.", "Explain machine learning.",
            "Write something about social media.", "Analyze this sales data: Jan 120, Feb 95, Mar 160."]
col_a, col_b = st.columns([4, 1])
with col_b:
    ex = st.selectbox("Example", ["—"] + examples, label_visibility="collapsed")
with col_a:
    prompt = st.text_area("Your prompt", value="" if ex == "—" else ex, height=90,
                          placeholder="Type a prompt, e.g. 'Tell me about stress management.'")

if st.button("Improve ▶", type="primary", disabled=not (prompt.strip() and api_key)):
    coach = PromptCoach(LLM(api_key=api_key, model=model, min_interval=1.0), threshold=threshold,
                        max_iterations=max_iter)
    with st.status("Agents are working...", expanded=True) as status:
        res = coach.coach(prompt.strip(), technique=None if technique == "auto" else technique,
                          on_step=lambda _k, msg: st.write(msg))
        status.update(label=f"Done – {res.iterations} iteration(s), {coach.llm.calls} API calls",
                      state="complete", expanded=False)
    st.session_state["res"] = res

# ---- demo mode: browse saved experiment results without calling the API
RESULTS = os.path.join(os.path.dirname(__file__), "experiments", "results", "main_results.jsonl")
if os.path.exists(RESULTS):
    import json
    from promptcoach import CoachResult
    with st.sidebar:
        st.divider()
        _raw = open(RESULTS, "rb").read()
        try:
            _txt = _raw.decode("utf-8")
        except UnicodeDecodeError:
            _txt = _raw.decode("cp1252", errors="replace")
        rows = [json.loads(l) for l in _txt.splitlines() if l.strip()]
        pick = st.selectbox("📂 Load a saved experiment result", ["—"] + [f"#{r['id']} {r['prompt']}" for r in rows])
        if pick != "—" and st.button("Show result"):
            r = rows[[f"#{x['id']} {x['prompt']}" for x in rows].index(pick)]
            fields = CoachResult.__dataclass_fields__
            st.session_state["res"] = CoachResult(**{k: v for k, v in r.items() if k in fields})
    demo_id = st.query_params.get("demo")  # e.g. http://localhost:8501/?demo=4
    if demo_id and "res" not in st.session_state:
        r = next((x for x in rows if str(x["id"]) == demo_id), None)
        if r:
            fields = CoachResult.__dataclass_fields__
            st.session_state["res"] = CoachResult(**{k: v for k, v in r.items() if k in fields})

res = st.session_state.get("res")
if not api_key and not res:
    st.info("Enter your Gemini API key in the sidebar to start.")
if res:
    st.markdown(f"**Original prompt:** `{res.original_prompt}`")
    # ---- headline metrics
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Framework score", f"{res.framework_after:.1f} / 5", f"{res.framework_after - res.framework_before:+.1f}")
    m2.metric("Output quality (judge)", f"{res.quality_after:.1f} / 5", f"{res.quality_after - res.quality_before:+.1f}")
    m3.metric("Iterations", res.iterations)
    m4.metric("Judge winner", res.evaluation.get("winner", "-").title())

    # ---- diagnosis
    st.subheader("🔍 Framework diagnosis")
    left, right = st.columns([3, 2])
    with left:
        df = pd.DataFrame({"Before": [res.analysis_before["scores"].get(d, 0) for d in DIMENSIONS],
                           "After": [res.analysis_after.get("scores", {}).get(d, 0) for d in DIMENSIONS]},
                          index=[f"{i+1}. {d.title()}" for i, d in enumerate(DIMENSIONS)])
        st.bar_chart(df, height=260, stack=False)
    with right:
        st.markdown("**Issues found in your prompt**")
        for i in res.analysis_before.get("issues", []):
            st.markdown(f"- {i}")

    # ---- improved prompt
    st.subheader("✍️ Improved prompt")
    st.code(res.improved_prompt, language=None, wrap_lines=True)
    with st.expander("What was changed and why"):
        for c in res.changes:
            st.markdown(f"- {c}")
        if res.techniques_used:
            st.markdown("**Techniques:** " + ", ".join(res.techniques_used))
    if len(res.history) > 1:
        with st.expander("Refinement loop history"):
            st.dataframe(pd.DataFrame(res.history)[["iteration", "quality", "feedback"]], hide_index=True)

    # ---- outputs
    st.subheader("⚖️ Output comparison")
    o1, o2 = st.columns(2)
    with o1:
        st.markdown(f"**Original output** – quality {res.quality_before:.1f}/5")
        with st.container(height=420, border=True):
            st.markdown(res.original_output)
    with o2:
        st.markdown(f"**Improved output** – quality {res.quality_after:.1f}/5")
        with st.container(height=420, border=True):
            st.markdown(res.improved_output)
    rub = pd.DataFrame({"Original": [res.evaluation["original"].get(k, 0) for k in RUBRIC],
                        "Improved": [res.evaluation["improved"].get(k, 0) for k in RUBRIC]},
                       index=[k.replace("_", " ").title() for k in RUBRIC])
    st.dataframe(rub.T, use_container_width=True)
    st.caption("Judge feedback: " + res.evaluation.get("feedback", ""))
