# Decision records

One short record for each design decision: what the problem was, what was chosen and what was turned down.

<!-- casewise:adr-index -->
- [1. The model gateway is the single substitution seam](0001-model-gateway-is-the-single-substitution-seam.md)
- [2. Provider chosen by configuration; model calls cached on disk by model and prompt](0002-provider-selection-and-on-disk-call-cache.md)
- [3. Safety rules run first; the LLM can only add escalations, never remove them](0003-rules-first-llm-can-only-add-escalations.md)
- [4. Two confidence checks before an auto-reply: retrieval threshold, then grounding](0004-two-confidence-checks-retrieval-threshold-and-grounding.md)
- [5. Metric definitions: deflection counts only correct auto-replies; judge is a different family](0005-metric-definitions-and-the-judge.md)
- [6. Labels-first data generation, on a different model family, with simulated gaps](0006-labels-first-generation-cross-family-generator-simulated-gaps.md)
- [7. A time-based split, and tuning the threshold on weeks 1–2 only](0007-time-based-split-and-threshold-tuning-protocol.md)
- [8. Bootstrap intervals on the headline numbers; judge reliability measured by a third-family re-judge](0008-confidence-intervals-and-judge-reliability.md)
- [9. Ablations show every safety layer catches something; gpt-oss stays the triage model](0009-ablations-and-model-comparison.md)
- [10. The evaluation is a test: a replayed regression gate in CI, with a 2-point deflection tolerance](0010-evaluations-as-tests-and-the-regression-gate.md)
- [11. Insights: HDBSCAN over escalated tickets, one report for weeks 1–2, and a gap score kept apart](0011-insights-clustering-report-and-gap-score.md)
- [12. Closing the gaps: acting on every gap cluster, labels that follow coverage, and a paired before-and-after](0012-closing-the-gaps-and-the-before-and-after.md)
- [13. Committed trace bundles for the demo's trace replay](0013-committed-trace-bundles-for-replay.md)
- [14. The demo triages from the cache; live only with a key](0014-the-demo-triages-from-the-cache-live-only-with-a-key.md)
- [15. Safety-rule precision: `also_requires`, and no nouns that only say where data lives](0015-safety-rule-precision-also-requires-and-no-location-nouns.md)
- [16. Patient-data recall: the wrong recipient, and someone else's information](0016-patient-data-recall-wrong-recipient-and-someone-elses-information.md)
<!-- /casewise:adr-index -->
