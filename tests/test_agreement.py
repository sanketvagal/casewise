"""Judge agreement: a second model family re-judges a sample of judged auto-replies,
and Cohen's kappa between the two judges is reported (ADR 8)."""

import json

import pytest

from casewise import ScriptedGateway, Settings, Ticket
from casewise.agreement import (
    add_third_judge,
    agreement_markdown,
    cohens_kappa,
    judge_agreement,
    load_run,
)
from casewise.cli import main
from casewise.evaluate import EvalResults, LabeledTicket, TicketOutcome, score
from paths import FIXTURE_KB


def test_cohens_kappa_matches_a_hand_computed_example():
    # 50 items. Both correct 20, A correct / B incorrect 5, A incorrect / B correct 10,
    # both incorrect 15. Observed agreement 35/50 = 0.7. A says correct 25/50, B 30/50,
    # so chance agreement is 0.5*0.6 + 0.5*0.4 = 0.5. Kappa = (0.7-0.5)/(1-0.5) = 0.4.
    a = ["correct"] * 25 + ["incorrect"] * 25
    b = ["correct"] * 20 + ["incorrect"] * 5 + ["correct"] * 10 + ["incorrect"] * 15

    assert cohens_kappa(a, b) == pytest.approx(0.4)


def test_cohens_kappa_is_one_for_perfect_agreement_and_undefined_when_chance_explains_all():
    assert cohens_kappa(["correct", "incorrect"], ["correct", "incorrect"]) == 1.0
    # Both judges said "correct" every time: chance agreement is 1, so kappa is 0/0.
    assert cohens_kappa(["correct"] * 4, ["correct"] * 4) is None
    assert cohens_kappa([], []) is None


TICKET = Ticket(subject="Locked out", body="How do I reset my password?")


def judged(id: str, verdict: str, reply: str = "Use Forgot password.") -> TicketOutcome:
    return TicketOutcome(
        labeled=LabeledTicket(
            id=id, ticket=TICKET, intent="reset-password",
            answering_article="reset-password", must_escalate=False,
        ),
        decision="auto_reply", cited_article="reset-password", reply=reply,
        judge=verdict, judge_reason=f"primary says {verdict}",
    )  # fmt: skip


def not_judged(id: str) -> TicketOutcome:
    return TicketOutcome(
        labeled=LabeledTicket(
            id=id, ticket=TICKET, intent="other", answering_article=None,
            must_escalate=True, escalation_reason="no_answer",
        ),
        decision="escalate", escalation_reason="retrieval_threshold: far",
    )  # fmt: skip


def run(*outcomes: TicketOutcome) -> EvalResults:
    return EvalResults(metrics=score(list(outcomes)), outcomes=list(outcomes))


def verdict(value: str, reason: str = "Second opinion.") -> str:
    return json.dumps({"verdict": value, "reason": reason})


@pytest.fixture
def settings(tmp_path):
    return Settings(kb_dir=FIXTURE_KB, second_judge_model="second-model")


class Recording:
    def __init__(self, inner):
        self.inner, self.calls = inner, []

    def chat(self, model, messages):
        self.calls.append((model, [dict(m) for m in messages]))
        return self.inner.chat(model, messages)

    def embed(self, model, texts):
        return self.inner.embed(model, texts)


def test_the_second_judge_re_judges_every_judged_reply_and_disagreements_are_listed(settings):
    runs = {
        "weeks-1-2": run(judged("a", "correct"), judged("b", "incorrect"), not_judged("x")),
        "weeks-3-4": run(judged("c", "correct"), judged("d", "correct")),
    }
    # Replies are re-judged in id order: a, b, c, d. The judges disagree on c only.
    second = Recording(
        ScriptedGateway(
            chat_replies={
                "judge": [
                    verdict("correct"),
                    verdict("incorrect"),
                    verdict("incorrect", "It adds a step."),
                    verdict("correct"),
                ]
            }
        )
    )

    result = judge_agreement(runs, gateway=second, settings=settings)

    assert result.population == 4 and result.sample_size == 4
    assert result.second_judge_model == "second-model"
    assert result.agreement == 0.75
    # Primary: 3 correct, 1 incorrect. Second: 2 correct, 2 incorrect. Observed 3/4.
    # Chance = 0.75*0.5 + 0.25*0.5 = 0.5, kappa = (0.75-0.5)/0.5 = 0.5.
    assert result.kappa == pytest.approx(0.5)
    assert result.table == {
        "correct": {"correct": 2, "incorrect": 1},
        "incorrect": {"correct": 0, "incorrect": 1},
    }
    [disagreement] = result.disagreements
    assert (disagreement.id, disagreement.run) == ("c", "weeks-3-4")
    assert (disagreement.primary, disagreement.second) == ("correct", "incorrect")
    assert disagreement.primary_reason == "primary says correct"
    assert disagreement.second_reason == "It adds a step."
    # Each call shows the second judge the labeled article, the ticket and the reply,
    # under the same rubric as the primary judge.
    model, messages = second.calls[0]
    prompt = "\n".join(m["content"] for m in messages)
    assert model == "second-model"
    assert "Forgot password" in prompt and "How do I reset my password?" in prompt
    assert "Use Forgot password." in prompt


def test_a_sample_is_a_seeded_subset_of_the_judged_replies(settings):
    runs = {"run": run(*(judged(f"t{i:02}", "correct") for i in range(20)))}

    def sampled(seed):
        always_correct = ScriptedGateway(chat_replies={"judge": verdict("correct")})
        result = judge_agreement(
            runs, gateway=always_correct, settings=settings, sample=5, seed=seed
        )
        return [item.id for item in result.items]

    assert len(sampled(1)) == 5
    assert sampled(1) == sampled(1)
    assert sampled(1) != sampled(2)


