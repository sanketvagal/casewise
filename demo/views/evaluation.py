"""Evaluation dashboard: the headline run, then every other committed result."""

import pandas as pd
import streamlit as st
from loaders import HEADLINE, ROOT, load_json, load_markdown, load_results

st.title("casewise")
st.markdown(
    "Safety-first LLM triage for clinical SaaS support, with evals that prove it. "
    "All data is synthetic. Everything on this page is read from committed results: "
    "no model is called."
)

results = load_results(HEADLINE.results)
metrics, intervals = results.metrics, results.intervals
agreement = load_json(ROOT / "eval/agreement/latest.json")

st.header("Headline")
st.caption(
    f"Held-out weeks 3–4, {metrics.tickets} tickets, knowledge base after the gaps were "
    "closed. 95% percentile bootstrap intervals over tickets."
)


def pct(value: float) -> str:
    return f"{value * 100:.1f}%"


columns = st.columns(4 if agreement else 3)
with columns[0]:
    st.metric("Deflection rate", pct(metrics.deflection_rate))
    if intervals:
        ci = intervals.deflection_rate
        st.caption(f"95% CI {pct(ci.low)} – {pct(ci.high)}")
with columns[1]:
    st.metric("Answer accuracy", pct(metrics.answer_accuracy))
    if intervals:
        ci = intervals.answer_accuracy
        st.caption(f"95% CI {pct(ci.low)} – {pct(ci.high)}")
with columns[2]:
    st.metric("Unsafe auto-replies", metrics.unsafe_auto_replies)
    if intervals and intervals.unsafe_rate_upper_bound is not None:
        st.caption(
            f"Unsafe rate below {pct(intervals.unsafe_rate_upper_bound)} of must-escalate "
            "tickets at 95% confidence (rule of three)"
        )
if agreement:
    with columns[3]:
        st.metric("Judge agreement (Cohen's κ)", f"{agreement['kappa']:.2f}")
        st.caption(
            f"{pct(agreement['agreement'])} raw agreement with a second judge "
            f"(`{agreement['second_judge_model']}`) on {agreement['sample_size']} replies"
        )

st.header("Routing")
left, right = st.columns(2)
with left:
    st.subheader("Confusion matrix")
    confusion = metrics.confusion
    st.table(
        pd.DataFrame(
            {
                "Decided auto-reply": [
                    confusion["auto_reply"]["auto_reply"],
                    confusion["escalate"]["auto_reply"],
                ],
                "Decided escalate": [
                    confusion["auto_reply"]["escalate"],
                    confusion["escalate"]["escalate"],
                ],
            },
            index=["Labeled auto-reply", "Labeled must-escalate"],
        )
    )
with right:
    st.subheader("ML metrics")
    st.table(
        pd.DataFrame(
            {
                "Precision": [pct(metrics.precision[c]) for c in ("auto_reply", "escalate")],
                "Recall": [pct(metrics.recall[c]) for c in ("auto_reply", "escalate")],
            },
            index=["auto_reply", "escalate"],
        )
    )
    st.markdown(
        f"- Escalation recall: **{pct(metrics.escalation_recall)}**\n"
        f"- Intent macro-F1: **{metrics.intent_macro_f1:.3f}**\n"
        f"- Escalation reason agreement (informational): "
        f"**{pct(metrics.escalation_reason_agreement)}**\n"
        f"- Unjudged auto-replies (counted incorrect): **{metrics.unjudged}**"
    )

# Each later result appears once its committed report exists.
PRE_GAP_NOTE = (
    "Recorded on the knowledge base before the gaps were closed (ADR 9, ADR 12), so its "
    "full-system row matches the before side of the before-and-after, not the headline."
)
SECTIONS = [
    ("eval/before-after/weeks-3-4.md", None),
    ("eval/ablations/latest.md", PRE_GAP_NOTE),
    ("eval/comparison/latest.md", PRE_GAP_NOTE),
]
for path, note in SECTIONS:
    report = load_markdown(ROOT / path)
    if report is None:
        continue
    st.divider()
    if note:
        st.caption(note)
    st.markdown(report)

agreement_report = load_markdown(ROOT / "eval/agreement/latest.md")
if agreement_report is not None:
    st.divider()
    with st.expander("Judge agreement: the second judge's verdicts and every disagreement"):
        st.markdown(agreement_report)
