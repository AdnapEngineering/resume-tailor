# First run: setting up the profile and base resume

Run this when the profile is missing, `--check-setup` fails, or the user
asks to set up the skill. `<skill>` is the skill folder (the one holding
`SKILL.md`). Go one step at a time. **Each step ends at a
checkpoint: show its result, ask the question, and stop until the user
answers.** Don't run on into the next step in the same turn, even when it
looks obvious; a first setup that runs five steps on one answer leaves the
user approving work they never saw. The checkpoints:

In a chat app, where files vanish when the chat ends, each checkpoint the
user approves also hands back the profile bundle
(`scripts/profile_bundle.py export`), so stopping partway loses nothing.

| Step | Show | Ask |
|---|---|---|
| 1 Tools | what `--check-setup` found, any install line | OK to install / continue? |
| 2 Draft | employers, roles and bullet count the reader found | anything split wrong or missing? |
| 3 Base | the layout options (before building), then the compiled PDF next to the original, with every change from the original listed | which option? then: does this match, and are the listed changes OK? |
| 4 Interview | one employer's bullets at a time | the questions below |
| 5 Verify | the gate result on the base | fix, or accept (with the reason)? |

1. **Tools.** Run `python3 <skill>/scripts/check_variant.py --check-setup`.
   If the LaTeX engine (`pdflatex`, or XeLaTeX / LuaLaTeX for a base that loads
   `fontspec`), `pdfinfo` or `pdftotext` is missing:
   - **On the user's computer:** offer the repo's one-step installer, which
     asks before each install: `sh setup.sh` (macOS, Linux, WSL) or
     `powershell -ExecutionPolicy Bypass -File setup.ps1` (Windows), run from
     the repo folder. Without the repo checkout, give the install line for
     the user's OS from `docs/install.md` in the GitHub repo. Don't install
     system packages without asking.
   - **In a chat app's sandbox** where nothing can be installed: say so in
     one plain sentence, and carry on. Gating runs with `--source-only`
     and the user compiles the PDF in Overleaf (`references/chat-app.md`).
     Step 3's base gets compiled the same way: hand over the `.tex`, and ask
     for the PDF back.
2. **Draft the profile from whatever resume they have.** Run
   `python3 <skill>/scripts/init_profile.py --resume <file>` (add `--local` in
   a workspace-only sandbox where `~/.config` is read-only). It reads any
   LaTeX layout, Word `.docx`, PDF, Markdown or plain text, and writes
   `config.json`, `evidence-bank.md` and `recent-applications.md` to the
   profile folder (never overwriting without `--force`). Read the drafted
   bank back to the user: the any-format reader is a heuristic, so fix any
   employer, role or bullet it split wrong. It prints every job it found, and
   a `CHECK:` line for anything it couldn't place: go through both with the
   user, and ask whether a job is missing. Licenses, certifications and
   education go under `## Credentials`, without license numbers. Ask whether
   each license is current and when it expires.
   - **It found no bullets, or says the PDF has two columns:** don't draft
     the bank from this file or patch the draft by hand. A sidebar PDF reads
     with its columns mixed together, and a PDF exported from a browser or
     design tool often has no bullet marks in its text. Do step 3 first,
     then rerun `init_profile.py` on the new `.tex`: it drafts the bank from
     that (an empty bank is replaced, never kept).
