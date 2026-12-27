# 19: A site and README anyone can follow

**What to build:** Rewrite the demo site and the README so that someone with a minute and no ML background understands what casewise does. The technical detail moves to `docs/`. Nothing about triage or the recorded results changes.

**Blocked by:** none

**Status:** ready-for-human

## Acceptance

- [x] The site opens on a home page: what casewise does, two example tickets, how it works, results in counts
- [x] The menu reads Home, Try it, How well it works, What it learned, Look inside. `/evaluation`, `/insights`, `/replay` and `/triage` still work
- [x] The README is short and in plain words, with the held-out disclosure and the main limitations
- [x] The full tables, disclosures, diagram, data description, commands and AI section are in `docs/evaluation.md`, `docs/how-it-works.md` and `docs/development.md`. The ADR index is in `docs/adr/README.md`
- [x] `casewise readme` fills the numbers in all of these, and `--check` fails in CI when one is out of date
- [ ] The author has checked the lines written in the first person
- [ ] After merging, the Streamlit app is rebooted

## Comments

**2026-12-27, grilling decisions**

1. **Main reader:** a hiring manager with about a minute and no ML background. Engineers get to the detail through links.
2. **Only the explanation changes.** No feature, result or existing ADR is touched, and `GLOSSARY.md` stays as it is.
3. **Issue 14's decision 1 ("nothing moves out of the README") is reversed.** Detail moves to `docs/`.
4. **Stay on Streamlit.** One site, same address.
5. **Counts before percentages.** The counts are generated, like the tables.
6. **Everyday words on the home page and in the README.** The detail pages keep the technical terms and explain them.
7. **First person for the author's choices,** using only reasons already on record.
8. **Style:** Wikipedia's "Signs of AI writing" was the checklist. The README still says how AI was used.
9. **A Claude evaluation is separate work** (issue 20).

**Corrections made along the way**

- The site's caption said the ablation and comparison tables were recorded before the gaps were closed. They have matched the headline since issue 17, so the caption is gone.
- The README said the grounding check catches no unsafe reply on this test set. Since issue 17 it catches one, `gen-311` (ADR 9). `docs/evaluation.md` says so.
