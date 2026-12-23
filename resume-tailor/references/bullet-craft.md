# Bullet craft: resume register, limits, and gates

Read this before rewriting any bullet. A resume line is a claim that has no
surrounding prose to qualify it. A reader has about six seconds for it, and
an interviewer will later ask the candidate to explain it for ten minutes.
Each rule below comes from one of those two readers. The rules hold in any
field: engineering, nursing, sales, finance, marketing, operations, design,
teaching or research.

"Your config" below means `config.json` in the profile folder
(`~/.config/resume-tailor/`), and "the evidence bank" means
`evidence-bank.md` there.

## Contents
- Register
- Sentence shape (enforced by the gate script)
- The verb ceiling
- Banlist
- Metrics
- Tagline parts
- The skills section
- ATS parsing
- The four gates

---

## Register

- Past tense for prior roles (and completed deliverables); ongoing work in a
  role the candidate still holds may use the present ("Manage"). No first person
  (`I`, `my`, `we`, `our`). No articles where a line reads fine without them,
  but don't drop so many that it turns into telegraphese.
- Lead with the outcome, then say how: a reader skimming the first few words
  of each bullet should meet the result, not the setup. Keep the mechanism; a
  result with no "how" is a claim nobody can check. Examples:
  - "Cut p99 latency from 850ms to 190ms by moving lane pricing into a Redis
    cache" beats "Improved API performance."
  - "Cut 30-day readmissions 14% by rebuilding the discharge checklist with the
    unit's charge nurses" beats "Improved patient outcomes."
  - "Lifted renewal rate from 81% to 90% by re-segmenting the mid-market
    territory by renewal date" beats "Drove strong renewal results."
  The opening verb still sits at or under its ceiling: "Cut readmissions 14%"
  needs the bank to say the drop came from this candidate's work. When the bank
  ties them to the work but not the result, or records no outcome, open on what
  they did. This is for bullets being written or reworded anyway; a true bullet
  that already reads well isn't rewritten just to flip it.
- Use concrete nouns. Name the system, tool, method, population or metric.
  "A Kafka shipment-tracking pipeline" or "a 32-bed med-surg unit" says something.
  "Data-integrity solutions" or "a fast-paced environment" doesn't.
- One idea per bullet. When a bullet needs "and also," make two bullets or
  cut one.
