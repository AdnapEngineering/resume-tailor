# How to Customize `resume-tailor`

You **do not** need to edit any Python scripts or `SKILL.md`. Everything specific to you lives in your **profile folder**, outside the skill folder:

```text
~/.config/resume-tailor/        (or $RESUME_TAILOR_HOME, or gitignored .resume-tailor/ with --local)
├── config.json                 # paths, page limit, and scope lists
├── evidence-bank.md            # verified claims and their ceilings
└── recent-applications.md      # applications you've sent
```

The fastest route is to ask your agent (Antigravity / `agy`, Claude Code, or Codex) to *"set up resume-tailor for me"*: the skill runs the steps below for you and interviews you to fill in the evidence bank. This page is the manual version.

---

## Step 1: Draft Your Profile From the Resume You Have

Any format works: your own LaTeX layout, Word (`.docx`), PDF, Markdown, or plain text.

```bash
python3 resume-tailor/scripts/init_profile.py --resume ~/Documents/resumes/your-resume.docx
```

It reads your resume and writes to the profile folder:
- **`config.json`**: your paths, the tagline parts from your resume (if it has a tagline), and **empty** scope lists for you to fill. Skills that appear in your skills section but in no bullet are listed under `_suggested_skills_only` for review.
- **`evidence-bank.md`**: every employer, role, and bullet from your resume, each with TODO notes for its **Ceiling** and **Do not write** lines.
- **`recent-applications.md`**: an empty index for the applications you send.

Your education, licenses and certifications go in the bank too, copied word for word. License numbers are left out.

Existing files are never overwritten unless you pass `--force`. Outside the bundled template, the reader works from section headings ("Experience", "Military Service", "Licenses"…), dates and bullet markers. It prints the jobs it found and a `CHECK:` line for anything it couldn't place, so give the drafted bank a quick read and fix anything it split wrong.

**Two-column or designed PDF?** If the reader finds no bullets, or says your PDF has two columns side by side, skip the evidence bank for now (none is written) and do Step 2 first. A sidebar layout's text comes out with the columns mixed together, and PDFs exported from a browser or design tool often carry no bullet marks. Running `init_profile.py` on the LaTeX version then drafts the bank from it.

---

## Step 2: Have a LaTeX Base Resume

Tailoring edits and checks a `.tex` file, so the skill needs one LaTeX version of your resume.

- **Already have one, in your own layout?** Keep it. Bullets are found from `\item` or any command your preamble wraps around it (like `\resumeItem`), bold bullet labels from `{\bfseries Label:}`, `\textbf{Label:}` or a bold command of your own (`\lbl{Label:}`), skills from a `tabularx` table or a command with "skill" in its name (`\skillgroup{Category}{items}`), and the summary from a Summary/Profile section. Two checks need the bundled template's `\sectionhead` heading (one-line tagline, PDF title matches the heading); in other layouts the gate lists them as `NOT CHECKED` so you can check them by eye.
- **Not using LaTeX yet?** Ask your agent to convert your resume: recreating your current look, keeping that look in one column, or using a bundled template, which gets every check. If your resume has two columns or a sidebar, consider the one-column option: many ATS imports read across both columns line by line, mixing sidebar text into your experience. The agent lists every change it made from your original for you to approve. For example:
  > *"Convert my resume at ~/Downloads/resume.pdf to LaTeX at `~/Documents/resumes/Your_Name_Resume.tex`, keeping my current look."*

  `resume-tailor/templates/` ships four ATS-verified layouts that get every mechanical check:
  - **Classic monochrome** (`Classic_Resume.tex`): plain black-and-white sans-serif layout with left-aligned headings and full-width rules.
  - **People leadership** (`Leadership_Resume.tex`): for manager, director and other people-leadership roles, where the reader hires on leadership scope more than tools. Sections run Executive Summary, Leadership Value Proposition, Experience, Education, then Technical Skills last, and each role opens with a scope line (team size, product lines, budget). Filled in for a surgical-robotics engineering manager. For an individual-contributor role, use another layout or move skills up under the summary.
  - **Accented serif** (`Serif_Accent_Resume.tex`): serif layout with a top accent bar and centered ruled headings, filled in for a software engineer. The [worked example](examples/) shows the same layout filled in for an account executive.
  - **Sidebar two-column** (`Sidebar_Resume.tex`): a colored header band with the name, role and tagline, a shaded left sidebar for skills and education, and the summary and experience in the main column. The columns break across pages on their own. Start here when your current resume has a sidebar and you want to keep that look: restyle its colors, fonts and widths instead of building a two-column layout from nothing.

  Start from whichever look you prefer—all work for any field. Keep the macros (`\sectionhead`, `\company`, `\roleline`, `\item` bullets, the `tabularx` skills table) and rename the sections to suit you: "Technical Proficiencies" or "Skills & Tools" can become "Skills", "Clinical Skills", or "Tools & Certifications".