3. **A LaTeX base resume.** Tailoring edits and gates a `.tex` file.
   - **Already LaTeX, in their own layout:** keep it. Don't convert a
     working resume to the template. See "Your own layout" below for what
     changes.
   - **Not LaTeX:** offer these options, and say what each costs:
     - (A) **Recreate their current look exactly**, as close as practical.
       For a sidebar or two-column resume, start from the sidebar template
       below and restyle it (colors, fonts, widths, section names) rather
       than building a layout from nothing.
     - (B) **Keep the look in one column**: same colors, fonts and header,
       with any sidebar content (skills, summary, education) moved into the
       single column. Offer this whenever the current resume has two
       columns or a sidebar, and say why plainly: many ATS imports read a
       two-column page line by line across both columns, so sidebar text
       lands inside the experience bullets. If you saw that in the PDF's
       text layer, say so. Don't offer (A) for a two-column resume without
       that sentence next to it.
     - (C) **Start from a bundled layout** in [`templates/`](../templates/)
       inside this skill folder: every bundled
       layout gets every mechanical check. Let the user pick a style:
       - **Classic monochrome** (`Classic_Resume.tex`): plain
         black-and-white sans-serif layout with left-aligned headings and
         full-width rules.
       - **People leadership** (`Leadership_Resume.tex`): for
         manager and director roles. Summary and leadership value
         proposition first, a scope line per role, skills last.
       - **Accented serif** (`Serif_Accent_Resume.tex`): serif layout
         with a top accent bar and centered ruled headings.
       - **Sidebar two-column** (`Sidebar_Resume.tex`): colored
         header band, shaded left sidebar for skills and education,
         summary and experience in the main column.
       Keep the chosen template's macros and replace all its content,
       section names included.
     Whatever you build, keep the forms in "What the checks read" below,
     and keep page breaks automatic: no `\clearpage` marker between column
     blocks.
   Whichever option, copy facts exactly as given: no new claims, no
   re-rounded numbers. Copy them from the resume text the user sees (the
   PDF's pages), not from the mixed-up text layer of a two-column PDF. Save
   it as `<output_dir>/<First_Last>_Resume.tex`, compile it, and rerun
   `init_profile.py --resume <that .tex>`: it fills in `base_resume` (plus
   `output_dir`, `tagline_parts`, and `_suggested_skills_only`) and upgrades an
   untouched non-LaTeX draft of `evidence-bank.md` from the structured `.tex`
   (while keeping any hand-edited bank intact). Then compare it with the file
   the user gave you:
   `python3 <skill>/scripts/check_variant.py --compare <original file>`.
   It lists every employer, title, date, credential, contact detail, figure and
   bullet that differs. Fix each slip, and rerun until only changes the user
   wants are left. Later checks trust this base, so a slip kept here is on every
   resume after it. At the
   checkpoint, show the PDF next to the original and list every change from
   the original, however small, for the user to approve: what `--compare` still
   lists, reworded text,
   merged or split lines, dropped icons, and the one change the gate
   asks for (date ranges with a plain `-`, since an en-dash breaks some ATS
   imports: a FAIL on numeric ranges, a WARN on `May 2022 – Present`).
   If the layout still needs upkeep a variant must repeat by hand (a manual
   page break between column blocks, a fixed-height box that holds only so
   many lines), write it into `layout_notes` in `config.json` (one plain
   sentence each) and as a comment at the top of the base `.tex`: step 8 of
   every tailoring run applies it.
4. **Interview for the evidence bank.** This is the step that keeps every
   later variant honest, so don't skip it. Go one employer at a time, a few
   bullets per message. For each bullet ask: what part was the user's own
   versus the team's; the strongest verb they'd defend in an interview; how
   each number was measured (and whether it has a baseline); any internal
   names an employer shouldn't see. Write the answers into that bullet's
   **Ceiling** and **Do not write** lines, replacing the TODOs—put exact
   forbidden phrases in double quotes on **Do not write** (e.g. `"managed a team
   of 3"`, `"Project Chimera"`) so `check_variant.py` mechanically blocks them
   straight from `evidence-bank.md`. The right wording may follow on the same line
   after *write* or *use* (`"managed the unit"; write "led the go-live"`); it isn't blocked. For each employer, also ask if there are
   real projects, metrics, tools, or responsibilities that didn't fit on the
   base resume, and record them under `Off-resume evidence (swap-in pool)` (or
   under that employer) with the same Claim / Ceiling / Do-not-write lines so
   tailored variants can swap them in later. Then ask
   for: the handful of skills every version must keep (`core_skills`),
   skills they list but have only light exposure to (`skills_only`),
   things postings in their field often ask for that they don't have
   (`off_surface`), employers or industries they won't apply to
   (`excluded_companies`), and regex rules to block (`do_not_write`).
   Update `config.json` with those, and remove any `_suggested_skills_only`
   entry once decided. The interview can stop partway: note which
   employers are done, and resume there next time. `--check-setup` counts
   the remaining TODOs.
5. **Verify.** Re-run `--check-setup`, then gate the base against itself:
   `python3 <skill>/scripts/check_variant.py <base .tex>`. A FAIL on the
   base is a base-resume or config problem: show it and fix it with the
   user before tailoring anything. Aim for no WARNs on the base too: fix
   the `.tex` where you can. A WARN that comes from the layout itself and
   can't be fixed without changing the look (a tagline set as pills, a
   check listed as NOT CHECKED) goes in `accepted_warnings` in
   `config.json`, with the user's agreement: a regex for that one message
   and the reason, e.g. `{"pattern": "couldn't isolate the tagline",
   "reason": "tagline is pills in the header band; checked by eye"}`. It
   then prints as ACCEPTED on every run. Never accept a WARN about content
   (bullet shape, page breaks, metrics, keywords), and never use it on a
   FAIL.