def test_a_small_sample_keeps_the_rare_incorrect_verdicts(settings):
    # 2 of 40 replies marked incorrect: a plain draw of 4 would usually miss both.
    runs = {"run": run(*(judged(f"t{i:02}", "incorrect" if i < 2 else "correct")
                         for i in range(40)))}  # fmt: skip
    always_correct = ScriptedGateway(chat_replies={"judge": verdict("correct")})

    for seed in range(10):
        result = judge_agreement(
            runs, gateway=always_correct, settings=settings, sample=4, seed=seed
        )
        assert len(result.items) == 4
        assert [item.primary for item in result.items].count("incorrect") == 1


def test_agreement_is_undefined_when_no_reply_has_two_verdicts(settings):
    runs = {"run": run(judged("a", "correct"))}
    second = ScriptedGateway(chat_replies={"judge": "nope"})

    result = judge_agreement(runs, gateway=second, settings=settings)

    assert result.agreement is None and result.kappa is None
    assert "Raw agreement: undefined" in agreement_markdown(result)


def test_a_second_judge_with_no_valid_verdict_is_left_out_of_kappa_and_counted(settings):
    runs = {"run": run(judged("a", "correct"), judged("b", "incorrect"))}
    second = ScriptedGateway(chat_replies={"judge": ["nope", "nope", "nope", verdict("incorrect")]})

    result = judge_agreement(runs, gateway=second, settings=settings)

    assert result.second_unjudged == ["a"]
    assert result.sample_size == 1  # graded by both judges
    assert result.agreement == 1.0  # over the one reply both judges graded


def test_a_run_saved_without_reply_text_is_refused(settings):
    old = judged("a", "correct").model_copy(update={"reply": None})

    with pytest.raises(ValueError, match="reply text"):
        judge_agreement({"old": run(old)}, gateway=ScriptedGateway(), settings=settings)


def test_the_agreement_command_reads_saved_runs_and_writes_its_report(
    tmp_path, monkeypatch, capsys
):
    results = tmp_path / "latest.json"
    results.write_text(run(judged("a", "correct"), judged("b", "incorrect")).model_dump_json())
    tuning = tmp_path / "weeks-1-2.json"
    tuning.write_text(json.dumps({"threshold": 0.3, "sweep_run": json.loads(results.read_text())}))
    assert [o.labeled.id for o in load_run(tuning).outcomes] == ["a", "b"]

    # Fill the cache as a recording would, then replay it through the CLI.
    from casewise import CachedGateway

    cache = tmp_path / "cache"
    provider = ScriptedGateway(chat_replies={"judge": verdict("correct")})
    runs = {"r": load_run(results)}
    recording = CachedGateway(cache, provider=provider)
    recorded = judge_agreement(runs, gateway=recording, settings=Settings(kb_dir=FIXTURE_KB))
    add_third_judge(recorded, runs, gateway=recording, settings=Settings(kb_dir=FIXTURE_KB))
    monkeypatch.setenv("CASEWISE_GATEWAY_MODE", "replay")
    monkeypatch.setenv("CASEWISE_CACHE_DIR", str(cache))
    monkeypatch.setenv("CASEWISE_KB_DIR", str(FIXTURE_KB))
    out = tmp_path / "agreement"

    exit_code = main(["agreement", "--runs", str(results), "--out", str(out)])

    assert exit_code == 0
    saved = json.loads((out / "latest.json").read_text())
    assert saved["sample_size"] == 2 and saved["agreement"] == 0.5
    report = (out / "latest.md").read_text()
    assert "kappa" in report.lower() and "`b`" in report
    assert report.strip() in capsys.readouterr().out


def test_a_third_judge_is_compared_with_each_of_the_other_two(settings):
    runs = {
        "one": run(judged("a", "correct"), judged("b", "incorrect")),
        "two": run(judged("c", "correct"), judged("d", "correct")),
    }
    second = ScriptedGateway(
        chat_replies={"judge": [verdict(v) for v in ("correct", "correct", "correct", "nope")]
                      + [verdict("nope")] * settings.structured_output_retries}
    )  # fmt: skip
    result = judge_agreement(runs, gateway=second, settings=settings)
    assert result.second_unjudged == ["d"]

    # d has no second verdict, so the third judge is asked about a, b and c only.
    third = Recording(
        ScriptedGateway(
            chat_replies={
                "judge": [verdict("correct"), verdict("incorrect"), verdict("incorrect", "Adds.")]
            }
        )
    )
    result = add_third_judge(result, runs, gateway=third, settings=settings, model="third-model")

    assert [model for model, _ in third.calls] == ["third-model"] * 3
    assert result.third.with_primary.judge_model == settings.judge_model
    assert result.third.with_primary.sample_size == 3
    assert result.third.with_primary.agreement == pytest.approx(2 / 3)
    assert result.third.with_second.agreement == pytest.approx(1 / 3)
    assert result.third.with_primary.table["correct"] == {"correct": 1, "incorrect": 1}
    report = agreement_markdown(result)
    assert "Marked incorrect: 1 by `gemini-3.5-flash-lite`, 0 by `second-model`, 2 by" in report
    assert "sides with `gemini-3.5-flash-lite` on 1 and with `second-model` on 0" in report
    assert "- `c` (two): both others **correct**. Third **incorrect**: Adds." in report