- Target length is one to two rendered lines (a three-line bullet is fine when
  it carries the resume's strongest story). `check_variant.py` WARNs on bullets
  over 60 words, single sentences over 45 words, and summaries over 75 words
  (`bullet_max_words`, `sentence_max_words` and `summary_max_words` in your config).

## Sentence shape (enforced by the gate script)

`check_variant.py` checks these rules on `\item` lines only, so it doesn't
flag `pdftitle` metadata or comment dividers.

- **No em-dash asides in bullets.** Use a comma, a colon, or a second
  sentence instead. (`---` and `—` are both caught.)
- **At most one semicolon per bullet.**
- **Keep sentences and bullets scannable.** `check_variant.py` WARNs on any
  sentence over 45 words or any bullet over 60 words (excluding the bold label)
  so multi-sentence paragraphs don't crowd the page.
- **At most one participial clause per bullet.** One ", enabling X" or
  ", reducing Y" tail is the limit. Stacked `-ing` tails are the most
  recognizable AI-generated resume pattern. (A list of functions, "sales,
  marketing, and engineering", isn't a clause, and the script knows it.)
- **Plain declarative sentences with finite verbs.** Each bullet opens with
  a past-tense verb (or a present-tense one under a current role), not a noun
  phrase or a gerund. A deliberate noun opening
  can be allowed by adding its first words to `noun_opening_allowlist` in
  your config.

## The verb ceiling

A bullet's verb may never be stronger than the ceiling in the evidence
bank. From weakest to strongest, the ladder is:

`contributed to` → `supported` → `built / implemented / delivered` → `owned`
→ `led` → `designed / created` (in technical roles, `architected`)

- **designed / created / architected** only applies to work the candidate
  personally designed from scratch, as recorded in the evidence bank. It
  never applies to a broader program, platform or campaign someone else
  designed.
- **led** only applies where the evidence bank explicitly records leadership
  of a project, workstream, account, unit or incident. Leading a piece of
  work is not managing people; "managed" needs direct reports in the bank.
- **Parenthetical attribution** keeps a strong verb honest by stating the
  ceiling beside it: `(director-led initiative)`, `(team of 4)`,
  `(cross-functional initiative)`. Avoid self-diminishing labels that put the
  candidate below the target level. It reads as candor, and it holds up in
  deep-dive interviews. Use it rather than weakening the verb, if the verb
  is true for the candidate's own slice. The gate warns when a `(…-led …)`
  parenthetical from the base disappears from a variant.
- Under keyword pressure, verbs drift upward. The posting is not permission.

## Banlist

Never use: `spearheaded`, `leveraged`, `utilized`, `responsible for`,
`orchestrated` (unless it means literal workflow orchestration), `seamless`,
`robust`, `cutting-edge`, `passionate`, `world-class`, `synergy`,
`proven track record`, `results-driven`, `dynamic`, `innovative`,
`best-in-class`, `drove impact`, `move the needle`.

This is the canonical list in the skill. `check_variant.py`'s `BANLIST`
matches it, with inflections added, so edit the two together. The script
checks the summary, tagline, and bullets, and it flags `orchestrated` as a
WARN because of literal orchestration exceptions. Terms of art pass
("leveraged buyout", "leverage ratio", "dynamic pricing", "robust standard
errors"); a banned word the user's field uses literally in other ways goes in
`banlist_allow` in the config, with the user's agreement, never to keep a
buzzword.

Don't repeat a buzzword across the tagline, the summary, and the skills
list. Each gets one appearance, or the page reads as a template with
a variable in it.

## Metrics

The resume's weight rests on its concrete numbers, and a tailoring pass must
not lose metrics from retained claims. `check_variant.py` extracts the
figures from the base `.tex` (percentages, money in any common currency,
scales like `40M+`, `850ms` or `2.3x`, counts like `4,000+`, team and unit
sizes like `8-person` or `team of 4`, durations, and years claims like
`8 years`) and fails a variant that drops or re-rounds one inside a kept
bullet or summary. Plain counts in prose (`14 services`, `6 queries`) are read
too: replacing one with a number nothing records fails, leaving one out
warns. Numbers that name something (SOC 2, Series 7, Python 3.12) are ignored. When
an entire irrelevant base bullet is intentionally cut or swapped out for a
better evidence-bank claim, omitting its figures triggers a WARN (or a clean
PASS when recorded as `# drop: <metric>` in `keywords.txt`). New figures are
checked against positive claims in `evidence-bank.md` (excluding `Do not write`
and `Open metric gaps`).

- Never re-round a figure. The resume, the cover letter, and LinkedIn all
  carry the same number.
- Never trade a number for a keyword. When a rewrite would lose a number,
  the rewrite loses.
- A relative change with no recorded baseline stays relative: "cut
  Sev-2 pages 45%" is not "45 percentage points" or "from X to Y".
- A design target is not a measured result: keep "designed for" or
  "targeting" on it until a measurement is recorded.
- A company-level figure (revenue, budget, headcount) stays in a separate
  clause or parenthetical, so it reads as scale, not as a result the
  candidate drove.
- The open-gap list in the evidence bank stays open. Don't estimate into it.

## Tagline parts

The tagline sits under `\sectionhead{<Role Title>}` and has three parts
separated by `\,$\vert$\,`:
1. **A focus part**: the candidate's core discipline and its main tools or
   specialties. Examples: `Backend (Go · Python · PostgreSQL)`,
   `Critical Care Nursing (CCRN · Epic)`, `B2B SaaS Sales (Salesforce ·
   MEDDIC)`, `FP&A (Excel · NetSuite · Adaptive)`,
   `Lifecycle Marketing (HubSpot · SQL)`.
2. **Two posting-matched parts** chosen from `tagline_parts` in your config.
   Prefer a craft part (what the candidate is good at: "Process Improvement",
   "Patient Education", "Forecasting & Variance Analysis", "Test Automation &
   Quality") over a domain part (which team or industry: "Payments",
   "Oncology"). Use at most one domain part, only when the posting is that
   team.

`init_profile.py` seeds `tagline_parts` from the base resume's tagline. Use
the listed form rather than a near-duplicate. A part in the posting's own
words is fine when it's true and fits the line: propose it in the change
set, and add it to `tagline_parts` once approved. A posting's domain that no
true part covers is a coverage gap to report, not a reason to invent a part.

## The skills section

The bundled templates name it differently (Technical Proficiencies, Skills
& Tools, Technical Skills, Clinical Skills & Certifications); use whatever
your field uses and the gate still finds it.

- Contents come only from the evidence bank's verified skills ("Skills and
  years"): the base resume's items, plus any verified skills-list-only
  entries recorded in the bank. Within that surface, re-order rows and items
  toward the posting, swap one item for another to hold the page, and
  relabel a row. A skill outside the surface goes to the user as a
  base-resume change. `check_variant.py` warns on any skills-section item
  that appears in neither the base resume nor the evidence bank (an honest
  qualifier like "(coursework)" is not counted as a skill).
- `core_skills` in your config lists the skills every variant keeps. Re-order
  and relabel around them; the gate fails a variant that cuts one. Make room by
  dropping the other skills the posting never mentions.
- Every row still has to fit its line. A row that starts wrapping costs page
  1 a line.
- Keep each row's category honest: languages, tools, methods, licenses and
  certifications each sit under a label that describes them.
- `skills_only` in your config lists skills with light or side-project
  exposure: allowed in this section (with an honest qualifier like
  "(coursework)" or "(personal projects)" where it helps) and in a Projects
  section's bullets, never in a work bullet, a years claim or the summary.

## ATS parsing

- Keywords count only if they show up in `pdftotext` output. A keyword in a
  graphic, a ligature-broken word, or a mis-ordered column does nothing.
- Use the posting's exact spelling for real keywords (`React.js` vs `React`,
  `RN` vs `Registered Nurse`, `P&L` vs `profit and loss`) when both are
  honest. Parsers are literal; spelling out an acronym once covers both.
- Keep section names standard: `Education`, `Skills` (or `Technical
  Proficiencies`), `Professional Experience`, `Certifications`. The summary
  sits under the title block, either with no heading or under a plain one
  (Summary, Profile, Executive Summary).
- Names must not hyphenate across line breaks (`Sales-force` extracts as two
  fragments). The base preamble's `\hyphenation{...}` list covers the
  current names; extend it when a variant adds one.
- Every keyword has to live in a true line. The summary and tagline are
  where a real keyword lands without distorting a bullet.

## The four gates

A variant ships only after passing all four. Gates 3 and 4 are mechanical,
and `check_variant.py` runs them (the page-1 check is a WARN heuristic, so
look at the page break when it fires). It also backs up gate 1 with the
lists in your config (`skills_only`, `off_surface`, `do_not_write`,
`custom_scope_fails`). Gates 1 and 2 are judgment, applied during drafting:
once each, while the change set is built.

1. **Scope gate.** Every verb sits at or under its ceiling. Every
   parenthetical attribution the base carries survives. The script WARNs when a
   bullet's verb is stronger than its base bullet's, or a "led by" credit is
   gone; it can't judge a new bullet, so check those against the bank.
2. **Evidence gate.** Every claim traces to a line in the evidence bank.
   Every base metric is still present, unrounded.
3. **Shape gate.** Sentence-shape rules and banlist pass on all `\item`
   lines.
4. **Render gate.** Within the page limit (`max_pages`, default 2). The
   sub-heading is one line. Page 1 ends on a whole bullet. The posting's top
   keywords are present in the extracted text.
