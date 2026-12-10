# Batch mode: several variants, one review

Use this only when the user explicitly waives the per-variant approval gate
for a set of postings (e.g. "build these 5 postings, I'll review the PDFs").
SKILL.md's workflow steps 1 to 5 still run for each posting, and its "Rules
that don't bend" still bind.
- Skip a posting rather than build it when it hits an exclusion, the
  posting is gone, the location doesn't work, or its core requirements are
  outside the candidate's verified evidence. List the skips with a reason.
- Where a single build would have offered A/B options, take the
  recommendation and list the choice so the user can reverse it.
- Build each variant in `toApply/<Company>/`, and every one passes
  `check_variant.py` before the handoff.
- Deliver one table, one row per variant: title and tagline, bullet order,
  rewrites, posting language not adopted, gaps, and any WARN left standing.
  Rewrites shared across the batch are listed once above the table.
- The user's review of the PDFs is the approval. Fold in any corrections and
  rerun the gate. Each variant's index entry waits until the user has applied.
- Run SKILL.md step 10's form check for every built variant, and report its result
  (cover letter field, written questions, questions to answer by hand) in
  the table.
