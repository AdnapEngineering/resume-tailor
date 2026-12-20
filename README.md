# `resume-tailor` — Truth-Preserving LaTeX Resume Tailoring Skill for AI Coding Agents

[![tests](https://github.com/AdnapEngineering/resume-tailor/actions/workflows/test.yml/badge.svg)](https://github.com/AdnapEngineering/resume-tailor/actions/workflows/test.yml)

An agent skill for Antigravity (`agy`), Claude Code, and OpenAI Codex that produces an ATS-parseable, company-specific LaTeX resume variant from a job posting—re-pointing the title block, tagline, and summary, re-ordering and selectively re-framing bullets, compiling to PDF, and verifying the result through a deterministic mechanical gate (`check_variant.py`).

It works for any career: software, nursing, sales, finance, marketing, operations, design, teaching, research. Nothing in the skill assumes a field; your own resume and answers set every rule.

![A base resume next to the version tailored for a fictional posting](examples/before-after.png)

*A real run on a fictional sales posting: retitled, finance-first, bullets re-ordered, every number unchanged, and a requirement the resume can't prove raised as a question instead of written in. See the [worked example](examples/).*

**Bring the resume you have.** Setup reads Word, PDF, Markdown, plain text, or any LaTeX layout. Tailored versions are built in LaTeX: keep your own LaTeX layout, have your agent recreate your current look in LaTeX, or use one of the [bundled templates](#bundled-templates) (which get every mechanical check).

**Works with Antigravity (`agy`), Claude Code, and Codex.** It uses the shared `SKILL.md` skill format, ships with workspace discovery (`.agents/` and `.claude/`) so it loads automatically when you open this repo, and all the checking is plain Python scripts with no tie to any one agent. If you run it in any of the three and something behaves differently, please open an issue.

## Which app to use

| Where you run it | Works? | What to know |
|---|---|---|
| **Claude Code, Codex (CLI or the Codex app), or Antigravity on your computer** | Fully | Install the tools once with [`setup.sh` / `setup.ps1`](#prerequisites). |
| **The Claude app** (claude.ai, desktop or mobile) with the skill uploaded | Yes, with two extra steps | Its files don't last between chats, so your profile travels as a zip you keep. If its sandbox has no LaTeX, you compile the PDF in Overleaf (free) and upload it back. See [Use it in the Claude app](#use-it-in-the-claude-app-no-terminal). Not yet tested end to end: please open an issue with what you see. |
| **The Gemini app** | Not yet | Its skills can't reach the internet from scripts, and it likely has no LaTeX to build the PDF. |

## Use it in the Claude app (no terminal)

1. **Get the skill.** Download `resume-tailor.zip` from the [latest release](https://github.com/AdnapEngineering/resume-tailor/releases/latest).
2. **Add it to Claude.** In Claude's settings, turn on code execution (file creation), then upload the zip under **Skills**. Custom skills need a paid plan (Pro, Max, Team or Enterprise).
3. **Set up, once.** Start a chat, attach your resume (Word, PDF or text) and say:
   > *"Set up resume-tailor for me."*

   Claude reads your resume, rebuilds it as a LaTeX file, and interviews you one employer at a time about what was yours and how each number was measured. At each step it gives you a file called **`resume-tailor-profile.zip`**: download it and keep the newest one. You can stop partway and pick up in a new chat.
4. **Tailor.** In a new chat, attach `resume-tailor-profile.zip` and paste a job posting link or its text:
   > *"Tailor my resume for this posting: https://..."*

   It proposes each change as before → after sentences and waits for your OK before writing anything. You get the tailored PDF and an updated profile zip back.
5. **If Claude says it can't build the PDF here** (no LaTeX in its sandbox), it gives you a `.tex` file instead. Open [overleaf.com](https://www.overleaf.com) (free account), choose **New Project → Upload Project**, pick the `.tex`, then **Recompile → Download PDF**, and upload that PDF back to the chat. Claude finishes the checks that read the PDF.

**Tip:** in a Claude Project, keep the newest profile zip in the Project's files so it's easy to find for each new chat.

## Why This Skill Exists

Most AI resume tailoring fails in four predictable ways:
1. **Scope creep:** "Contributed to" quietly becomes "led", or a share of a team result becomes the whole result.
2. **Keyword stuffing:** Job description nouns get jammed into sentences until a human hiring manager can tell at a glance.
3. **Metric loss:** A concrete, defensible number gets dropped to make room for a vague phrase that matched the posting.
4. **Variant drift:** An outdated phrasing, internal project name, or retired claim rides in from an older tailored variant.

`resume-tailor` is designed to prevent all four:
- **Locked Evidence Bank:** Every factual claim, metric, and attribution ceiling is recorded in one file in your private profile. Nothing goes on the resume unless it traces to the evidence bank.
- **Explicit Gap Triage:** Requirements are triaged into **Placed** (backed by verified evidence), **Ask** (plausibly part of a project in the bank, surfaced as a direct question to you), or **Gap** (recorded as `# gap: <keyword>` in `keywords.txt`, never stretched into a fake bullet).
- **Approval Gate Before File Writes:** In normal single-posting mode, the agent proposes an exact `old → new` diff grouped by section plus a coverage report and waits for your approval before touching a `.tex` file.
- **Mechanical Verification (`scripts/check_variant.py`):** Compiles the `.tex` twice (`pdflatex`, or XeLaTeX / LuaLaTeX when your layout needs it) and runs hard gates on page count, single-line tagline no-wrap, page-1 bullet breaks, ATS text-layer extraction (`pdftotext`), placed keywords, sentence shape, AI-cliché banlist, metric survival against the base resume, `pdftitle` metadata matching the visible role heading, and the scope lists in your config (`skills_only`, `off_surface`, `do_not_write`, `forbidden_sections`).
- **Application-Form Check (`scripts/check_application.py`):** After the gate passes, reads the posting's application form from the public Greenhouse, Lever, or Ashby endpoint (resolving LinkedIn links to the company's own board by title) and reports whether it has a cover letter field, which written questions need prose, and which required questions must be answered by hand. You find out what the application wants before you hit submit, and if your agent also has a cover letter skill, it offers to hand the job over.

---

## Prerequisites

**Quickest: run the setup script** from the repo folder. It asks before each install, installs only what's missing, and ends with the skill's own setup check:
```bash
sh setup.sh                                          # macOS, Linux, WSL (TinyTeX + Poppler)
powershell -ExecutionPolicy Bypass -File setup.ps1   # Windows (winget: MiKTeX + Poppler)
```
Add `--dry-run` (`-DryRun` on Windows) to see what it would do first. Or install by hand:

- **Python 3.10+** (standard library only; no third-party Python packages required)
- **LaTeX (`pdflatex`)** and **Poppler utilities (`pdfinfo`, `pdftotext`)**.

  **Lightest option: [TinyTeX](https://yihui.org/tinytex/)** (well under 1 GB, no admin rights needed). Install it, then add the packages the bundled templates use:
  ```bash
  curl -sL "https://yihui.org/tinytex/install-bin-unix.sh" | sh      # macOS / Linux (Windows: see the TinyTeX site)
  tlmgr install titlesec enumitem needspace eso-pic fancyhdr microtype psnfss charter paracol
  ```
  A resume that loads `fontspec` (Awesome-CV and similar) compiles with XeLaTeX or LuaLaTeX instead, so have one of those installed (`tlmgr install xetex`, or `texlive-xetex` on Debian / Ubuntu).

  If your own resume loads other packages, `check_variant.py --check-setup` names any that are missing, with the `tlmgr install` line to fix it.

  **Or a full distribution plus Poppler:**
  - **Ubuntu / Debian (or WSL):**
    ```bash
    sudo apt-get install texlive-latex-base texlive-latex-recommended texlive-latex-extra texlive-fonts-recommended poppler-utils
    ```
  - **macOS (Homebrew):**
    ```bash
    brew install --cask mactex-no-gui
    brew install poppler
    ```
  - **Windows (PowerShell via `winget` or `scoop`):**
    ```powershell
    winget install MiKTeX.MiKTeX oschwartz10612.Poppler
    # Or with Scoop: scoop install latex poppler
    ```
    *(Note: In MiKTeX Console, set "Install missing packages on-the-fly" to **Yes** so `pdflatex` can run non-interactively.)*

---

## Quickstart

1. **Clone the repo (and optionally link the skill globally):**
   ```bash
   git clone https://github.com/AdnapEngineering/resume-tailor.git
   cd resume-tailor
   ```

   **Run right inside this checkout (zero config):** Opening `agy`, `claude`, or `codex` in the `resume-tailor` folder discovers the skill automatically via `.agents/` and `.claude/`. *(If your agent runs shell commands inside a workspace-only sandbox where `~/.config` is read-only, `init_profile.py` automatically stores your profile and resumes inside gitignored `.resume-tailor/`, or pass `--local` explicitly.)*

   **Or link it globally to use from any folder:**

   | Agent | Global skills folder |
   |---|---|
   | Antigravity (`agy`) | `~/.gemini/config/skills` |
   | Claude Code (`claude`) | `~/.claude/skills` |
   | OpenAI Codex (`codex`) | `~/.agents/skills` (some Codex versions read `~/.codex/skills`; see the [Codex skills docs](https://developers.openai.com/codex/skills)) |

   Linux / macOS / WSL, with `SKILLS` set to the folder above:
   ```bash
   SKILLS=~/.gemini/config/skills # or ~/.claude/skills, or ~/.agents/skills
   mkdir -p "$SKILLS"
   ln -s "$(pwd)/resume-tailor" "$SKILLS/resume-tailor"
   ```
   Windows (PowerShell):
   ```powershell
   $Skills = "$HOME\.gemini\config\skills"   # or "$HOME\.claude\skills", or "$HOME\.agents\skills"
   New-Item -ItemType Directory -Force $Skills | Out-Null
   New-Item -ItemType Junction -Path "$Skills\resume-tailor" -Target "$PWD\resume-tailor"
   ```
   Restart the agent if a newly linked global skill doesn't show up.

2. **Let your agent set you up.** Open Antigravity (`agy`), Claude Code, or Codex and say:
   > *"Set up resume-tailor for me. My current resume is at ~/Downloads/resume.pdf."*

   The skill's first-run flow checks your tools, drafts your profile from your resume in whatever format it's in, gets you a LaTeX version (keeping your own layout if you already use LaTeX), and then **interviews you one employer at a time** to record what was yours versus your team's, how each number was measured, and what it must never claim. You can stop partway and pick up later.

   Prefer to do it by hand? See [`HOW_TO_CUSTOMIZE.md`](HOW_TO_CUSTOMIZE.md).

3. **Tailor:** share any job posting URL or paste a job description:
   > *"Tailor my resume for this posting: https://boards.greenhouse.io/..."*
   > *"Does my resume match this posting?"*
   > *"Audit my existing Acme variant against its job_description.txt"*

Check your setup at any time:
```bash
python3 resume-tailor/scripts/check_variant.py --check-setup
```
It reports missing tools, a missing config or base resume, and how many evidence-bank entries still have TODO notes.

---

## Bundled Templates

Four optional LaTeX layouts ship in [`resume-tailor/templates/`](resume-tailor/templates/). Each passes every `check_variant.py` gate. Use one as your base, or keep your own layout. Page 1 of each, filled with fictional sample content:

| [`Classic_Resume.tex`](resume-tailor/templates/Classic_Resume.tex) | [`Leadership_Resume.tex`](resume-tailor/templates/Leadership_Resume.tex) |
|---|---|
| ![Classic template: single-column monochrome layout](docs/templates/Classic_Resume.png) | ![Leadership template: blue section headings with a leadership value-proposition section](docs/templates/Leadership_Resume.png) |
| Classic monochrome layout (operations / program manager) | People-leadership layout (engineering manager) |
| [`Serif_Accent_Resume.tex`](resume-tailor/templates/Serif_Accent_Resume.tex) | [`Sidebar_Resume.tex`](resume-tailor/templates/Sidebar_Resume.tex) |
| ![Serif Accent template: centered serif layout with a gold top bar](docs/templates/Serif_Accent_Resume.png) | ![Sidebar template: navy header band with a shaded skills and education sidebar](docs/templates/Sidebar_Resume.png) |
| Accented serif layout (software engineer) | Header band + sidebar two-column layout (software engineer) |

---

## Your data stays out of the repo

Everything personal lives in a **profile folder** outside the skill folder:

```text
~/.config/resume-tailor/        (or $RESUME_TAILOR_HOME, or gitignored .resume-tailor/ with --local)
├── config.json                 # your paths, page limit, and scope lists
├── evidence-bank.md            # your verified claims and their ceilings
└── recent-applications.md      # the applications you've sent
```

So you can fork the repo, `git pull` updates, or open pull requests without ever committing your career history.

**Moving your profile** (to another computer, or between chats in an app whose files don't last): `python3 resume-tailor/scripts/profile_bundle.py export` packs the three files, your base resume and the text of your earlier tailored versions into `resume-tailor-profile.zip`, and `profile_bundle.py import resume-tailor-profile.zip` unpacks it somewhere new. Your resumes stay in `~/Documents/resumes/` (or `.resume-tailor/resumes/` in workspace-sandboxed `--local` mode, or wherever `output_dir` points).

---

## What leaves your machine

- **The job posting** you give it is fetched from its URL (or you paste the text).
- **The application form** is read from the job board's public API (Greenhouse, Lever, Ashby) by `check_application.py`. Nothing is submitted, and no personal data is sent.
- **Your resume, evidence bank and config** stay in local files. In a chat app (the Claude app), they're uploaded into that app's sandbox for the chat, and the profile zip you download is your only lasting copy. What your agent itself sends to its model provider (Google for Antigravity, Anthropic for Claude Code, OpenAI for Codex) follows that agent's own terms, as with any file it reads.

The skill also refuses to invent: every line on a tailored resume has to trace to your evidence bank, and requirements you don't meet are reported as gaps, never written in.

---

## What `check_variant.py` Enforces

When you (or the agent) run:

```bash
python3 resume-tailor/scripts/check_variant.py \
  ~/Documents/resumes/toApply/Acme/Your_Name_resume.tex \
  --base ~/Documents/resumes/Your_Name_Resume.tex \
  --keywords ~/Documents/resumes/toApply/Acme/keywords.txt
```

It checks:

| Gate | Type | What It Verifies |
| :--- | :--- | :--- |
| **`render`** | Hard FAIL / WARN | No unescaped `%` after a number in LaTeX source; LaTeX compiles cleanly (2 passes, with the engine the layout needs); PDF page count `<= max_pages`; page 1 ends on a complete bullet (WARN if split). |
| **`no-wrap`** | Hard FAIL (template layout) | The centered 3-part tagline under `\sectionhead{<Role Title>}` renders on a single line in the extracted PDF text. |
| **`metadata`** | Hard FAIL (template layout) | The `pdftitle` in `\hypersetup` matches the visible role heading, so an ATS doesn't read a stale title. |
| **`ats`** | Hard FAIL / WARN | Date ranges use ASCII hyphens (`-`), not Unicode en/em-dashes (`–`/`—`) that break Workday imports (a month-name range like `May 2022 – Present` is a WARN); zero garbled `(cid:N)` or `U+FFFD` glyphs; `mailto:` email address is printed as visible text; every placed keyword in `keywords.txt` extracts via `pdftotext` as a whole term (a plural or an -ed/-ing form counts; "Java" inside "JavaScript" doesn't), in layout or reading order so a sidebar doesn't split a wrapped line (while reporting `# gap:`, `# ask:`, and `# drop:` lines). |
| **`shape`** | Hard FAIL / WARN | On `\item` lines: no em-dash asides (`---` or `—`), at most 1 semicolon, at most 1 participial clause (`, <verb>ing`; a list like "sales, marketing, and engineering" isn't one), no first-person pronouns (`I`, `my`, `we`, `our`; the numeral in "Level I" is fine), zero hits from the banlist, opens with a past-tense verb, or a present-tense one under a role you still hold (WARN), and doesn't end on pure process/collaboration (WARN). |
| **`scope`** | Hard FAIL / WARN | No `skills_only` terms in work bullets or the summary (a Projects section may name them); no `off_surface` terms anywhere on the page; no `do_not_write`, `custom_scope_fails`, or quoted `evidence-bank.md` `Do not write` matches; no `forbidden_sections`; `"Senior"` not used in the summary opener when the role title isn't Senior (WARN for Principal, Staff, Lead, Director, VP, Head or Chief); your total years not pinned to one skill unless the base or bank records that many (WARN); parenthetical attributions like `(director-led …)` preserved from the base resume. |
| **`density`** | WARN | Bullets over 60 words, sentences over 45 and summaries over 75 (change them in the config); a summary that repeats two or more figures, or a whole clause, from the first two bullets. |
| **`skills`** | Hard FAIL | Every skill in `core_skills` is still in the skills section (only when you set the list). |
| **`thread`** | WARN | The variant opens with a `% Thread:` comment: the application's one-sentence argument, which bullet order and a cover letter follow. |
| **`spelling`** | Hard FAIL | Brand and tool names match owner casing (`GitHub`, `TypeScript`, `LinkedIn`…), plus any you add under `misspelled`. |
| **`evidence`** | Hard FAIL / WARN | Every figure in retained base bullets/summary survives unrounded in the variant: percentages, money, durations, sizes and scales (`40M+`, `850ms`, `2.3x`) `FAIL` if stripped, and any figure, plain counts like `14 services` included, `FAIL`s if it's replaced by one nothing records. A plain count simply left out is a `WARN`, as are the figures of a base bullet cut whole (`# drop:` makes either a `PASS`); any new figure not in the base or positive claims in your evidence bank triggers a WARN. |
| **`layout`** | WARN | In a LaTeX layout other than the bundled template, lists the checks that couldn't run (the two marked *template layout* above) so nothing passes silently. |

Every run ends with a `SUMMARY:` line that says the same thing in everyday words ("1 required check failed (sentence style): fix before sending"), which is what your agent reports first.

**No LaTeX where you're running it?** `--source-only` runs every check that reads the `.tex` (keywords against its text) and lists the PDF checks as not run; the result reads `PASS (source only)`. Compile the `.tex` anywhere (Overleaf works), save the PDF next to it, and rerun with `--no-compile` for the rest.

A WARN you've reviewed on your base and that comes from your layout itself (say, a tagline set as pills the `no-wrap` check can't isolate) can be listed under `accepted_warnings` in `config.json` with its reason. It then prints as `[ACCEPTED]`, so the base gates clean and any new WARN stands out.

---

## Repository Structure

```text
resume-tailor/
├── README.md                          # Overview, prerequisites, and quickstart
├── setup.sh / setup.ps1               # One-step tool install (LaTeX + Poppler) and setup check
├── HOW_TO_CUSTOMIZE.md                # Setting up your profile, with examples per career
├── LICENSE                            # MIT License
├── .agents/                           # Workspace skill discovery for Antigravity (agy) and Codex
├── .github/workflows/                 # Tests on every PR; release.yml attaches resume-tailor.zip to each v* tag
├── .claude/                           # Workspace skill discovery for Claude Code
├── docs/templates/                    # Page-1 screenshots of the bundled templates
├── examples/                          # A full worked run: base resume, posting, proposal, tailored PDF, gate output
├── tests/                             # End-to-end tests (python3 -m unittest discover -s tests)
└── resume-tailor/                     # Self-contained skill folder (also works linked globally)
    ├── SKILL.md                       # Main skill workflow, first-run setup, and non-negotiable rules
    ├── config.example.json            # Reference copy of the config keys (your real one is in the profile)
    ├── templates/                     # Optional ATS-verified LaTeX layouts (all get every gate)
    │   ├── Classic_Resume.tex         #   classic monochrome layout (operations/program manager)
    │   ├── Leadership_Resume.tex      #   people-leadership layout (engineering manager)
    │   ├── Serif_Accent_Resume.tex    #   accented serif layout (software engineer)
    │   └── Sidebar_Resume.tex         #   header band + sidebar two-column layout (software engineer)
    ├── references/
    │   ├── bullet-craft.md            # Register, sentence shape, verb ceiling, banlist, ATS rules, 4 gates
    │   ├── evidence-bank.example.md   # A filled-in example evidence bank
    │   ├── recent-applications.example.md  # A filled-in example applications index
    │   ├── fetching.md                # Fallback steps when a job posting URL blocks automated fetches
    │   ├── chat-app.md                # Running in a chat app: the profile zip, no LaTeX, no network
    │   ├── application-form.md        # Step 10: reading the application form, and its fallbacks
    │   ├── batch-mode.md              # Building several variants with one review at the end
    │   ├── auditing.md                # Checking an existing variant against its posting
    │   └── first-run.md               # Setup steps the agent follows on first run, and the forms the gate reads
    └── scripts/
        ├── init_profile.py            # Drafts your profile from any resume (.tex, .docx, .pdf, .md, .txt)
        ├── check_variant.py           # Mechanical compiler + ATS/scope/metric/shape verification gate
        ├── bank.py                    # Reads a long evidence bank entry by entry, and searches it
        ├── check_application.py       # Reads the application form: cover letter field, written questions
        └── profile_bundle.py          # Packs / unpacks your profile as one zip (chat apps, new computers)
```

---

## Updating

```bash
cd resume-tailor && git pull
```

Your profile folder is outside the repo, so an update never touches your evidence bank, config, or application history, and never conflicts with them. If an update adds a config key, the built-in default applies until you set it.

---

## Contributing

Issues and pull requests are welcome. Run the tests before opening a PR:

```bash
python3 -m unittest discover -s tests -v
```

They use a throwaway profile folder, need only the standard library, and skip the LaTeX-compiling tests if `pdflatex` isn't installed (CI runs them all). **The repo is public:** keep real names, employers and resume text out of issues, fixtures and examples.

---

## License

[MIT](LICENSE)
