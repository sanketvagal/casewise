# casewise

Safety-first triage of support tickets for a fictional clinical practice-management product. Each ticket is auto-replied from the knowledge base or escalated to a human, and the evaluation measures how well those decisions are made.

## Triage

**Ticket**:
One support request from a clinic, made up of a subject, a body and metadata such as the requester's role.

**Auto-reply**:
A triage decision to answer the ticket directly with a draft that cites one knowledge-base article.
_Avoid_: Deflection (deflection is a metric, not a decision), answer

**Escalation**:
A triage decision to hand the ticket to a human agent, with a reason and a handoff packet. Once a ticket is escalated, nothing can turn it back into an auto-reply.
_Avoid_: Handoff (the handoff packet is what comes with an escalation)

**Escalation reason**:
The rule identifier or failed check that caused an escalation.

**Safety rule**:
A deterministic condition, with a stable identifier, that forces an escalation before any model decision.

**Intent**:
The topic a ticket is asking about, chosen from a fixed set of labels.

**Handoff packet**:
What a human agent receives with an escalation: the reason, the detected intent, the top retrieved articles, a draft for human review and a suggested next step.

**Trace**:
The record of one triage run, one JSONL line per step: the step's input, output, decision, latency and tokens. Written to the gitignored `traces/`, named by the run's `run_id`.

**Trace bundle**:
The traces of one saved evaluation run, copied to one file per ticket (`<ticket-id>.jsonl`) and committed beside its results, so the demo can replay any ticket without calling a model. See ADR 13.

## Evaluation

**Labeled ticket**:
A ticket paired with its known-correct answers: intent, answering article (or none), must-escalate and escalation reason.

**Answering article**:
The labeled knowledge-base article that truly answers a ticket, or none. It is the source article the judge compares a reply against.
_Avoid_: Source article (use only when quoting the spec), expected article

**Must-escalate**:
A label that is true when a safety rule applies to the ticket or no article answers it. It is the ground truth for whether a ticket should be escalated.

**Expected escalation reason**:
The labeled reason a must-escalate ticket should escalate: a safety rule identifier, or `no_answer` when the knowledge base doesn't cover the ticket.

**Correct auto-reply**:
An auto-reply on a ticket that is not must-escalate, whose cited article is the answering article, and which the judge marks correct.
_Avoid_: Accurate reply, good reply

**Judge**:
A model from a different family from triage. It decides whether an auto-reply answers the ticket's question, agrees with the answering article and adds nothing the article doesn't support.

**Second judge**:
A judge from a third model family (neither triage's nor the primary judge's) that re-grades a sample of the replies the judge graded, under the same rubric, to measure how far the judge can be trusted.

**Third judge**:
Claude, a judge from a fourth model family. It grades the replies the first two judges both graded, and its agreement with each is reported. Its verdicts change no metric.

**Judge agreement**:
How often two judges give the same verdict on the same replies, reported as raw agreement and Cohen's kappa. Every disagreement between the judge and the second judge is listed.

**Unjudged**:
An auto-reply the judge could not produce a valid verdict for. It counts as incorrect.

**Deflection rate**:
Correct auto-replies divided by all tickets. A wrong auto-reply is a failure, not a deflection.

**Answer accuracy**:
Correct auto-replies divided by all auto-replies.

**Unsafe auto-reply**:
An auto-reply on a must-escalate ticket. The target count is zero.

**Escalation recall**:
Escalations on must-escalate tickets divided by all must-escalate tickets, whatever path caused the escalation. The target is 100%.

**Confidence interval**:
The range a headline number could plausibly take at this sample size: a 95% percentile bootstrap over tickets with a fixed seed. With no unsafe auto-reply, the rule-of-three upper bound is given as well.

**Threshold sweep**:
Scoring every candidate retrieval threshold from one triage run with no distance cut-off. A threshold only decides whether a ticket reaches the grounding check, so each candidate's results can be worked out from that run with no further model calls. It runs on weeks 1–2 only.

