<!--
WORKED EXAMPLE. Your own index lives in ~/.config/resume-tailor/recent-applications.md
(created empty by scripts/init_profile.py); add an entry each time you apply.
-->

# Recent applications: prior materials to reuse

An index of applications already built, so a new req can start from the
closest sibling instead of from the base alone. Each entry points to the
tracker row (if you use Notion/Airtable/etc.) and the local folder under
`~/Documents/resumes/` (the files actually sent). Unapplied variants sit in
`toApply/<Company>/`, and move up to `<Company>/` once applied.

**The files are the source of truth, not this index.** Variants get revised
after this was written. Open the `.tex` before reusing a line. The evidence
bank still sets the ceiling on every claim. A sent variant is proof that
wording was approved for *that* posting, not that it's true at a looser
reading. Check any reused line against the current evidence bank;
`check_variant.py` fails retired forms listed in `do_not_write` in your config.

**To find a sibling, read the two tables below and then only that
company's entry (grep its heading); don't read the whole file.**

**When to use this:**
- Step 3 of `resume-tailor` ("read prior variants"): pick siblings from the
  role-type table below instead of scanning every folder.
- Before conceding a gap: see whether the same gap already came up and how
  the user decided to handle it.

**Entry template.** Keep an entry to about six short lines:

    ### <Company>: <posting title> (<domain>; <anything unusual about location>)
    - **Folder / status:** `<Company>/`; tracker <URL> (<status>); letter or none
    - **Title note:** only when choosing between titles or parts, and why
    - **Thesis:** one sentence, plus any summary change
    - **Order and rewrites:** bullet order; rewrites (reused or new); skills-row moves
    - **Not adopted:** JD language left out because it would overclaim
    - **Gaps:** coverage gaps, and any gap decision made

Bullet abbreviations used in "Order" (customize to match your base resume's
bold bullet prefixes):
`Stream` (Event Streaming), `API` (API Performance),
`DB` (Database Scaling), `Rel` (Reliability),
`Plat` (Platform Migration), `Ment` (Mentorship).

## Find the closest sibling by role type

| Role type | Closest prior applications |
|---|---|
| Senior backend, product teams | *(Add companies as you apply, e.g. Acme Corp, ExampleApp)* |
| Data / pipelines | *(Add companies as you apply)* |
| Mid-level (SWE II/III, no "Senior" in the title) | *(Add companies as you apply)* |
| Platform / infrastructure / DevOps | *(Add companies as you apply)* |
| SRE / reliability | *(Add companies as you apply)* |
| Regulated data (healthcare, fintech) | *(Add companies as you apply)* |

## Title and sub-heading choices already made

| Company | `\sectionhead` title | Sub-heading |
|---|---|---|
| ExampleCorp | Senior Backend Software Engineer | Backend (Go · Python · PostgreSQL) \| Distributed Systems & Event Streaming \| Reliability & Scale |

---

## Application entries (newest first)

### ExampleCorp: Senior Backend Software Engineer (Payments infrastructure; Remote)
- **Folder / status:** `ExampleCorp/`; applied
- **Thesis:** Lead with event-streaming scale and the zero-downtime migration, then compliance from the banking and healthcare roles.
- **Order and rewrites:** Stream, DB, Rel, API, Plat, Ment; kept base bullets intact.
- **Not adopted:** "Owned the payments platform" (kept scope to the services the candidate built).
- **Gaps:** Scala (listed Go and Java; recorded `# gap: Scala`).