## What the checks read

Whatever layout the base uses, keep these forms so the gate can find each
part (the bundled templates all use them):

| Part | Form | Read by |
|---|---|---|
| Role heading | `\sectionhead{Role Title}`, the first `\sectionhead` on the page, in mixed case (don't `\MakeUppercase` it: the check looks for the words as written) | one-line tagline and PDF-title checks |
| Tagline | `{\normalsize\bfseries Part A \,$\vert$\, Part B \,$\vert$\, Part C}\par` on the line right after the role heading, with any `\color` *before* `\bfseries` | one-line tagline check, `tagline_parts` |
| Summary | the paragraph after the tagline block (a heading command ahead of it, like `\summaryhead{Executive Summary}`, is fine), or a section named Summary, Profile, About or Overview (`\section{Profile}`, `\sidesection{Profile}`…) | skills-only and summary-title checks, profile draft |
| Employer and role | `\company{Name}{Location}` then `\roleline{Title}{extra}{dates}`, dates with a single ASCII `-` | profile draft, date check |
| Bullets | `\item {\bfseries Label:} text` (the label is optional), or a command your preamble wraps around `\item`. Bullets under Education, Certifications, Professional Development, Training, Awards, Publications, Skills or Languages headings are lists of names and skip the sentence-shape checks | every bullet check, profile draft |
| Skills | a `tabularx` table of `Category & items\\` rows, or `\skillrow{Category}{items}` lines | profile draft, banlist exclusion |
| PDF title | `pdftitle={Your Name --- Role Title}` ending in the role heading's words | PDF-title check |

## Your own layout

The bundled template's macros (`\sectionhead` with a three-part tagline
under it, `\company`, `\roleline`, the `tabularx` skills table) give the
gate fixed places to look. Any other LaTeX layout works too, with these
differences:
- Bullets are found from `\item` or any command the preamble defines around
  `\item` (e.g. `\resumeItem`), a bullet's bold label from
  `{\bfseries Label:}`, `\textbf{Label:}` or any one-argument bold command
  in the preamble (`\lbl{Label:}`), skills from a `tabularx` table or any
  two-argument command with "skill" in its name (`\skillgroup{Category}{items}`),
  and the summary from a Summary / Profile / About section. Shape, banlist, scope lists, metrics, keywords, page count
  and the ATS text layer are all checked as usual.
- The one-line sub-heading and pdftitle-vs-heading checks need
  `\sectionhead`; in other layouts the gate lists them under
  `NOT CHECKED in this layout`. Check those by eye in the PDF and say so in
  the handoff.
- Map the workflow's terms onto the layout: "title block" is whatever line
  under the name states the target role (add one if the user agrees),
  "tagline" is optional, and "content slots" are the text inside the
  layout's own commands. The preamble and command definitions stay
  untouched, exactly as with the template.
