# How to Customize `resume-tailor`

You **do not** need to edit any Python scripts or `SKILL.md`. Everything specific to you lives in your **profile folder**, outside the repo:

```text
~/.config/resume-tailor/        (or set RESUME_TAILOR_HOME)
├── config.json                 # paths, page limit, and scope lists
├── evidence-bank.md            # verified claims and their ceilings
└── recent-applications.md      # applications you've sent
```

The fastest route is to ask Claude Code to *"set up resume-tailor for me"*: the skill runs the steps below for you and interviews you to fill in the evidence bank. This page is the manual version.

---

## Step 1: Create Your Base LaTeX Resume

Copy the template to your resumes folder and replace its content with yours:

```bash
mkdir -p ~/Documents/resumes/toApply
cp templates/Candidate_Name_Resume.tex ~/Documents/resumes/Your_Name_Resume.tex
```

The template's content is a software engineer's, but its layout works for any field. Keep the macros (`\sectionhead`, `\company`, `\roleline`, `\item` bullets, the `tabularx` skills table) and rename the sections to suit you: "Technical Proficiencies" can become "Skills", "Clinical Skills", or "Tools & Certifications".

> **Tip:** Already have a resume as PDF, Word, or text? Ask Claude Code:
> *"Convert my resume at ~/Downloads/resume.pdf into `~/Documents/resumes/Your_Name_Resume.tex` following the macros and layout of `templates/Candidate_Name_Resume.tex`."*

---

## Step 2: Draft Your Profile

```bash
python3 resume-tailor/scripts/init_profile.py --resume ~/Documents/resumes/Your_Name_Resume.tex
```

It parses your resume and writes to the profile folder:
- **`config.json`**: your `base_resume`, `output_dir`, `variant_filename`, the tagline parts from your resume, and **empty** scope lists for you to fill. Skills that appear in your skills section but in no bullet are listed under `_suggested_skills_only` for review.
- **`evidence-bank.md`**: every employer, role, and bullet from your resume, each with TODO notes for its **Ceiling** and **Do not write** lines.
- **`recent-applications.md`**: an empty index for the applications you send.

Existing files are never overwritten unless you pass `--force`.

---

## Step 3: Fill In Your Scope Ceilings

This is the step that keeps every tailored version honest. For each bullet in `evidence-bank.md`, replace the TODOs with:
- **Ceiling:** the strongest honest verb and boundary. *"Led the Epic go-live on my unit; the hospital-wide rollout was the informatics team's."* *"Closed the account; the SE ran the technical evaluation."* *"Built the forecast model; the CFO owned the plan."*
- **Do not write:** overreaches to block. *"managed the unit"*, *"sole owner of the $2M deal"*, an internal project codename.

Also record how each number was measured, and whether it has a baseline (a relative lift with no baseline stays "lifted X 18%", never "from A to B").

> **Tip:** Have Claude interview you instead:
> *"Interview me one employer at a time to fill in my resume-tailor evidence bank and config lists."*

---

## Step 4: Review `config.json`

```json
{
  "base_resume": "/home/you/Documents/resumes/Your_Name_Resume.tex",
  "output_dir": "/home/you/Documents/resumes",
  "variant_filename": "Your_Name_resume.tex",
  "max_pages": 2,
  "skills_only": [],
  "off_surface": [],
  "do_not_write": [],
  "custom_scope_fails": [],
  "tagline_parts": [],
  "noun_opening_allowlist": [],
  "excluded_companies": [],
  "forbidden_sections": [],
  "misspelled": []
}
```

| Key | What it does | Examples |
|---|---|---|
| `max_pages` | Page limit the gate enforces | `1` for early-career or US federal-style one-pagers, `2` otherwise |
| `skills_only` | Skills with light, coursework, or side-project exposure: allowed in the skills section, **FAIL** in a bullet or the summary | Software: `["Python", "Docker"]` · Nursing: `["Spanish (conversational)"]` · Marketing: `["SQL"]` |
| `off_surface` | Things postings in your field ask for that you **don't** have: **FAIL** anywhere on the page | Software: `["Kubernetes", "Go"]` · Finance: `["CPA", "SAP"]` · Nursing: `["CCRN", "Cerner"]` · Sales: `["Gong"]` |
| `do_not_write` | Regex + reason for overreaches and internal names: **FAIL** | `{"pattern": "\\bmanag(?:ed|ing) (?:a team|\\d+)\\b", "reason": "led the project, never managed people"}` |
| `custom_scope_fails` | Like `do_not_write`, with your own gate name | `{"pattern": "\\bPython\\b(?! \\(scripting\\))", "gate": "scope", "reason": "write Python (scripting)"}` |
| `tagline_parts` | Approved middle parts of the 3-part tagline; others get a WARN | `["Patient Education", "Quality Improvement"]`, `["Pipeline Generation", "Enterprise Negotiation"]` |
| `noun_opening_allowlist` | Bullet openings allowed to start with a noun | `["Sole technical owner"]` |
| `excluded_companies` | Employers or industries the skill flags before working | `["Acme Defense"]` |
| `forbidden_sections` | Section headings you've cut; **FAIL** if one comes back | `["Objective", "Core Competencies"]` |
| `misspelled` | Extra owner-spelling checks | `{"pattern": "\\bQuickbooks\\b", "right": "QuickBooks"}` |

Keys starting with `_` are ignored, so you can leave notes.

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