### What the checks read

Restyle anything, but keep these forms (all four templates use them). This is also the list for an agent recreating your own look in LaTeX:

| Part | Form | Read by |
|---|---|---|
| Role heading | `\sectionhead{Role Title}`, the first `\sectionhead` on the page, in mixed case (don't `\MakeUppercase` it: the check looks for the words as written) | one-line tagline and PDF-title checks |
| Tagline | `{\normalsize\bfseries Part A \,$\vert$\, Part B \,$\vert$\, Part C}\par` on the line right after the role heading, with any `\color` *before* `\bfseries` | one-line tagline check, `tagline_parts` |
| Summary | the paragraph after the tagline block (a heading command ahead of it, like `\summaryhead{Executive Summary}`, is fine), or a section named Summary, Profile, About or Overview (`\section{Profile}`, `\sidesection{Profile}`…) | skills-only and summary-title checks, profile draft |
| Employer and role | `\company{Name}{Location}` then `\roleline{Title}{extra}{dates}`, dates with a single ASCII `-` | profile draft, date check |
| Bullets | `\item {\bfseries Label:} text` (the label is optional), or a command your preamble wraps around `\item`. Bullets under Education, Certifications, Professional Development, Training, Awards, Publications, Skills or Languages headings are lists of names and skip the sentence-shape checks | every bullet check, profile draft |
| Skills | a `tabularx` table of `Category & items\\` rows, or `\skillrow{Category}{items}` lines | profile draft, banlist exclusion |
| PDF title | `pdftitle={Your Name --- Role Title}` ending in the role heading's words | PDF-title check |

Keep page breaks automatic. A two-column layout built from separate column blocks with a `\clearpage` between them leaves a marker that has to move by hand every time bullets move; `paracol` (as in the sidebar template) breaks both columns for you.

If the LaTeX version was made from a Word, PDF or text file, check that nothing changed on the way:

```bash
python3 resume-tailor/scripts/check_variant.py ~/Documents/resumes/Your_Name_Resume.tex --compare ~/Downloads/resume.docx
```

It lists every employer, title, date, credential, number and bullet that differs. Every later check trusts this file, so a mistake here ends up on every resume you send.

Then point your profile at it (your evidence bank is kept):

```bash
python3 resume-tailor/scripts/init_profile.py --resume ~/Documents/resumes/Your_Name_Resume.tex
```

---

## Step 3: Fill In Your Scope Ceilings

This is the step that keeps every tailored version honest. For each bullet in `evidence-bank.md`, replace the TODOs with:
- **Ceiling:** the strongest honest verb and boundary. *"Led the Epic go-live on my unit; the hospital-wide rollout was the informatics team's."* *"Closed the account; the SE ran the technical evaluation."* *"Built the forecast model; the CFO owned the plan."*
- **Do not write:** exact overreaches or internal names to block, in double quotes so `check_variant.py` enforces them mechanically: `"managed the unit"`, `"sole owner of the $2M deal"`, `"Project Chimera"`. You can quote the right wording on the same line after *write* or *use*, and it isn't blocked: `"managed the unit"; write "led the go-live on my unit"`.

Also record how each number was measured, whether it has a baseline (a relative lift with no baseline stays "cut X 45%", never "from A to B"), and any **off-resume projects or metrics** under `Off-resume evidence (swap-in pool)` so tailored variants can swap them in when a posting asks for them.

> **Tip:** Have your agent interview you instead:
> *"Interview me one employer at a time to fill in my resume-tailor evidence bank and config lists."*

---

## Step 4: Review `config.json`

```json
{
  "base_resume": "/home/you/Documents/resumes/Your_Name_Resume.tex",
  "output_dir": "/home/you/Documents/resumes",
  "variant_filename": "Your_Name_resume.tex",
  "max_pages": 2,
  "core_skills": [],
  "skills_only": [],
  "off_surface": [],
  "do_not_write": [],
  "custom_scope_fails": [],
  "tagline_parts": [],
  "noun_opening_allowlist": [],
  "banlist_allow": [],
  "latex_engine": "",
  "sentence_max_words": 45,
  "bullet_max_words": 60,
  "summary_max_words": 75,
  "excluded_companies": [],
  "forbidden_sections": [],
  "misspelled": [],
  "accepted_warnings": [],
  "layout_notes": []
}
```

| Key | What it does | Examples |
|---|---|---|
| `max_pages` | Page limit the gate enforces | `1` for early-career or US federal-style one-pagers, `2` otherwise |
| `core_skills` | The skills every version of your resume must list, whatever the posting: **FAIL** if tailoring cuts one from the skills section. Keep it to the ones that define you | Software: `["Go", "PostgreSQL"]` · Nursing: `["CCRN", "Epic"]` · Sales: `["Salesforce", "MEDDICC"]` |
| `skills_only` | Skills with light, coursework, or side-project exposure: allowed in the skills section and in a Projects section, **FAIL** in a work bullet or the summary | Software: `["Python", "Docker"]` · Nursing: `["Spanish (conversational)"]` · Marketing: `["SQL"]` |
| `off_surface` | Things postings in your field ask for that you **don't** have: **FAIL** anywhere on the page | Software: `["Kubernetes", "Go"]` · Finance: `["CPA", "SAP"]` · Nursing: `["CCRN", "Cerner"]` · Sales: `["Gong"]` |
| `do_not_write` | Regex + reason for overreaches and internal names: **FAIL** | `{"pattern": "\\bmanag(?:ed|ing) (?:a team|\\d+)\\b", "reason": "led the project, never managed people"}` |
| `custom_scope_fails` | Like `do_not_write`, with your own gate name | `{"pattern": "\\bBash\\b(?! \\(scripting\\))", "gate": "scope", "reason": "write Bash (scripting)"}` |
| `tagline_parts` | Approved middle parts of the 3-part tagline; others get a WARN | `["Patient Education", "Quality Improvement"]`, `["Pipeline Generation", "Enterprise Negotiation"]` |
| `noun_opening_allowlist` | Bullet openings allowed to start with a noun | `["Solo backend owner"]` |
| `banlist_allow` | Banned buzzwords your field uses literally (common terms like "leveraged buyout", "leverage ratio" and "dynamic pricing" already pass) | Finance: `["leverage"]` · Statistics: `["robust"]` |
| `latex_engine` | Program that compiles your resume. Leave empty: the gate picks XeLaTeX or LuaLaTeX when the preamble loads `fontspec`, follows a `% !TEX program = ...` line, and uses `pdflatex` otherwise | `"lualatex"` |
| `sentence_max_words`, `bullet_max_words`, `summary_max_words` | Length limits; going over is a WARN | `50` for `bullet_max_words` on a dense one-pager |
| `excluded_companies` | Employers or industries the skill flags before working | `["Acme Defense"]` |
| `forbidden_sections` | Section headings you've cut; **FAIL** if one comes back | `["Objective", "Core Competencies"]` |
| `misspelled` | Extra owner-spelling checks | `{"pattern": "\\bPointclickcare\\b", "right": "PointClickCare"}` |
| `accepted_warnings` | WARNs on your base that come from your layout and can't be fixed without changing its look: each prints as **ACCEPTED** with its reason instead of WARN. Never for content warnings or FAILs | `{"pattern": "couldn't isolate the tagline", "reason": "tagline is pills in the header band; checked by eye"}` |
| `layout_notes` | Hand upkeep your base layout needs, which every tailored version must repeat. The skill applies each one when it builds a variant. Best left empty: prefer a layout with none | `"The page break is the \\clearpage between the two paracol blocks: move it when bullets move between pages."` |

Keys starting with `_` are ignored, so you can leave notes.

---

## Changing Your Layout Later

When you start from a bundled template, setup copies it to your base resume (e.g. `~/Documents/resumes/Your_Name_Resume.tex`). From then on that copy is yours. Its preamble holds all of its styling, and nothing reads `resume-tailor/templates/` at run time, so you change your look by editing your own file, never the repo.

| To change | Edit |
|---|---|
| Fonts, margins, spacing, rules, colors, section names, section order | Your base `.tex` in `output_dir` |
| Page limit, scope lists, tagline parts, cut sections | `config.json` in your profile folder |
| Claims, ceilings, overreaches to block | `evidence-bank.md` in your profile folder |
| A whole new look | Ask your agent to restyle your base `.tex`, or to move your content into another template saved to `output_dir` |

> *"Restyle my base resume with tighter margins and a serif font. Keep every fact and the template's macros."*

Keep in mind:
- **Keep the macro names.** Restyle `\sectionhead`, `\company` and `\roleline` as much as you like, but keep the names and the three-part tagline under the role heading. Remove them and the one-line tagline and PDF title checks report `NOT CHECKED`.
- **Leave `resume-tailor/templates/` alone.** Editing it creates local changes that can conflict with `git pull`, and your resume doesn't use those files.
- **Template updates don't reach your copy.** If a later release improves a template, copy the change over yourself or ask your agent to.
- **Old variants stay as they were.** Each tailored variant is its own copy, so a base change only applies to variants built after it.

After any change, gate the base against itself (below). A FAIL on the base means the edit broke something a check relies on: fix it before tailoring.

---

## Verify Your Setup

```bash
# Tools, config, base resume, and how many evidence-bank TODOs are left
python3 resume-tailor/scripts/check_variant.py --check-setup

# Compile and gate your base resume against itself
python3 resume-tailor/scripts/check_variant.py ~/Documents/resumes/Your_Name_Resume.tex
```

A FAIL on your own base resume means a config list is catching something real on it: fix the resume or the list before tailoring.

On Windows PowerShell, run scripts with `python` instead of `python3`.