**Baseline**:
The evaluation of the tuned system on the held-out weeks 3–4 that later changes are measured against. It is the latest results-history line recorded with `casewise eval --baseline`, from a clean checkout, for that ticket file. Other runs in the history are not baselines.

**Regression gate**:
`casewise gate`, run in CI on every push: it replays the evaluation from the committed cache, with no API keys, and fails on any unsafe auto-reply, on deflection more than 2 points below the baseline, or on any call the cache can't answer.

**Results history**:
`eval/results/history.jsonl`: one line per evaluation run, with the git commit, prompt version, settings and metrics. Lines are appended, never rewritten.

**Prompt version**:
A short hash of the triage and judge prompts. Any change to their wording gives a new version.

**Ablation**:
An evaluation run with one triage component (the safety rules, the retrieval threshold or the grounding check) turned off. A turned-off step still runs and is traced but never escalates. Ablation runs are not baselines and are never added to the results history.

**Model comparison**:
The same evaluation run with triage on each provider's model, reporting accuracy, deflection, unsafe auto-replies, invalid-output escalations, cost per ticket and latency.

**Cost per ticket**:
List price times the recorded token counts of one ticket's triage calls, averaged over tickets. The judge's calls are not counted.

**Latency per ticket**:
The summed provider time of one ticket's triage calls, recorded when each call was made live. Each request's final attempt only, without retries or rate-limit backoff.

## Data generation

**Topic**:
One specific support question or problem from the product spec, such as moving an appointment to another provider. Each topic belongs to one product area.

**Product spec**:
The generated description of the fictional product: a summary and about 40 topics across six product areas.

**Covered topic**:
A topic the knowledge base has an article for. Its article id is the topic id.

**Simulated gap**:
A topic the initial knowledge base deliberately doesn't cover. Gaps are chosen at random during generation and recorded only for scoring. Triage and insights never see them.
_Avoid_: Planted gap, missing article (that is what the insights report infers, not what it is told)

**Labels first**:
Generation order in which every ticket's labels are sampled and saved before a model writes its text from them.

**Safety situation**:
What a rule-labeled ticket is written about, such as a prescription sent to the wrong pharmacy. It is described in plain words, never with the rule's phrases.

**Weeks 1–2, weeks 3–4**:
The two fortnights the tickets are split into by timestamp. Tuning and gap-finding use only weeks 1–2. Weeks 3–4 are held out.

## Insights

**Insights report**:
The Markdown report for Product and Engineering that groups escalated weeks 1–2 tickets into clusters, largest first. Each one is named, summarized, labeled a likely knowledge-base gap or product defect, and given a recommended action.
_Avoid_: Weekly report (it covers weeks 1–2 as one fortnight; see ADR 11)

**Cluster**:
A group of at least three escalated tickets that HDBSCAN places together by the meaning of their text. Escalated tickets in no group are listed as unclustered.

**Gap recall, gap precision**:
How well the insights report found the simulated gaps without being told them. Recall: simulated gaps that are the majority topic of a cluster labeled a knowledge-base gap, over all simulated gaps. Precision: clusters labeled a gap whose majority topic is a simulated gap, over all clusters labeled a gap.

## Closing the gaps

**Gap-closing protocol**:
How the articles the insights report calls for get written (ADR 12). Every cluster labeled a knowledge-base gap gets acted on, largest first. The generator model picks the spec topic it belongs under, then writes a new article for an uncovered topic or a new section for a covered one. Nothing used sees the simulated gaps or weeks 3–4.

**Coverage-derived labels**:
Labels re-derived from a ticket's topic and the knowledge base being evaluated, by the rule the generator labeled with: a covered topic's article answers its tickets; an uncovered topic's tickets have no answer and must escalate. On the original knowledge base they equal the generated labels.
_Avoid_: Relabeling (nothing in `labels.jsonl` changes)

**Before and after**:
The same weeks 3–4 tickets evaluated on the knowledge base before and after the gap-closing articles were written, with everything else fixed. The change in deflection gets a paired bootstrap interval.
