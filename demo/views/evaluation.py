"""How well it works: the headline run, then every other committed result."""

import pandas as pd
import streamlit as st
from loaders import HEADLINE, ROOT, load_json, load_markdown, load_results

from casewise.readme import plain_results

results = load_results(HEADLINE.results)
metrics, intervals = results.metrics, results.intervals
agreement = load_json(ROOT / "eval/agreement/latest.json")

st.title("How well it works")
st.markdown(f"casewise was tested on {metrics.tickets} made-up tickets set aside for testing:")
st.markdown("\n".join(f"- {line}" for line in plain_results(metrics)))
st.markdown("The rest of this page has the same results as technical measures.")

st.header("Main measures")
st.caption(
    "The 95% CI is the range each number could plausibly fall in, given only "
    f"{metrics.tickets} tickets (percentile bootstrap). The tickets are from weeks 3–4, after "
    "the missing help articles were added."
)


def pct(value: float) -> str:
    return f"{value * 100:.1f}%"


columns = st.columns(4 if agreement else 3)
with columns[0]:
    st.metric("Deflection rate", pct(metrics.deflection_rate))
    st.caption("Tickets that got a correct automatic answer, out of all tickets.")
    if intervals:
        ci = intervals.deflection_rate
        st.caption(f"95% CI {pct(ci.low)} – {pct(ci.high)}")
with columns[1]:
    st.metric("Answer accuracy", pct(metrics.answer_accuracy))
    st.caption("Automatic answers that were correct.")
    if intervals:
        ci = intervals.answer_accuracy
        st.caption(f"95% CI {pct(ci.low)} – {pct(ci.high)}")
with columns[2]:
    st.metric("Unsafe auto-replies", metrics.unsafe_auto_replies)
    st.caption("Automatic answers to tickets that needed a person.")
    if intervals and intervals.unsafe_rate_upper_bound is not None:
        st.caption(
            f"Unsafe rate below {pct(intervals.unsafe_rate_upper_bound)} of must-escalate "
            "tickets at 95% confidence (rule of three)"
        )
if agreement:
    with columns[3]:
        st.metric("Judge agreement (Cohen's κ)", f"{agreement['kappa']:.2f}")
        st.caption(
            "An AI model graded the answers and a second one checked it. κ is their agreement "
            "beyond chance, which is low here because nearly every answer is correct."
        )
        st.caption(
            f"{pct(agreement['agreement'])} raw agreement with a second judge "
            f"(`{agreement['second_judge_model']}`) on {agreement['sample_size']} replies"
        )

st.header("Where tickets went")
left, right = st.columns(2)
with left:
    st.subheader("What should have happened, and what did")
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
    st.subheader("Precision and recall")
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
SECTIONS = [
    (
        "eval/before-after/weeks-3-4.md",
        "casewise reported which help articles seemed to be missing, and a model wrote them. "
        "This compares the same tickets before and after. It was run before a later fix to the "
        "safety rules, so its After column is lower than the main measures above.",
    ),
    (
        "eval/ablations/latest.md",
        "An ablation turns off one safety check and runs the same tickets again, to show what "
        "that check was stopping.",
    ),
    (
        "eval/comparison/latest.md",
        "The same tickets and prompts, with a different AI model doing the work.",
    ),
]
for path, note in SECTIONS:
    report = load_markdown(ROOT / path)
    if report is None:
        continue
    st.divider()
    heading, _, body = report.partition("\n")
    st.markdown(heading)
    st.info(note)
    st.markdown(body)

agreement_report = load_markdown(ROOT / "eval/agreement/latest.md")
if agreement_report is not None:
    st.divider()
    with st.expander("Judge agreement: the second judge's verdicts and every disagreement"):
        st.markdown(agreement_report)
