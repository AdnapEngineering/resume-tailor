#!/usr/bin/env python3
"""Mechanical gates for a tailored resume variant (gates 3 and 4 in bullet-craft.md).

Reads your settings from your profile folder (~/.config/resume-tailor/, or
$RESUME_TAILOR_HOME): config.json and evidence-bank.md, both written by
init_profile.py. Your personal files never live inside the skill folder, so the
repo stays safe to share and to `git pull`.

Usage:
  check_variant.py [VARIANT.tex] [--base BASE.tex] [--keywords KW.txt]
                   [--config CONFIG.json] [--no-compile | --source-only]
                   [--max-pages N] [--check-setup] [--compare ORIGINAL]

  --base         canonical base .tex (defaults to base_resume in config.json)
  --keywords     one JD keyword per line; each must appear in the extracted PDF text as a
                 whole term ("APIs" or "mentored" count for API or mentor; "JavaScript"
                 doesn't count for Java).
                 Lines starting with # are skipped; "# gap: X" records a JD keyword
                 with no evidence (a coverage gap; FAIL if the page claims it), "# ask: X" one that may be real
                 but unrecorded (a question for the candidate), "# drop: X" a base
                 figure the candidate approved leaving out, and the report lists each
  --config       path to config.json (default: <profile>/config.json)
  --no-compile   skip LaTeX (use the existing PDF next to the .tex, e.g. one compiled
                 in Overleaf and saved as <name>.pdf beside the .tex)
  --source-only  no LaTeX in this session: run only the checks that read the .tex
                 (wording, scope, metrics, spelling; keywords against the .tex text) and
                 list the PDF checks as NOT CHECKED. Compile elsewhere, put the PDF next
                 to the .tex, and rerun with --no-compile for the full gate
  --max-pages    maximum allowed PDF page count (overrides config.json max_pages)
  --compare      after converting a resume to LaTeX: list what differs between ORIGINAL (the
                 Word, PDF, text or .tex file it came from) and VARIANT.tex (default:
                 base_resume). For the user to go through; it never fails
  --check-setup  verify system tools (the LaTeX engine, pdfinfo, pdftotext), config.json,
                 base_resume, and how much of evidence-bank.md is still TODO

Exit code 0 = all hard gates pass, 1 = at least one FAIL (a --source-only pass says
"PASS (source only)": the PDF checks are still to run). WARN lines are for
judgment and don't fail the run. A WARN matching an accepted_warnings entry in
config.json prints as ACCEPTED, with the reason recorded there.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import init_profile  # noqa: E402  (reads employers, titles and dates in any layout)
from words import IRREGULAR, PRESENT, opens_with_verb  # noqa: E402

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
REPO_ROOT = os.path.dirname(SKILL_DIR)


def local_profile_dir():
    cwd = os.getcwd()
    try:
        in_repo = os.path.exists(os.path.join(REPO_ROOT, ".gitignore")) and (
            os.path.commonpath([os.path.realpath(cwd), REPO_ROOT]) == REPO_ROOT
        )
    except ValueError:
        in_repo = False
    return os.path.join(REPO_ROOT, ".resume-tailor") if in_repo else os.path.abspath(".resume-tailor")


def profile_dir():
    """Where the user's own files live: never inside the skill folder."""
    env = os.environ.get("RESUME_TAILOR_HOME")
    if env:
        return os.path.expanduser(env)
    loc = local_profile_dir()
    if os.path.exists(os.path.join(loc, "config.json")):
        return loc
    return os.path.expanduser("~/.config/resume-tailor")


def bank_path():
    return os.path.join(profile_dir(), "evidence-bank.md")


# Career-specific lists start empty: init_profile.py and the user fill them in.
DEFAULT_CONFIG = {
    "base_resume": "",
    "output_dir": "~/Documents/resumes",
    "variant_filename": "",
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
    "sentence_max_words": 0,  # 0: the defaults below
    "bullet_max_words": 0,
    "summary_max_words": 0,
    "excluded_companies": [],
    "forbidden_sections": [],
    "misspelled": [],
    "accepted_warnings": [],
}

MISSPELLED = [
    (r"\bGithub\b", "GitHub"),
    (r"\bGitlab\b", "GitLab"),
    (r"\bJavascript\b", "JavaScript"),
    (r"\bTypescript\b", "TypeScript"),
    (r"\bPagerduty\b", "PagerDuty"),
    (r"\bLaunch [Dd]arkly\b|\bLaunchdarkly\b", "LaunchDarkly"),
    (r"\bDynamo DB\b|\bDynamoDb\b", "DynamoDB"),
    (r"\bGraphql\b|\bGraphQl\b", "GraphQL"),
    (r"\bMixPanel\b", "Mixpanel"),
    (r"\bDataDog\b", "Datadog"),
    (r"\bPostgresql\b", "PostgreSQL"),
    (r"\bQuickbooks\b|\bQuick Books\b", "QuickBooks"),
    (r"\bHubspot\b", "HubSpot"),
    (r"\bLinkedin\b|\bLinked In\b", "LinkedIn"),
    (r"\bPowerpoint\b|\bPower Point\b", "PowerPoint"),
    (r"\bSales[Ff]orce\.com\b|\bSalesForce\b", "Salesforce"),
    (r"\bYoutube\b", "YouTube"),
    (r"\bWordpress\b", "WordPress"),
    (r"\bAutocad\b|\bAuto CAD\b", "AutoCAD"),
    (r"\bServsafe\b|\bServeSafe\b", "ServSafe"),
]

BANLIST = [
    "spearheaded", "spearheading", "leveraged", "leverage", "leveraging",
    "utilized", "utilize", "utilizing", "responsible for",
    "seamless", "seamlessly", "robust", "cutting-edge", "cutting edge", "passionate",
    "world-class", "synergy", "synergies", "proven track record", "results-driven",
    "dynamic", "innovative", "best-in-class", "drove impact", "move the needle",
]
# Terms of art that contain a banned word: the literal meaning, not the buzzword.
# Anything else a field uses literally goes in banlist_allow in config.json.
BANLIST_LITERAL = re.compile(
    r"\bleveraged\s+(?:buy-?outs?|finance|loans?|lending|recapitali[sz]ations?|etfs?)\b"
    r"|\b(?:operating|financial|net)\s+leverage\b|\bleverage\s+(?:ratios?|covenants?)\b"
    r"|\bdynamic\s+(?:pricing|programming|range|scheduling)\b"
    r"|\brobust\s+(?:standard\s+errors?|regressions?|statistics|optimi[sz]ation|control)\b",
    re.I,
)
# Density WARNs (never hard FAILs so existing base resumes don't unexpectedly break).
# The defaults; sentence_max_words, bullet_max_words and summary_max_words in config.json override them.
SENTENCE_MAX_WORDS = 45
BULLET_MAX_WORDS = 60
SUMMARY_MAX_WORDS = 75

HEADINGS = re.compile(
    r"^\s*(summary|professional summary|core competencies|professional experience|"
    r"experience|work experience|technical proficiencies|technical skills|skills|"
    r"education|projects|certifications|licenses(?: & certifications)?|publications|"
    r"awards|volunteer(?: experience)?|clinical experience|leadership)\s*$",
    re.I,
)
METRIC = re.compile(
    r"(?:p\d{2}\s*[A-Za-z]*\s*[−-]\s*\d+(?:\.\d+)?\s*s)"          # p99 −0.5s
    r"|(?:~?\d+(?:\.\d+)?\s*\\?%\s*(?:→|\\to|\$\\rightarrow\$|->)\s*~?\d+(?:\.\d+)?\s*\\?%)"  # 40%→80%
    r"|(?:\d+(?:\.\d+)?\s*\\?%\s+above\s+target)"                # 40% above target
    r"|(?:~?\d+(?:\.\d+)?s\b)"                                   # ~1s
    r"|(?:~?\d+\s+weekly)"                                        # ~3 weekly tickets
    r"|(?:\d+[–-]\d+-minute)"                                     # 5–10-minute
    r"|(?:\d+[–-]\d+\s+(?:minutes|hours))"                         # 10–15 minutes, 2–3 hours
    r"|(?:~?\d+-hour)"                                           # ~2-hour
    r"|(?:\d+-(?:day|week|month|year|quarter))"                   # 20-month schedule
    r"|(?:\d+(?:\.\d+)?\s+to\s+\d+(?:\.\d+)?\s+(?:days|weeks|months|years|hours|minutes|procedures|engineers|people|sites|teams))"  # 11 to 7 months
    r"|(?:~?\d+\+?\s+(?:years?|yrs)\b)"                          # 8 years, 10+ years (a summary's years claim)
    r"|(?:team\s+of\s+\d+)"                                     # (team of 4)
    r"|(?:\d+-team)"                                             # 6-team department
    r"|(?:sub-\d+-minute)"                                       # sub-30-minute
    r"|(?:\d+-(?:engineer|person|people|member|bed|store|site|seat|state|country)s?)"  # 10-person team
    r"|(?:~?\\?[$€£¥₹]\s?\d+(?:[.,]\d+)*\s?(?:(?:[KkMmB]|MM|mm|bn)\b|million|billion)?\+?)"  # $4.2M+, \$1.2 million, €3m
    r"|(?:(?<![\w.,])(?!40[13][KkBb]\b)~?\d+(?:[.,]\d+)*(?:(?:[KkMB]|MM|bn)\b|\s(?:thousand|million|billion)\b)\+?)"  # 40M+, 10k, 3 million
    r"|(?:(?<![\w.,])~?\d+(?:\.\d+)?\s?(?:ms|µs|KB|MB|GB|TB|PB)\b)"      # 850ms, 4TB
    r"|(?:(?<![\w.,])~?\d+(?:\.\d+)?(?:x\b|×))"                           # 2.3x
    r"|(?:(?<![\w.,])~?\d+(?:\.\d+)?\+?(?:-|\s+(?:business\s+)?)(?:second|minute|hour|day|week|month|quarter)s?\b)"  # 12 hours, 15-minute
    r"|(?:\b1:(?!1\b|\d+\s?[ap]\.?m)\d+)"                      # 1:4 nurse-to-patient ratio
    r"|(?:GPA:?\s*\d\.\d+)|(?:\d\.\d+\s*GPA)"                 # GPA 3.8
    r"|(?:~?\d{1,3}(?:,\d{3})+\+?)"                              # 4,000+
    r"|(?:~?\d+(?:\.\d+)?\+?\s*\\?%)"                            # 45%, ~30%
    r"|(?:\d+\+(?:/wk)?)"                                        # 500+/wk
)
# A plain count (14 services, 6 queries, 22 suppliers, ranked 1st, #2). Letters, slashes, dots and hyphens
# on either side make it part of a name or a date instead (S3, HL7, 24/7, 06/2019, Sev-2, 510(k), 7 a.m.).
COUNT = re.compile(
    r"(?<![\w.,:/$€£¥₹–-])#?\d+(?:[.,]\d+)*(?:st|nd|rd|th)?\+?"
    r"(?![\w%(/:]|[.,]\d|\s?[ap]\.?m\b|[- ]party\b)"
)
# lowercase words that number a thing rather than count it: level 2, grade 5, phase 3
NUMBERED = {"class", "form", "grade", "grades", "level", "levels", "part", "phase", "priority", "room", "section",
            "series", "severity", "stage", "step", "tier", "title", "type", "unit", "version"}
ASCII_DATES = re.compile(
    r"\b(?:19|20)\d\d\s*[–—]|[–—]\s*(?:\d\d/)?(?:(?:19|20)\d\d\b|Present\b)",
    re.I,
)
# "May 2022 – Present": a month-name range with an en-dash, as many LaTeX resumes print it
_MONTH = (r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sept?(?:ember)?"
          r"|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?")
MONTH_RANGE = re.compile(rf"\b{_MONTH}\s+(?:19|20)\d\d\s*–\s*(?:{_MONTH}\s+(?:19|20)\d\d|Present|Current)\b", re.I)
# a role that is still running: "04/2023 - Present", "since 2021"
CURRENT_ROLE = re.compile(
    r"(?:[-–—]|\bto)\s*(?:present|current|now|ongoing|today)\b|\bsince\s+(?:[a-z]+\.?\s+|\d\d/)?(?:19|20)\d\d\b", re.I)
# a role's date range as printed (06/2019 - 04/2021, 2019 - Present): marks a role header line
DATE_RANGE = re.compile(r"\b(?:\d\d/)?(?:19|20)\d\d\s*[-–—]\s*(?:(?:\d\d/)?(?:19|20)\d\d\b|Present\b)", re.I)
PROCESS_END = re.compile(
    r"(?:partner(?:ed|ing) with|collaborat\w+ with|in Scrum sprints)[^;.]{0,70}\.?\s*$",
    re.I,
)

results = []
accepted = []  # (regex, reason) from config accepted_warnings


def set_accepted(cfg):
    """WARNs the user has reviewed on their base and accepted as part of their
    layout (e.g. a role line set as pills a check can't isolate). They print
    as ACCEPTED with the reason, so they stay visible without crying wolf on
    every run. A FAIL is never accepted."""
    for item in cfg.get("accepted_warnings") or []:
        if isinstance(item, dict) and item.get("pattern") and item.get("reason"):
            accepted.append((item["pattern"], item["reason"]))
        else:
            record("WARN", "setup", f"accepted_warnings entry needs a pattern and a reason: {item}")


def record(level, gate, msg):
    results.append((level, gate, msg))


def load_config(explicit_path=None):
    cfg = dict(DEFAULT_CONFIG)
    candidates = [
        explicit_path,
        os.environ.get("RESUME_TAILOR_CONFIG"),
        os.path.join(profile_dir(), "config.json"),
        os.path.join(SKILL_DIR, "config.json"),  # older installs kept it in the skill folder
    ]
    loaded_from = None
    for p in candidates:
        if p and os.path.exists(os.path.expanduser(p)):
            loaded_from = os.path.expanduser(p)
            with open(loaded_from, encoding="utf-8") as f:
                user_cfg = json.load(f)
            cfg.update({k: v for k, v in user_cfg.items() if not k.startswith("_")})
            break
    old_tpl = os.path.join(REPO_ROOT, "templates") + os.sep
    base_exp = os.path.expanduser(cfg.get("base_resume") or "")
    if base_exp.startswith(old_tpl) and not os.path.exists(base_exp):
        moved = os.path.join(SKILL_DIR, "templates", base_exp[len(old_tpl):])
        if os.path.exists(moved):
            cfg["base_resume"] = moved
    cfg["_loaded_from"] = loaded_from
    return cfg


def compile_word_list_regex(words):
    cleaned = [w.strip() for w in (words or []) if w and w.strip()]
    if not cleaned:
        return None
    escaped = "|".join(re.escape(w) for w in cleaned)
    return re.compile(rf"\b({escaped})\b", re.I)


# .sty name -> TeX Live package that ships it, where they differ (for tlmgr)
TLMGR_NAME = {"graphicx": "graphics", "tabularx": "tools", "calc": "tools", "array": "tools",
              "charter": "psnfss", "mathptmx": "psnfss", "helvet": "psnfss", "palatino": "psnfss"}
BUILTIN_STY = {"fontenc", "inputenc", "luainputenc"}


def check_latex_packages(tex):
    """Every \\usepackage the resume loads must be installed: the most common
    first-run failure, and pdflatex's own error for it is hard to read."""
    if not shutil.which("kpsewhich"):
        return
    names = []
    for group in re.findall(r"^[^%\n]*\\usepackage(?:\[[^\]]*\])?\{([^}]*)\}", tex, re.M):
        names += [n.strip() for n in group.split(",") if n.strip()]
    missing = []
    for n in dict.fromkeys(names):
        if n in BUILTIN_STY:
            continue
        r = subprocess.run(["kpsewhich", n + ".sty"], capture_output=True, text=True)
        if not r.stdout.strip():
            missing.append(n)
    if missing:
        pkgs = " ".join(dict.fromkeys(TLMGR_NAME.get(n, n) for n in missing))
        record("FAIL", "setup", f"LaTeX package(s) not installed: {', '.join(missing)}. "
                                f"TinyTeX/TeX Live: tlmgr install {pkgs} (MiKTeX installs them on first compile; "
                                f"Debian/Ubuntu: texlive-latex-extra texlive-fonts-recommended)")
    else:
        record("PASS", "setup", f"all {len(set(names))} LaTeX packages the base resume loads are installed")


def check_setup(cfg):
    print("=== resume-tailor setup check ===")
    print(f"profile folder: {profile_dir()}")
    fix = "run: python3 scripts/init_profile.py --resume /path/to/Your_Name_Resume.tex"
    cfg_path = cfg.get("_loaded_from")
    if cfg_path:
        record("PASS", "setup", f"config loaded from {cfg_path}")
        if os.path.dirname(cfg_path) == SKILL_DIR:
            record("WARN", "setup", f"config.json is inside the skill folder; move it to {profile_dir()} "
                                    "so it can't be committed with the repo")
    else:
        record("FAIL", "setup", f"no config.json in {profile_dir()}; {fix}")

    base = os.path.expanduser(cfg.get("base_resume") or "")
    base_src = open(base, encoding="utf-8").read() if base and os.path.exists(base) else ""
    engine = latex_engine(base_src, os.path.dirname(base), cfg)
    for tool in (engine, "pdfinfo", "pdftotext"):
        found = shutil.which(tool)
        record(
            "PASS" if found else "FAIL",
            "setup",
            f"{tool}: {found}" if found else f"{tool} not found on PATH (run setup.sh / setup.ps1 from the repo, "
                                             "or see docs/install.md there; with no way to install here, gate with "
                                             "--source-only and compile in Overleaf)",
        )

    if base_src:
        record("PASS", "setup", f"base_resume found: {base}")
        check_latex_packages(base_src)
    else:
        record("FAIL", "setup", f"base_resume not found at '{base}' (set base_resume in config.json)")

    bank = bank_path()
    if os.path.exists(bank):
        txt = open(bank, encoding="utf-8").read()
        todo = len(re.findall(r"\(TODO\b", txt))
        claims = len(re.findall(r"\*\*Claim:\*\*", txt))
        if todo:
            record("WARN", "setup", f"evidence-bank.md has {todo} TODO note(s) across {claims} claim(s): "
                                    "fill in each Ceiling / Do not write so the skill can't overclaim "
                                    "(ask your agent to interview you through it)")
        else:
            record("PASS", "setup", f"evidence-bank.md: {claims} claim(s), no TODOs left")
    else:
        record("FAIL", "setup", f"no evidence bank at {bank}; {fix}")

    return report("tailoring")


def strip_comments(tex):
    return "\n".join(re.sub(r"(?<!\\)%.*$", "", ln) for ln in tex.splitlines())


def body_of(tex):
    tex = strip_comments(tex)
    m = re.search(r"\\begin\{document\}(.*)\\end\{document\}", tex, re.S)
    return m.group(1) if m else tex


def bullet_macros(src):
    """Commands the preamble defines around \\item (e.g. Jake's \\resumeItem),
    so bullets are found in any LaTeX layout, not only the template's."""
    names = set()
    for m in re.finditer(r"\\(?:re)?newcommand\*?\{?\\(\w+)\}?(?:\[\d\])?(?:\[[^\]]*\])?\{", src):
        depth, i = 1, m.end()
        while i < len(src) and depth:
            depth += {"{": 1, "}": -1}.get(src[i], 0)
            i += 1
        defn = src[m.end():i]
        # a bullet wraps \item; a job heading (\resumeSubheading) wraps \item around a table
        if re.search(r"\\item\b", defn) and not re.search(r"tabular|\\textbf\{#", defn):
            names.add(m.group(1))
    return sorted(names)


def label_macros(src):
    """One-argument commands the preamble defines with bold text in them
    (e.g. \\lbl{Growth:}), so a bullet's bold label is found in any layout,
    not only as the template's {\\bfseries Label:}."""
    names = set()
    for m in re.finditer(r"\\(?:re)?newcommand\*?\{?\\(\w+)\}?\[1\]\{", src):
        depth, i = 1, m.end()
        while i < len(src) and depth:
            depth += {"{": 1, "}": -1}.get(src[i], 0)
            i += 1
        if re.search(r"\\bfseries|\\textbf|\\fontseries", src[m.end():i]):
            names.add(m.group(1))
    return sorted(names)


def label_re(macros=()):
    """A bold label at the start of a bullet: {\\bfseries X}, or \\textbf{X:} or
    a bold command around 'X:' (the colon keeps a bolded opening verb a verb)."""
    alts = [r"\{\\bfseries\s*([^{}]*)\}", r"\\textbf\{([^{}]*:)\}"]
    alts += [rf"\\{re.escape(n)}\{{([^{{}}]*:)\}}" for n in macros]
    return re.compile(r"^\s*(?:" + "|".join(alts) + r")\s*", re.S)


def role_items(body, macros=()):
    """[(bullet, under a role that is still running)]. The dates between two bullet
    lists belong to the roles the next list describes (stacked titles share one list)."""
    alts = [r"\\item\b"] + [rf"\\{re.escape(n)}\b" for n in macros]
    parts = re.split("|".join(alts), body)
    ends = r"\\end\{itemize\}|\\begin\{itemize\}|\\resumeItemListEnd|\\resumeItemListStart"
    current = bool(CURRENT_ROLE.search(last_section(parts[0])))
    out = []
    for part in parts[1:]:
        cut = re.search(ends, part)
        p = (part[:cut.start()] if cut else part).strip()
        if p.startswith("{") and p.endswith("}"):
            p = p[1:-1]  # \resumeItem{...}
        p = " ".join(p.split())
        if p and not re.fullmatch(r"\[[^\]]*\]", p):
            out.append((p, current))
        # dates sit after a list that ends, or in an \item that opens a list of its own
        header = "" if not cut else part[:cut.start()] if re.search(r"begin|Start", cut.group(0)) else part[cut.end():]
        if re.search(r"(?:19|20)\d\d", header) or re.search(r"\\\w*section", header):
            current = bool(CURRENT_ROLE.search(last_section(header)))
    return out


def last_section(tex):
    """What follows the last section heading: an Education date says nothing about the next section's bullets."""
    return re.split(r"\\(?:\w*section\*?|sectionhead)\{[^}]*\}", tex)[-1]


def items_of(body, macros=()):
    return [it for it, _ in role_items(body, macros)]


SUMMARY_HEAD = re.compile(
    r"\\\w*section\*?\{\s*(?:professional\s+|career\s+)?(?:summary|profile|about(?: me)?|overview)\s*\}"
    r"(.*?)(?=\\\w*section\*?\{|\\end\{document\}|$)", re.I | re.S)


LIST_SECTION = re.compile(
    r"\b(?:education|certifications?|licen[cs]es?|training|professional\s+development|awards?|honou?rs"
    r"|publications?|patents?|presentations?|skills|proficienc(?:y|ies)|competenc(?:y|ies)|languages|interests"
    r"|affiliations?|memberships?|course(?:work|s))\b",
    re.I)


# A personal, side or course project is where a skills_only tool may be named in a line;
# client and work projects are work experience under another heading.
PROJECT_SECTION = re.compile(r"^(?!.*\b(?:client|consulting|professional|work)\b).*\bprojects?\b", re.I)


def without_sections(body, heading_re):
    """The body minus every section whose heading matches."""
    chunks = re.split(r"(\\(?:\w*section\*?|sectionhead)\{[^}]*\})", body)
    keep = [chunks[0]]
    for i in range(1, len(chunks), 2):
        if not heading_re.search(chunks[i][chunks[i].index("{") + 1:-1]):
            keep += [chunks[i], chunks[i + 1]]
    return "".join(keep)


def accomplishment_body(body):
    """The body without list sections (Education, Certifications, Professional Development,
    Awards, Skills...), whose bullets are names of things, not sentences to shape-check."""
    return without_sections(body, LIST_SECTION)


def summary_of(body):
    has_role = init_profile.role_heading(body)
    m = has_role and re.search(r"\\sectionhead\{[^}]*\}.*?\\endgroup(.*?)\\sectionhead", body, re.S)
    if not m:
        m = SUMMARY_HEAD.search(body)  # any layout with a Summary/Profile section
    if m:
        raw = m.group(1)
    elif not has_role and "\\sectionhead{" in body:
        raw = init_profile.opening_summary(body)
    else:
        return ""
    # drop layout commands and a heading ahead of the text (\vspace{2pt}, \summaryhead{Executive Summary})
    layout = (r"vspace\*?|\w*head|noindent|par|medskip|smallskip|bigskip|raggedright|centering"
              r"|small|footnotesize|normalsize|selectfont|fontsize|color")
    text = re.sub(r"^(?:\s*\{|\s*\\(?:" + layout + r")\b(?:\{[^}]*\})*)+", "", raw)
    return " ".join(text.split())


SKILLS_HEAD = re.compile(r"\b(?:skills?|proficienc(?:y|ies)|competenc(?:y|ies)|technologies|tools)\b", re.I)
# honest qualifiers bullet-craft.md asks for ("Rust (personal projects)"): not skills themselves
SKILL_QUALIFIER = re.compile(
    r"^(?:coursework|personal projects?|side projects?|conversational|basic|familiar|exposure|learning"
    r"|in progress|working knowledge|fluent|native|beginner|intermediate|advanced)$", re.I)


def skills_section(body):
    """The text under every skills heading (Skills, Technical Proficiencies, Core
    Competencies, Skills & Tools...), up to the next heading or column switch.
    The \\sectionhead with the role line is never a section."""
    chunks = re.split(r"(\\(?:\w*section\*?|sectionhead)\{[^}]*\})", body)
    out, role_seen = [], not init_profile.role_heading(body)
    for i in range(1, len(chunks), 2):
        if chunks[i].startswith("\\sectionhead") and not role_seen:
            role_seen = True
            continue
        if SKILLS_HEAD.search(chunks[i]):
            out.append(re.split(r"\\switchcolumn|\\end\{paracol\}", chunks[i + 1])[0])
    return "\n".join(out)


def drop_cmds(s, names):
    """Remove each \\name and the {...} / [...] groups that follow it (brace-balanced)."""
    out, i = [], 0
    pat = re.compile(r"\\(?:" + "|".join(names) + r")\b\*?")
    while True:
        m = pat.search(s, i)
        if not m:
            out.append(s[i:])
            return "".join(out)
        out.append(s[i:m.start()])
        j = m.end()
        while True:
            k = j
            while k < len(s) and s[k] in " \t":
                k += 1
            if k >= len(s) or s[k] not in "{[":
                break
            opener, closer = s[k], "}" if s[k] == "{" else "]"
            depth = 0
            while k < len(s):
                depth += (s[k] == opener) - (s[k] == closer)
                k += 1
                if depth == 0:
                    break
            j = k
        i = j


def skill_atoms(seg):
    """Each skill named in a skills section: labels dropped, items split on commas
    (outside parentheses), and each parenthetical split into its own skills, so
    'AWS (EKS, S3)' gives AWS, EKS and S3."""
    s = seg.replace("\\&", "\x00")
    s = drop_cmds(s, ("begin", "end", "renewcommand", "fontsize", "vspace", "hspace", "setlength", "widthof"))
    s = re.sub(r"\{\\bfseries[^{}]*\}|\\textbf\{[^{}]*\}", "\n", s)       # bold row labels
    s = re.sub(r"\\[A-Za-z]+\*?\{[^{}]*\}\s*\{", "\n{", s)                  # \skillrow{Label}{items}
    s = re.sub(r"\$\\(?:cdot|vert|bullet)\$|\\textbullet|·|\|", ",", s)
    s = s.replace("\\\\", "\n")                                            # table row ends
    s = re.sub(r"\\[A-Za-z]+\*?", " ", s)
    s = re.sub(r"[{}$]", " ", s)
    atoms = []
    for row in s.split("\n"):
        row = row.split("&", 1)[1] if "&" in row else row                  # table label cell
        row = re.sub(r"^\s*[^,:()]{1,40}:", "", row)                       # "Languages: Go, Python"
        items, depth, cur = [], 0, ""
        for ch in row:
            depth += (ch == "(") - (ch == ")")
            if ch in ",;" and depth <= 0:
                items.append(cur)
                cur, depth = "", 0
            else:
                cur += ch
        items.append(cur)
        for it in items:
            inner = re.findall(r"\(([^()]*)\)", it)
            for a in [re.sub(r"\([^()]*\)", " ", it)] + [x for grp in inner for x in grp.split(",")]:
                a = " ".join(a.replace("\x00", "&").split()).strip(" .,;:-")
                if len(a) > 1 and re.search(r"[A-Za-z]", a) and not SKILL_QUALIFIER.match(a):
                    atoms.append(a)
    return list(dict.fromkeys(atoms))


def tex_words(s):
    """Lowercase words of a .tex or Markdown text, for finding a skill name in it."""
    s = s.replace("\\&", "&").replace("\\%", "%")
    s = re.sub(r"\\[A-Za-z]+\*?", " ", s)
    s = re.sub(r"[{}$*_`]", " ", s)
    return " ".join(s.split()).lower()


def mentions(text, phrase):
    rx = r"(?<![a-z0-9])" + r"\s+".join(re.escape(w) for w in phrase.lower().split()) + r"(?![a-z0-9])"
    return re.search(rx, text) is not None


def plain(s):
    s = re.sub(r"\\(textbf|textit|emph|texttt|href\{[^}]*\})\{([^}]*)\}", r"\2", s)
    return s


def metric_src(body):
    return (
        body.replace("\\til ", "~")
        .replace("\\til", "~")
        .replace("\\textasciitilde", "~")
        .replace("--", "–")
        .replace("$\\times$", "×")
        .replace("\\euro{}", "€").replace("\\texteuro{}", "€").replace("\\texteuro", "€")
        .replace("\\pounds{}", "£").replace("\\pounds", "£").replace("\\textsterling", "£")
    )


def norm_metric(m):
    m = m.replace("\\%", "%").replace("\\to", "→").replace("$\\rightarrow$", "→")
    m = m.replace("->", "→").replace("−", "-").replace("×", "x")
    return re.sub(r"\s+", "", m)


def units(tex):
    """Every figure that carries its own unit: 45%, $4.2M, 850ms, 40M+, 12 hours, 8 years, 4,000+."""
    return {norm_metric(x) for x in METRIC.findall(metric_src(tex))}


def counts(tex):
    """Plain counts in prose (14 services, 6 queries), without the numbers that name or
    date something: SOC 2, Python 3.12, Series 7, level 2, 2024."""
    t = METRIC.sub(lambda m: "\x00" * len(m.group(0)), metric_src(plain(tex)).replace("\\&", "&"))
    out = set()
    for m in COUNT.finditer(t):
        if re.fullmatch(r"(?:19|20)\d\d", m.group(0)):
            continue
        before = re.search(r"(?:(^|[.;:]\s+)|\s)[(\[\"“]*([^\s(\[\"“]+)\s+$",
                           " " + t[:m.start()] if m.start() < 300 else t[m.start() - 300:m.start()])  # near enough, and fast on a long bank
        if before:
            word = before.group(2)
            opens = before.group(1) is not None or not t[:m.start()].strip()[:-len(word)].strip()
            if word.lower() in NUMBERED or (word[:1].isupper() and not opens) or re.search(r"[A-Z].*[A-Z\d]", word):
                continue
        out.add(norm_metric(m.group(0)))
    return out


_TIME = r"(second|minute|hour|day|week|month|quarter|year)s?"


def atoms(metric):
    """The comparable parts of a figure, so a reworded one still matches: "40%→80%" and "from 40% to
    80%" both give 40% and 80%; "15-minute" and "15 minutes" both give 15minute."""
    m = metric.replace("–", "-").replace("yrs", "years")
    if "→" in m:
        return frozenset(m.split("→"))
    t = re.fullmatch(rf"(\d+(?:\.\d+)?)(?:to|-)(\d+(?:\.\d+)?)-?(?:business)?{_TIME}", m)
    if t:
        return frozenset((t.group(1) + t.group(3), t.group(2) + t.group(3)))
    t = re.fullmatch(rf"(~?\d+(?:\.\d+)?\+?)-?(?:business)?{_TIME}", m)
    return frozenset((t.group(1) + t.group(2),)) if t else frozenset((m,))


def atoms_of(metrics):
    return {a for m in metrics for a in atoms(m)}


def recorded(metric, known):
    """True when every part of a figure is in `known`. Recorded "~30%" or "500+" also covers
    "30%" and "500"; recorded "45%" never covers "5%"."""
    bare = {k.strip("~+") for k in known}
    return all(a in known or a in bare for a in atoms(metric))


STOPWORDS = {
    "the", "and", "for", "with", "from", "into", "across", "over", "that",
    "this", "through", "while", "using", "under", "between", "per", "was",
    "were", "all", "new", "two", "one", "its", "our",
}


def bullet_sig(it, strip_re):
    lm = strip_re.match(it)
    lbl = ""
    if lm:
        grp = next((g for g in lm.groups() if g is not None), "")
        lbl = " ".join(plain(grp).rstrip(":").lower().split())
    txt = plain(strip_re.sub("", it, count=1))
    words = {w for w in re.findall(r"[a-z]{3,}", txt.lower()) if w not in STOPWORDS}
    return lbl, words


_QUOTED = r'(?:"[^"]+"|\u201c[^\u201d]+\u201d|`[^`]+`)'
# '"managed the team"; write "led the cutover" instead': the second phrase is the approved wording
APPROVED_WORDING = re.compile(
    r"""([;:,.(\u2013\u2014]["\u201d`]?|\s--?)\s*(?:(?:instead|but|just|only),?\s+)?(?:write|use|say|prefer|keep)\b"""
    rf"(?:\s+(?:instead|only|just|it as|the|plain))*:?\s*{_QUOTED}(?:\s*(?:,|,?\s*or)\s*{_QUOTED}(?=\s*(?:instead|[.;)]|$)))*"
    rf"|(?:\u2192|->)\s*{_QUOTED}",
    re.I,
)


def parse_evidence_bank(path):
    """Return (positive_evidence_text, quoted_do_not_write_phrases).
    On a Do-not-write line, a phrase offered as the replacement ('; write "X"') isn't forbidden.
    Excludes Do-not-write lines, Off-surface, Open metric gaps, exclusions, and
    *(TODO...)* placeholders from positive evidence text so forbidden or missing
    figures are never whitelisted as verified metrics."""
    if not path or not os.path.exists(path):
        return "", []
    raw = open(path, encoding="utf-8").read()
    raw = re.sub(r"<!--.*?-->", "", raw, flags=re.S)
    raw = re.sub(r"\*\((?:TODO|Skills|Tools|Employers|List any|Add verified|fill in).*?\)\*", "", raw, flags=re.S)

    forbidden = []
    pos_lines = []
    in_dnw = False
    dnw_buf = []
    skip_sec = False

    def flush_dnw():
        nonlocal dnw_buf
        if not dnw_buf:
            return
        joined = " ".join(" ".join(dnw_buf).split())
        dnw_buf = []
        joined = APPROVED_WORDING.sub(lambda m: (m.group(1) or "") + " ", joined)
        for m in re.finditer(r'"([^"]+)"|\u201c([^\u201d]+)\u201d|`([^`]+)`', joined):
            phrase = next(g for g in m.groups() if g is not None).strip().rstrip(".,;:")
            if len(phrase) >= 3:
                forbidden.append(phrase)

    for ln in raw.splitlines():
        s = ln.strip()
        if re.match(r"^#{1,4}\s+", s):
            flush_dnw()
            in_dnw = False
            skip_sec = bool(re.search(r"\bOff-surface\b|\bOpen metric gaps\b|\bexclusions\b", s, re.I))
            if not skip_sec:
                pos_lines.append(ln)
            continue
        if s == "---":
            flush_dnw()
            in_dnw = False
            skip_sec = False
            continue
        dm = re.match(r"^-\s*\*\*Do not write:?\*\*\s*(.*)", s, re.I)
        if dm:
            flush_dnw()
            in_dnw = True
            if dm.group(1):
                dnw_buf.append(dm.group(1))
            continue
        if in_dnw:
            if not s or re.match(r"^-\s*\*\*|^\*\*[^*]+\*\*\s*$|^[-*]\s+", s):
                flush_dnw()
                in_dnw = False
            else:
                dnw_buf.append(s)
                continue
        if not skip_sec:
            pos_lines.append(ln)
    flush_dnw()
    deduped = list(dict.fromkeys(forbidden))
    return "\n".join(pos_lines), deduped


# A word ending a JD keyword may take an inflection ("API" -> "APIs", "mentor" -> "mentoring") or a
# version ("HTML" -> "HTML5", "Python" -> "Python 3.12" reads as Python), but it may not run into a
# longer word: "Java" is not in "JavaScript", "React" is not in "reactive".
KEYWORD_SUFFIX = r"(?:\d+(?:\.\d+)*|s|es|d|ed|ing|er|ers)?"


def keyword_extracts(keyword, flat):
    """True when a JD keyword appears in flattened PDF text as a whole term (hyphens ignored on both sides)."""
    kw = keyword.lower().replace("-", "")
    lead = r"(?<![a-z0-9])" if kw[:1].isalnum() else ""
    tail = KEYWORD_SUFFIX + r"(?![a-z0-9])" if kw[-1:].isalnum() else ""
    return re.search(lead + re.escape(kw) + tail, flat) is not None


def gap_terms(gap):
    """(terms, plain): the terms a '# gap:' line names, and whether it is one bare term. A note or a
    list ("Spanish (fluent)", "Go / Rust") may mean less than the term itself, so it isn't plain."""
    named = re.split(r"\s*[(;\u2013\u2014]|\s+-+\s", gap, maxsplit=1)[0]
    terms = [s.strip().rstrip(".,:") for s in re.split(r"\s+/\s+|,\s+|\s+or\s+", named)]
    return [s for s in terms if s], gap.strip() == named.strip() and len(terms) == 1


def on_page(term, page):
    """True when a term is on the page as a whole. A one-word name keeps its case, so the language
    Go isn't found in "go live"."""
    rx = r"[-\s]+".join(re.escape(w) for w in re.split(r"[-\s]+", term) if w)
    exact = " " not in term and term != term.lower()
    return re.search(rf"(?<![A-Za-z0-9]){rx}s?(?![A-Za-z0-9+#])", page, 0 if exact else re.I) is not None


def page_words(body):
    return " ".join(plain(body).replace("\\", "").split())


# The verb ladder in bullet-craft.md ("The verb ceiling"), weakest first. A verb that isn't listed
# ("ran", "cut", "wrote") says the candidate did the work, like "built". "Managed" sits on top
# because it claims direct reports, which leading a project doesn't.
DID_THE_WORK = 3
VERB_LADDER = [
    (1, "contributed contributing contribute assisted assisting assist helped helping help participated participating participate"),
    (2, "supported supporting support"),
    (3, "built building build implemented implementing implement delivered delivering deliver"),
    (4, "owned owning own"),
    (5, "led leading lead headed heading head directed directing direct"),
    (6, "designed designing design created creating create architected architecting architect"),
    (7, "managed managing manage supervised supervising supervise oversaw overseeing oversee"),
]
VERB_RANK = {w: rank for rank, words in VERB_LADDER for w in words.split()}
VERB_FAMILY = {w: words.split()[i // 3 * 3] for _, words in VERB_LADDER for i, w in enumerate(words.split())}
# Where a bullet says what the candidate did: its opening, a new sentence or clause, or "by leading".
# "led by", "designed for" and "managed services" say something else.
CLAIM_VERB = re.compile(
    r"(?:^|[.;,:]\s+(?:and\s+|then\s+)?|\b(?:and|by|while|then)\s+)(" + "|".join(sorted(VERB_RANK, key=len, reverse=True))
    + r")\b(?!-)(?!\s+(?:by|services?|care)\b)", re.I)
# "(team led by the sales manager)": someone else's part in the work
CREDIT = re.compile(r"\b(?:led|owned|run|managed|headed|directed|overseen|designed)\s+by\s+(?:the|a|an|our|my|another)\s+[\w' -]+", re.I)


def one_line(tex):
    return " ".join(plain(tex).split())


def claim_verbs(text):
    """The ladder verbs a bullet claims for the candidate: (base form, rank, the next few words)."""
    t = one_line(text)
    out = []
    for m in CLAIM_VERB.finditer(t):
        verb = m.group(1).lower()
        bare = verb != VERB_FAMILY[verb] and not verb.endswith("ing")
        if bare and re.match(r"\s*(?:[,;.)]|$|(?:and|or|in|on|at|for|to|with|teams?|partners?|leads?|leaders?)\b)", t[m.end():]):
            continue  # "partnered with product, design, and marketing": a function, not something they did
        after = [w for w in re.findall(r"[a-z]{3,}", t[m.end():].lower()) if w not in STOPWORDS][:4]
        out.append((VERB_FAMILY[verb], VERB_RANK[verb], set(after)))
    return out


def stronger_verb(base, variant, base_bullets=()):
    """(old verb, new verb) when a rewritten bullet claims a bigger part in the work than its base
    bullet does, else None. A verb the base bullet already uses isn't an upgrade, and neither is a
    clause moved in from another base bullet that uses the same verb for the same work."""
    # "led by the manager" and "(director-led)" are other people's verbs, not ones the bullet already uses
    own = re.sub(r"\b\w+ by (?:the|a|an|our|my|another)\b|-led\b", " ", one_line(base).lower())
    used = {VERB_FAMILY.get(w, w) for w in re.findall(r"[a-z]+", own)}
    b_open, v_open = (next(iter(re.findall(r"[A-Za-z]+", one_line(t))), "").lower() for t in (base, variant))
    b_rank = max([VERB_RANK.get(b_open, DID_THE_WORK), *(rank for _, rank, _ in claim_verbs(base))])
    claims = claim_verbs(variant)
    if v_open not in VERB_RANK:
        claims.append((v_open, DID_THE_WORK, set()))
    elsewhere = [c for t in base_bullets for c in claim_verbs(t)]
    up = [(rank, verb) for verb, rank, after in claims
          if rank > b_rank and verb not in used
          and not any(verb == v and len(after & words) >= 2 for v, _, words in elsewhere)]
    return (b_open, max(up)[1]) if up else None


# ---- facts a tailored resume may never change: who, where, what title, when, and which credentials ----
def norm_fact(s, spelled_out=True):
    """Lowercase words and numbers only, so markup and punctuation don't count as a change. With
    spelled_out, RN and Registered Nurse read the same."""
    s = re.sub(r"\\(?:hfill|quad|qquad|par|newline)\b|\\\\|\$\\[A-Za-z]+\$|\\,", " ", plain(s)).replace("\\&", " and ").replace("&", " and ")
    s = re.sub(r"(?<=\b[A-Za-z])\.(?=[A-Za-z]\b|\s|,|$)", "", re.sub(r"\\[A-Za-z]+\*?", " ", s))  # B.S. -> BS
    s = re.sub(r"[^a-z0-9+#]+", " ", s.lower()).strip()
    return " ".join(SAME_CREDENTIAL.get(w, w) if spelled_out else w for w in s.split())


# One credential, two spellings: both read as the long form.
SAME_CREDENTIAL = {
    "rn": "registered nurse", "lpn": "licensed practical nurse", "cna": "certified nursing assistant",
    "bsn": "bachelor of science in nursing", "msn": "master of science in nursing",
    "bs": "bachelor of science", "ms": "master of science", "bsc": "bachelor of science", "ba": "bachelor of arts",
    "mba": "master of business administration", "msc": "master of science", "phd": "doctor of philosophy",
    "cpa": "certified public accountant", "pmp": "project management professional", "bachelors": "bachelor",
    "bachelor's": "bachelor", "masters": "master",
}


def has_fact(text, fact):
    """True when a normalized fact is in a normalized text as whole words."""
    return bool(fact) and f" {fact} " in f" {text} "


_MON = {m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}


def date_points(s):
    """The ends of a date range as (year, month or None), or "now": "Mar 2021 – Present" and
    "03/2021 - Present" are the same dates."""
    out = []
    for m in re.finditer(r"(?:\b([a-z]{3})[a-z]*\.?\s+|\b(\d{1,2})/)?\b((?:19|20)\d\d)\b|\b(present|current|now|ongoing|today)\b",
                         s, re.I):
        if m.group(4):
            out.append("now")
        else:
            mon = _MON.get((m.group(1) or "").lower()) or (int(m.group(2)) if m.group(2) else None)
            out.append((int(m.group(3)), mon))
    return tuple(out)


def same_dates(new, old):
    """A variant may leave a month out, never change or add one."""
    return len(new) == len(old) and all(
        n == o or ("now" not in (n, o) and n[0] == o[0] and n[1] is None) for n, o in zip(new, old))


def jobs_of(path, body):
    """[(employer, title, title without its team or unit, dates)] as printed, in any layout."""
    if "\\company{" in body:
        out = []
        parts = re.split(r"\\company\{([^}]*)\}\{[^}]*\}", body)
        for name, content in zip(parts[1::2], parts[2::2]):
            content = re.split(r"\\(?:\w*section\*?|sectionhead)\{", content)[0]  # a Projects section isn't this employer's
            roles = re.findall(r"\\roleline\{([^}]*)\}\{([^}]*)\}\{([^}]*)\}", content) or [("", "", "")]
            out += [(name, a + b, a, d) for a, b, d in roles]
        return out
    # the any-format reader is a heuristic: only a header it found dates in is surely a job
    parsed, _ = init_profile.read_any(path)
    return [(c["name"], t, t, d) for c in parsed["companies"] for t, d in c["roles"] if d]


def no_note(s):
    """A job header without its bracketed notes: "BILL (continued)" is BILL."""
    return re.sub(r"\s*\([^()]*\)", "", s)


def changed_jobs(jobs, base_jobs, base_text):
    """(what the variant's job headers say that the base's don't, bracketed notes the base doesn't have)."""
    out, notes = [], []
    key = lambda t: norm_fact(no_note(t))
    for name, title, short, dates in jobs:
        notes += [n for n in re.findall(r"\(([^()]*)\)", one_line(name + " " + title)) if not has_fact(base_text, norm_fact(n))]
        same = [j for j in base_jobs if key(j[0]) == key(name)]
        if not same:
            out.append(f"employer '{one_line(name)}'")
            continue
        # the title itself has to be one the base gives; the team or unit after it may be cut, or anything the base says
        extra = [norm_fact(p) for p in no_note(title[len(short):]).split(",")]
        held = [j for j in same if key(title) in (key(j[1]), key(j[2]))
                or (key(short) == key(j[2]) and all(has_fact(base_text, p) for p in extra if p))]
        if not held:
            out.append(f"job title '{one_line(title)}' at {one_line(name)}")
        elif not any(same_dates(date_points(dates), date_points(j[3])) for j in held):
            out.append(f"dates '{one_line(dates)}' for {one_line(title).strip(' ,')} at {one_line(name)} "
                       f"(your base says '{one_line(held[0][3])}')")
    return out, list(dict.fromkeys(n for n in notes if n.strip().lower() not in ("continued", "cont.", "remote", "hybrid")))


EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE = re.compile(r"(?<![\w/.-])(?:\+\d[\d\s().-]{7,}\d|\(?\d{3}\)?[\s.-]*\d{3}[\s.-]*\d{4})(?![\w/])")


def contact_of(src, body):
    """(name, emails, phone numbers) a resume prints. The name is the one that opens pdftitle."""
    t = re.sub(r"\\href\{(?!mailto:|tel:)[^}]*\}", " ", body).replace("\\_", "_").replace("~", " ")
    pt = re.search(r"pdftitle=\{([^}]*)\}", strip_comments(src))
    name = re.split(r"\s*(?:---|—|\|)\s*", pt.group(1))[0] if pt else ""
    name = re.sub(r"\b(?:resume|r[ée]sum[ée]|cv|curriculum vitae)\b", "", name, flags=re.I).strip(" ,-")
    phones = {re.sub(r"\D", "", p)[-10:] for p in PHONE.findall(t)}
    return name, {e.lower() for e in EMAIL.findall(t)}, phones


CREDENTIAL_LABEL = re.compile(r"\b(?:certifications?|licen[cs]es?|licensure|credentials?|registrations?)\b", re.I)
EDUCATION_LABEL = re.compile(r"\beducation\b|\bdegrees?\b|\bacademic\b", re.I)
# In an Education section: a degree, a school or a year. Anything else there is a detail, not a credential.
DEGREE = re.compile(
    r"\b(?:bachelor|master|doctor(?:ate)?|associate|diploma|degree|ged|juris|minor|major|certificate|b\.?s\.?c?|b\.?a|m\.?s\.?c?|m\.?a"
    r"|m\.?b\.?a|ph\.?d|j\.?d|m\.?d|bsn|msn|dnp|b\.?ed|m\.?ed|university|college|institute|school|academy)\b|\b(?:19|20)\d\d\b", re.I)
# Credential abbreviations that mean nothing else on a resume (so not MD, PE or MA).
CREDENTIAL_NAMES = re.compile(
    r"\b(?:RN|LPN|LVN|CNA|APRN|FNP-C|CCRN|CEN|PCCN|CNOR|OCN|BLS|ACLS|PALS|NRP|TNCC|NIHSS|EMT(?:-[BP])?|BSN|MSN|DNP|LCSW|LMSW|LMFT|LPC|BCBA"
    r"|CPA|CFA|CFP|CMA|EA|CIA|CISA|CISM|CISSP|CCNA|CCNP|CompTIA\s\w+\+|PMP|CAPM|CSM|CSPO|PMI-ACP|SHRM-S?CP|SPHR|PHR|PMHNP|PharmD|DPT|OTR/L"
    r"|MBA|Ph\.?D|Ed\.?D|CDL(?:-[ABC])?|OSHA[\s-](?:10|30)|EPA\s608|NATE|ServSafe|CPR|AWS\sCWI|LEED(?:\s(?:AP|GA))?|FINRA|Series\s(?:6|7|63|65|66))\b")
CREDENTIAL_CLAIM = re.compile(
    r"\b([A-Z][A-Za-z0-9+/]*)-\s*(?:(?:and|or)\s|,)[^.;]{0,30}-certified\b"                      # CCRN- and CEN-certified
    r"|\b([A-Z][A-Za-z0-9+/]*(?:\s[A-Z][A-Za-z0-9+/]*){0,3})[\s-](?:certified|certification|licensed?|licensure)\b"  # PMP certified
    r"|\b((?:Board[\s-])?(?:Certified|Licensed|Registered|Chartered)(?:\s(?:(?:in|of|and)\s)?[A-Z][\w/-]*)+)"  # Certified Welding Inspector
    r"|\b((?:certified|licensed|registered)\s(?:in|as)\s(?:an?\s)?[A-Z][\w-]*(?:\s[A-Z][\w-]*)*)")          # licensed in Oregon


def fact_lines(tex, commas=True):
    """The separate items of a credentials block: rows, bullets and the parts between | · ; and commas.
    A degree keeps its commas: "Bachelor of Science, Computer Engineering" is one fact."""
    s = re.sub(r"\\(?:begin|end)\{tabularx?\}(?:\{[^{}]*\})*(?:\{@.*$)?", "\n", tex, flags=re.M)
    s = re.sub(r"\\(?:vspace|hspace|fontsize|selectfont|begin|end|renewcommand|begingroup|endgroup|centering)\b\*?(?:\{[^{}]*\}|\[[^\]]*\])*", "\n", s)
    s = re.sub(r"\\(?:hfill|par|item|quad|qquad|newline)\b|\\\\|\$\\\w+\$|·|•|\||(?<!\\)&", "\n", s)
    out = []
    for part in re.split(r"\n|;" + (r"|,(?![^()]*\))" if commas else ""), s):
        t = one_line(re.sub(r"\\(?![%&$#_])[A-Za-z]*\*?|[{}]", " ", part.replace("\\,", " "))).strip(" .:")
        if t:
            out.append(t)
    return out


def credentials_of(body):
    """(credentials, education lines): what the resume lists under a Certifications, Licenses or Education
    heading, or in a skills row with such a label."""
    chunks = re.split(r"\\(?:\w*section\*?|sectionhead)\{([^}]*)\}", body)
    creds, edu = [], []
    row = re.compile(r"(?:^|\\\\|\n)\s*(?:\\skill\w*)?\{?(?:\\bfseries|\\textbf\{)?\s*([A-Z][^&{}:\n]{2,40}?)\s*"
                     r"(?::\s*\}|\}\s*\{|(?<!\\)&|\}?\s*:)([^\n]*)")
    for head, text in zip(chunks[1::2], chunks[2::2]):
        rows = [(m.group(1), m.group(2)) for m in row.finditer(text) if CREDENTIAL_LABEL.search(m.group(1))]
        for _, items in rows:
            creds += fact_lines(items)
            text = text.replace(items, "")
        if EDUCATION_LABEL.search(head):
            edu += [t for t in fact_lines(text, commas=False) if not CREDENTIAL_LABEL.fullmatch(t)]
        elif CREDENTIAL_LABEL.search(head) and not SKILLS_HEAD.search(head):
            creds += fact_lines(text)
    return creds, edu


def credential_claims(text):
    """Credentials named in running text: "CEN-certified", "licensed in Oregon", "Certified Welding Inspector"."""
    out = [m.group(0) for m in CREDENTIAL_NAMES.finditer(text)]
    for m in CREDENTIAL_CLAIM.finditer(text):
        out.append(next(g for g in m.groups() if g))
    return list(dict.fromkeys(out))


# Words that widen a claim without changing its verb. A team or a unit is as narrow as it gets, so not those.
REACH = re.compile(r"\b(?:(?!team|unit|shift|floor|class|site|page|app)\w+-wide|(?:company|enterprise|state|nation|world|system|firm)wide|globally|nationally|single-handedly"
                   r"|sole(?:ly)?|entire)\b", re.I)


# Abbreviations too general to be a tool or a credential anyone has to prove
GENERAL = set("ai api b2b b2c ceo cfo ci cto er faq hr icu id it kpi pdf qa rfp roi saas sla sop ui uk us usa ux vp".split())


def named_terms(text):
    """Names inside a sentence (Cerner, Power BI, CRRT). A word that opens a sentence is only a capital."""
    t = one_line(re.sub(r"\\[A-Za-z]+\*?|[{}$]", " ", text.replace("\\&", "&").replace("\\%", "%")))
    word = r"[A-Z][A-Za-z0-9+#]*(?:[.-][A-Za-z0-9+#]+)*"
    return [m.group(0) for m in re.finditer(rf"(?<![\w.-]){word}(?:\s{word})*", t)
            if not re.search(r"(?:^|[.:!?]\s*|[\"“(]\s*)$", t[:m.start()])]


def unfinished_claims(path):
    """The word sets of bank claims whose Ceiling is still a TODO."""
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        raw = f.read()
    return [set(bullet_sig(m.group(1), re.compile("(?!)"))[1]) for m in re.finditer(
        r"\*\*Claim:\*\*\s*(.*?)\n-?\s*\*\*Ceiling:\*\*\s*\*?\(TODO", raw, re.S) if "**Ceiling" not in m.group(1)]


# "Level I trauma", "Title I school", "Analyst I": the numeral, not the pronoun
ROMAN_AFTER = NUMBERED | {
    "category", "chapter", "division", "factor", "group", "schedule", "war",
    "accountant", "analyst", "assistant", "associate", "clerk", "consultant", "coordinator", "designer",
    "developer", "engineer", "manager", "nurse", "officer", "representative", "rn", "scientist", "specialist",
    "teacher", "technician", "technologist"}
_OPENERS = {"after", "also", "and", "as", "because", "before", "but", "how", "if", "once", "since", "so", "that",
            "then", "what", "when", "where", "which", "while"}


def first_person(t):
    """The first-person word in a bullet, or None. A Roman numeral I is not one."""
    m = re.search(r"\b(?:[Mm]y|[Oo]ur|[Ww]e)\b", t)
    if m:
        return m.group(0)
    for m in re.finditer(r"\bI\b(?![/-])", t):
        prev = re.search(r"([A-Za-z.]+)[\s~-]+$", t[:m.start()])
        prev = prev.group(1) if prev else ""
        nxt = re.match(r"\s+([a-z']+)", t[m.end():])
        nxt = nxt.group(1) if nxt else ""
        if prev.lower() in ROMAN_AFTER:
            continue
        verb = nxt.endswith("ed") or nxt in IRREGULAR | PRESENT | {"am", "was", "have", "had", "also", "did", "do"}
        if prev[:1].isupper() and prev.lower() not in _OPENERS and not verb:
            continue  # a name with a numeral: "Praxis I", "Article I"
        return "I"
    return None


# -ing words that name a function or a thing as often as they open a clause ("sales, marketing, and support")
ING_NOUNS = {
    "accounting", "advertising", "banking", "billing", "bookkeeping", "branding", "budgeting", "building", "catering",
    "coaching", "consulting", "counseling", "engineering", "financing", "forecasting", "fundraising", "housing",
    "hiring", "landscaping", "learning", "lending", "licensing", "machining", "manufacturing", "marketing",
    "merchandising", "messaging", "mentoring", "modeling", "networking", "nursing", "onboarding", "packaging",
    "planning", "pricing", "printing", "processing", "programming", "publishing", "purchasing", "recruiting",
    "reporting", "scheduling", "shipping", "sourcing", "staffing", "teaching", "testing", "tooling", "trading",
    "training", "underwriting", "welding", "writing"}
ING_OTHER = {"according", "during", "evening", "excluding", "following", "including", "morning", "regarding", "spring"}


def participial_clauses(t):
    """The ", enabling X" tails in a bullet. An -ing noun in a list is not one."""
    out = []
    for m in re.finditer(r",\s+([a-z]+ing)\b", t):
        word, rest = m.group(1), t[m.end():]
        if word in ING_OTHER or re.match(r"\s*(?:[,;.)]|$)", rest):
            continue
        if word in ING_NOUNS and not re.match(
                r"\s+(?:(?:an?|the|all|both|each|every|its|their|more|over|new|up|for|with)\b|[~$€£\\]*\d)", rest):
            continue
        out.append(word)
    return out


def word_limit(cfg, key, default):
    """A word limit from config.json, or the default when it's unset or isn't a positive whole number."""
    value = cfg.get(key) or default
    if isinstance(value, int) and not isinstance(value, bool) and value > 0:
        return value
    record("WARN", "setup", f"{key} in config.json should be a whole number of words, not {value!r}: using {default}")
    return default


def repeated_in_summary(summary, bullets):
    """What the summary says again in the bullets right below it: (figures, clauses). One headline
    figure in both is normal, so figures count from two; a clause counts when nearly all of it recurs."""
    figs = {a for a in atoms_of(units(summary) | counts(summary)) if not a.endswith("year")}
    below = atoms_of(set().union(*(units(b) | counts(b) for b in bullets))) if bullets else set()
    shared = sorted(figs & below)
    words = [bullet_sig(METRIC.sub(" ", metric_src(b)), re.compile("(?!)"))[1] for b in bullets]
    clauses = []
    for c in re.split(r"[.;]\s+|,\s+(?:and\s+)?", plain(summary)):
        w = bullet_sig(METRIC.sub(" ", metric_src(c)), re.compile("(?!)"))[1]
        if len(w) >= 4 and any(len(w & b) / len(w) >= 0.75 for b in words):
            clauses.append(c.replace("\\", "").strip(" ."))
    return (shared if len(shared) > 1 else []), clauses


# A level word that opens the summary; "Senior" is checked as a hard FAIL. Words that also name an
# ordinary job ("Staff nurse", "Lead generation specialist", "Chief of staff") are left alone.
LEVEL_OPENING = re.compile(
    r"(?:(principal)(?!\s+investigator)|(staff)(?=\s+(?:[\w/-]+\s+){0,2}(?:engineer|developer|designer|scientist|"
    r"architect|researcher)\b)|(lead)(?!\s+(?:gen|qualif))|(director)|(vice president|vp)|(head)(?=\s+of\b)"
    r"|(chief)(?!\s+of\s+staff))\b", re.I)


def level_above_title(summary, title):
    """The level word a summary opens on when the role title above it doesn't carry it, or None."""
    m = LEVEL_OPENING.match(summary.strip())
    if not m:
        return None
    word = next(g for g in m.groups() if g)
    same = r"vice president|vp" if word.lower() in ("vp", "vice president") else re.escape(word)
    return None if re.search(rf"\b(?:{same})\b", title, re.I) else word


NUMBER_WORDS = {w: n for n, w in enumerate(
    "one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen".split(), 1)}
_YEARS = r"(\d+|" + "|".join(NUMBER_WORDS) + r")\+?[`*]*[\s-]+(?:years?|yrs?)\b"


def skill_years(text, skills):
    """{skill: most years any one phrase gives it}: "7 years of SQL", "5 years running Go and
    Python services", "Go (5 yrs)". A comma or a bracket ends the phrase the years belong to."""
    t = " ".join(plain(metric_src(text)).replace("\\&", "&").split()).lower()
    out = {}
    for skill in skills:
        name = r"(?<![a-z0-9])" + r"\s+".join(re.escape(w) for w in skill.lower().split()) + r"(?![a-z0-9])"
        for rx in (_YEARS + r"[^,.;:()]{0,70}?" + name, name + r"[`*\s]*(?:[(:–—-]|for)?[`*\s]*" + _YEARS):
            for m in re.finditer(rx, t):
                n = NUMBER_WORDS.get(m.group(1)) or int(m.group(1))
                out[skill.lower()] = max(n, out.get(skill.lower(), 0))
    return out


def unescaped_percent_after_figure(line):
    """True when a figure is followed by an unescaped %, which LaTeX reads as the start of a comment
    (so "40% growth" prints as "40"). A % after a figure inside a deliberate comment is not one."""
    m = re.search(r"(?<!\\)%", line)
    return bool(m) and re.search(r"\d\s?$", line[:m.start()]) is not None


def source_text(tex):
    """The words of a .tex body with the LaTeX markup taken out, for checks run without a PDF."""
    s = strip_comments(tex).replace("\\\\", " ")
    for esc, ch in (("\\%", "%"), ("\\&", "&"), ("\\$", "$"), ("\\#", "#"), ("\\_", "_")):
        s = s.replace(esc, ch)
    s = re.sub(r"\$\\[a-zA-Z]+\$", " ", s)  # $\vert$, $\cdot$ separators
    s = re.sub(r"\\[a-zA-Z]+\*?(?:\[[^\]]*\])?", " ", s)  # command names; their {arguments} stay
    return " ".join(re.sub(r"[{}~]", " ", s).split())


def latex_engine(src, folder, cfg=None):
    """The program that compiles this resume: latex_engine in config.json, else a '% !TEX program = ...'
    line, else what the preamble (or a .cls/.sty beside the .tex) needs. fontspec can't run in pdflatex."""
    engines = ("pdflatex", "xelatex", "lualatex")
    want = str((cfg or {}).get("latex_engine") or "").strip().lower()
    if want in engines:
        return want
    m = re.search(r"^%\s*!\s*TEX\s+(?:TS-)?program\s*=\s*(\w+)", src, re.I | re.M)
    if m and m.group(1).lower() in engines:
        return m.group(1).lower()
    tex = strip_comments(src)
    for names in re.findall(r"\\(?:documentclass|usepackage)(?:\[[^\]]*\])?\{([^}]*)\}", tex):
        for n in names.split(","):
            for ext in (".cls", ".sty"):
                local = os.path.join(folder, n.strip() + ext)
                if n.strip() and os.path.exists(local):
                    with open(local, encoding="utf-8", errors="replace") as f:
                        tex += "\n" + strip_comments(f.read())
    if re.search(r"\\directlua\b|\{(?:luacode|luatextra)\}", tex):
        return "lualatex"
    if re.search(r"\\(?:usepackage|RequirePackage)(?:\[[^\]]*\])?\{[^}]*\b(?:fontspec|unicode-math|xltxtra|xunicode)\b"
                 r"|\\setmainfont\b", tex):
        # either runs fontspec; xelatex is what most such resumes are written for
        return "xelatex" if shutil.which("xelatex") or not shutil.which("lualatex") else "lualatex"
    return "pdflatex"


def run(cmd, cwd):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")


def broken_compounds(source, reading):
    """{word: how it reads} for hyphenated words the page breaks at their own hyphen. An ATS that
    rejoins lines the way pdftotext does reads "cross-/functional" as "crossfunctional"."""
    out = {}
    words = sorted(set(re.findall(r"(?<![\w-])[A-Za-z0-9]+(?:-[A-Za-z0-9]+)+(?![\w-])", source)))
    for word in {w.lower(): w for w in words}.values():  # "Cross-functional" and "cross-functional" once
        for i in (m.start() for m in re.finditer("-", word)):
            first, rest = re.escape(word[:i]), re.escape(word[i + 1:])
            whole = lambda joint: rf"(?<![\w-]){first}{joint}{rest}(?![\w-])"
            if re.search(whole(r"(?:[-\u2010]\s*\n\s*)?"), reading, re.I) and not re.search(whole(""), source, re.I):
                out[word] = word[:i] + word[i + 1:]
                break
    return out


def pdf_checks(a, d, name, pdf, tex_path, max_pages, body, engine="pdflatex"):
    """Compile (unless --no-compile), then the checks that read the PDF: pages, page-1 break,
    and the text layer an ATS imports. Returns (text, lines), or None after a fatal FAIL."""
    # ---- compile ----
    if not a.no_compile:
        if not shutil.which(engine):
            record("FAIL", "render", f"this resume compiles with {engine}, which isn't installed here: install it, or "
                                     f"compile in Overleaf (Menu > Compiler), save the PDF as {name[:-4]}.pdf "
                                     "next to the .tex, and rerun with --no-compile")
            return None
        for _ in range(2):
            r = run([engine, "-interaction=nonstopmode", "-halt-on-error", name], d)
        if r.returncode != 0:
            tail = "\n".join(r.stdout.splitlines()[-15:])
            record("FAIL", "render", f"{engine} failed:\n{tail}")
            return None
        warns = re.findall(r"Overfull \\hbox.*", r.stdout)
        if warns:
            record("WARN", "render", f"{len(warns)} overfull hbox(es): {warns[0]}")
        for ext in (".aux", ".log", ".out"):  # keep the folder to .tex + .pdf
            aux = os.path.join(d, name[:-4] + ext)
            if os.path.exists(aux):
                os.remove(aux)

    if not os.path.exists(pdf):
        record("FAIL", "render", f"no PDF at {pdf}")
        return None
    if a.no_compile and os.path.getmtime(tex_path) > os.path.getmtime(pdf):
        record(
            "WARN",
            "render",
            "the PDF is older than the .tex, so these results describe "
            "the old version; rerun without --no-compile",
        )

    # ---- pages ----
    info = run(["pdfinfo", pdf], d).stdout
    pages = int(re.search(r"Pages:\s+(\d+)", info).group(1))
    record(
        "PASS" if pages <= max_pages else "FAIL",
        "render",
        f"{pages} page(s) (limit {max_pages})",
    )
    if pages >= 2:
        p2 = run(["pdftotext", "-layout", "-f", "2", "-l", "2", pdf, "-"], d).stdout.splitlines()
        hdr = next((i for i, l in enumerate(p2) if re.search(r"Page\s+2(?:\s+of\s+\d+)?\s*$", l)), -1)
        body_p2 = [l.strip() for l in p2[hdr + 1 :] if l.strip()]
        if hdr >= 0 and body_p2 and ("@" in body_p2[0] or re.search(r"linkedin\.com|\b\d{3}[-.]\d{3,4}\b", body_p2[0], re.I)):
            body_p2 = body_p2[1:]
        first = body_p2[0] if body_p2 else ""
        left = re.split(r"\s{3,}", first)[0]  # a right-aligned location or date sits after a wide gap
        role_header = any(DATE_RANGE.search(l) for l in body_p2[:2])  # employer/title line with dates
        if (first.startswith("•") or "|" in first or first.isupper() or left.isupper() or role_header
                or HEADINGS.match(first)):
            record("PASS", "render", "page 1 ends on a whole bullet")
        else:
            record(
                "WARN",
                "render",
                f"page 2 may open mid-bullet (check page 1 ends on a whole bullet): '{first[:60]}'",
            )

    text = run(["pdftotext", "-layout", pdf, "-"], d).stdout
    lines = text.splitlines()

    # ---- text layer: what an ATS import actually reads ----
    dash_dates = [" ".join(l.split()) for l in lines if ASCII_DATES.search(MONTH_RANGE.sub("", l))]
    month_dates = [" ".join(l.split()) for l in lines if MONTH_RANGE.search(l)]
    record(
        "PASS" if not dash_dates else "FAIL",
        "ats",
        "date ranges use ASCII hyphens"
        if not dash_dates
        else f"date range with a Unicode dash (write the \\roleline date with a single '-'): {dash_dates[:3]}",
    )
    if month_dates:
        record(
            "WARN",
            "ats",
            "month-name date range with an en-dash: some Workday-style imports drop the end date. Write it with "
            f"a single '-', or check the dates the application form fills in: {month_dates[:3]}",
        )
    garbled = len(re.findall(r"\(cid:\d+\)|\ufffd", text))
    record(
        "PASS" if not garbled else "FAIL",
        "ats",
        "no garbled glyphs in text layer"
        if not garbled
        else f"{garbled} (cid:N)/U+FFFD glyph(s): a font lacks a Unicode map, an ATS reads garbage",
    )
    broken = broken_compounds(source_text(body), run(["pdftotext", pdf, "-"], d).stdout)
    if broken:
        record(
            "WARN",
            "ats",
            f"word(s) broken across lines at their own hyphen: {list(broken)} (an ATS may read "
            f"{', '.join(repr(w) for w in broken.values())}; "
            "add \\exhyphenpenalty=10000 to the preamble, in the base too)",
        )
    flat_text = " ".join(text.split()).lower()
    for url in re.findall(r"\\href\{mailto:([^}]*)\}", body):
        if url.lower() not in flat_text:
            record("FAIL", "ats", f"email {url.lower()} is only in a link, not printed text")
    return text, lines


def check_facts(src, body, tex_path, base_path, bank_text, not_run):
    """FAIL a changed employer, title, date, contact detail or credential; WARN on a credential left out and
    a tool nothing records. Returns the credentials that failed, so the skills check doesn't repeat them."""
    with open(base_path, encoding="utf-8") as f:
        base_src = f.read()
    b_body = body_of(base_src)
    base_text, page = source_text(b_body), source_text(body)
    n_base, n_page = norm_fact(base_text), norm_fact(page)
    known = n_base + " | " + norm_fact(bank_text)
    fix = "restore it, or if the base resume is wrong, correct that first"
    bad = []

    jobs, base_jobs = jobs_of(tex_path, body), jobs_of(base_path, b_body)
    if jobs and base_jobs:
        changed, notes = changed_jobs(jobs, base_jobs, n_base)
        bad += changed
        if notes:
            record("WARN", "facts", f"note(s) added to a job header that the base doesn't have: {notes} (confirm with the user)")
    else:
        not_run.append("employers, job titles and dates against the base (couldn't read the job headers)")

    (name, mails, phones), (b_name, b_mails, b_phones) = contact_of(src, body), contact_of(base_src, b_body)
    # a name inside a link (linkedin.com/in/pat-kim) isn't the printed name
    printed = lambda t: norm_fact(re.sub(r"\S*[@/]\S*", " ", t))
    if has_fact(printed(base_text), norm_fact(b_name)):  # else pdftitle doesn't open with the name: nothing to compare
        if not has_fact(printed(page), norm_fact(b_name)):
            bad.append(f"name (the base says '{b_name}')")
        elif name and not has_fact(norm_fact(name), norm_fact(b_name)):
            bad.append(f"name in the PDF title, '{name}' (the base says '{b_name}')")
    bad += [f"email {m}" for m in sorted(mails - b_mails)] + [f"phone number ending {p[-4:]}" for p in sorted(phones - b_phones)]
    if b_mails and not mails:
        bad.append("email is missing")
    if bad:
        record("FAIL", "facts", f"not what the base resume says: {'; '.join(dict.fromkeys(bad))} ({fix})")

    creds, edu = credentials_of(body)
    b_creds, b_edu = credentials_of(b_body)
    listed = creds + [t for t in edu if DEGREE.search(t)]
    # in running text a longer phrase is covered when the credential it opens with is ("Registered Nurse Residency")
    claims = [c for c in credential_claims(page) if not any(has_fact(norm_fact(t), norm_fact(c)) for t in listed)]
    unproven = [c for c in dict.fromkeys(listed + claims) if not has_fact(known, norm_fact(c))]
    if unproven:
        record("FAIL", "facts", f"credential(s) in neither the base resume nor evidence-bank.md: {unproven} (cut them; add one to "
                                "the bank only when the user confirms they hold it)")
    details = [t for t in edu if not DEGREE.search(t) and not has_fact(known, norm_fact(t))]
    if details:
        record("WARN", "facts", f"education detail(s) in neither the base nor the bank (confirm with the user): {details}")
    gone = [t for t in dict.fromkeys(b_creds + [t for t in b_edu if DEGREE.search(t)]) if not has_fact(n_page, norm_fact(t))]
    if gone:
        record("WARN", "facts", f"credential(s) left out of this version: {gone} (fine if the user agreed; a license the job "
                                "requires must stay)")
    if not (bad or unproven):
        record("PASS", "facts", "employers, titles, dates, contact details and credentials match the base resume")

    prose = [summary_of(body)] + [label_re(label_macros(src)).sub("", it, count=1)
                                  for it in items_of(accomplishment_body(body), bullet_macros(src))]
    words = known + " " + " ".join(norm_fact(u) for u in unproven)

    def on_record(term):
        """The name itself, its plural or singular, the name in a compound ("CLABSI-free"), or a phrase
        whose every word is on record or too general to matter ("React UIs")."""
        n = norm_fact(term)
        one = n[:-1] if n.endswith("s") else n
        if one in GENERAL or any(has_fact(words, x) for x in (n, n + "s", one, norm_fact(term.split("-")[0]))):
            return True
        return " " in term and all(on_record(w) for w in term.split())

    tools = [t for t in dict.fromkeys(t for p in prose for t in named_terms(p)) if not on_record(t)]
    if tools:
        record("WARN", "evidence", f"name(s) in the summary or a bullet that neither the base nor evidence-bank.md has: {tools} "
                                   "(confirm with the user that they used it there, or cut it)")
    return {norm_fact(c) for c in unproven}


def compare_original(original, base):
    """What changed when a resume was converted to LaTeX. Every later check trusts the base resume, so
    this is the one place a slip in the conversion can be caught. Prints; never fails the resume."""
    for path in (original, base):
        if not os.path.isfile(path):
            print(f"Can't compare: no file at '{path}'", file=sys.stderr)
            return 2
    with open(base, encoding="utf-8") as f:
        src = f.read()
    body = body_of(src)
    o_lines = [re.sub(r"^(?:#+|[-*•])\s+", "", ln.replace("**", "")) for ln in init_profile.lines_of(original)]
    layout = ("begin", "renewcommand", "setlength", "fontsize", "vspace", "hspace", "columnratio", "setcolumnwidth", "color", "rule")
    # what prints: -- as a dash, and \\til / \\textasciitilde as the ~ in "~30%" (a bare ~ is only a space)
    shown = re.sub(r"\\(?:til|textasciitilde)\b(?:\{\})?\s?", "\x01", drop_cmds(body, layout)).replace("--", "–")
    o_text, b_text = " ".join(o_lines), source_text(shown).replace("\x01", "~")
    if len(o_text.split()) < 30:
        print(f"Can't compare: found almost no text in {original} (a scan or an image?). Compare the two by eye.", file=sys.stderr)
        return 2
    o_norm, b_norm = norm_fact(o_text), norm_fact(b_text)
    (old, _), (new, _) = init_profile.read_any(original), init_profile.read_any(base)
    missing, added = [], []

    def facts(kind, items, text, out, spelled_out=True):
        """Lists the parts of each fact ("Charge Nurse, Medical ICU") that the other version doesn't have."""
        text = norm_fact(text, spelled_out)
        for item in dict.fromkeys(items):
            parts = [p.strip() for p in re.split(r"[,|·/]|\s[–—-]\s", no_note(item))]
            gone = [p for p in parts if norm_fact(p) and not has_fact(text, norm_fact(p, spelled_out))]
            if gone:
                out.append(f"{kind}: {', '.join(gone)}")

    for parsed, text, out in ((old, b_text, missing), (new, o_text, added)):
        facts("employer", [c["name"] for c in parsed["companies"]], text, out)
        # as written: an RN license in the original doesn't make "Registered Nurse" a title it gives
        facts("job title", [t for c in parsed["companies"] for t, _ in c["roles"] if t != "Role"], text, out, spelled_out=False)
        facts("education or credential", [t for _, t in parsed["credentials"]], text, out)

    def dates(text):
        return {date_points(m.group(0)): m.group(0) for m in init_profile.DATE.finditer(text)}

    def contacts(text):
        return ({e.lower(): e for e in EMAIL.findall(text)}
                | {re.sub(r"\D", "", p)[-10:]: p.strip() for p in PHONE.findall(text)})

    def figures(text):
        for rx in (init_profile.DATE, EMAIL, PHONE, re.compile(r"\S*(?:/\S*\.|\.com|www\.)\S*")):
            text = rx.sub(" . ", text)
        text = init_profile.LICENSE_NUMBER.sub(" ", text)
        return {x: x for x in atoms_of(units(text) | counts(text))}

    for kind, read in (("date", dates), ("contact detail", contacts), ("figure", figures)):
        was, now = read(o_text), read(b_text)
        missing += [f"{kind}: {was[k]}" for k in was if k not in now]
        added += [f"{kind}: {now[k]}" for k in now if k not in was]
    reworded, unmatched = ([t for c in parsed["companies"] for _, t in c["bullets"] if not has_fact(text, norm_fact(t))]
                           for parsed, text in ((old, b_norm), (new, o_norm)))

    print(f"=== {os.path.basename(base)} compared with the original, {os.path.basename(original)} ===")
    for head, items in (("In the original, not in the LaTeX version", missing), ("In the LaTeX version, not in the original", added),
                        ("Bullets in the original that aren't word for word in the LaTeX version", reworded),
                        ("Bullets in the LaTeX version that aren't word for word in the original", unmatched)):
        if items:
            print(f"\n{head}:")
            print("\n".join(f"  - {i}" for i in items))
    if original.lower().endswith(".pdf") and init_profile.pdf_is_multi_column(original):
        print("\nThe original has two columns, so its text reads mixed together: some of these may be false alarms.")
    n = len(missing) + len(added) + max(len(reworded), len(unmatched))
    print(f"\nSUMMARY: {n} difference(s) to go through with the user, one by one." if n else
          "\nSUMMARY: no differences found in employers, titles, dates, credentials, contact details, figures or bullets. "
          "Still look at the two side by side.")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tex", nargs="?")
    ap.add_argument("--base")
    ap.add_argument("--keywords")
    ap.add_argument("--config")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--no-compile", action="store_true")
    mode.add_argument("--source-only", action="store_true")
    ap.add_argument("--max-pages", type=int)
    ap.add_argument("--check-setup", action="store_true")
    ap.add_argument("--compare", metavar="ORIGINAL")
    a = ap.parse_args()
    global SOURCE_ONLY
    SOURCE_ONLY = a.source_only

    cfg = load_config(a.config)
    set_accepted(cfg)
    if a.check_setup:
        return check_setup(cfg)

    if a.compare:
        return compare_original(os.path.expanduser(a.compare), os.path.expanduser(a.tex or cfg.get("base_resume") or ""))

    if not a.tex:
        ap.error("give a VARIANT.tex, or --check-setup")

    max_pages = a.max_pages or int(cfg.get("max_pages") or 2)
    base_path = a.base
    if not base_path:
        cfg_base = os.path.expanduser(cfg.get("base_resume") or "")
        if cfg_base and os.path.exists(cfg_base):
            base_path = cfg_base

    skills_only_re = compile_word_list_regex(cfg.get("skills_only"))
    off_surface_re = compile_word_list_regex(cfg.get("off_surface"))
    tagline_parts = set(cfg.get("tagline_parts") or [])
    noun_allowlist = tuple(cfg.get("noun_opening_allowlist") or [])
    do_not_write = [
        (item["pattern"], item["reason"]) if isinstance(item, dict) else tuple(item)
        for item in (cfg.get("do_not_write") or [])
    ]
    custom_scope_fails = [
        (item["pattern"], item.get("gate", "scope"), item["reason"])
        if isinstance(item, dict)
        else tuple(item)
        for item in (cfg.get("custom_scope_fails") or [])
    ]

    misspelled = MISSPELLED + [
        (item["pattern"], item["right"]) if isinstance(item, dict) else tuple(item)
        for item in (cfg.get("misspelled") or [])
    ]

    sentence_max = word_limit(cfg, "sentence_max_words", SENTENCE_MAX_WORDS)
    bullet_max = word_limit(cfg, "bullet_max_words", BULLET_MAX_WORDS)
    summary_max = word_limit(cfg, "summary_max_words", SUMMARY_MAX_WORDS)

    not_run = []  # checks this layout doesn't support, reported together at the end
    tex_path = os.path.abspath(a.tex)
    is_base = bool(base_path) and os.path.abspath(os.path.expanduser(base_path)) == tex_path
    d, name = os.path.split(tex_path)
    pdf = os.path.join(d, name[:-4] + ".pdf")
    src = open(tex_path, encoding="utf-8").read()
    body = body_of(src)

    # ---- unescaped % after a figure ----
    m_doc = re.search(r"\\begin\{document\}", src)
    start = src[: m_doc.start()].count("\n") if m_doc else 0
    bare = [
        (start + i + 1, ln.strip())
        for i, ln in enumerate(src.splitlines()[start:])
        if unescaped_percent_after_figure(ln)
    ]
    record(
        "PASS" if not bare else "FAIL",
        "render",
        "no unescaped % after a figure"
        if not bare
        else "unescaped % (write \\%): " + "; ".join(f"line {n}: {t[:60]}" for n, t in bare[:3]),
    )

    if a.source_only:
        text, lines = "", []
    else:
        got = pdf_checks(a, d, name, pdf, tex_path, max_pages, body, latex_engine(src, d, cfg))
        if got is None:
            return report()
        text, lines = got

    # ---- sub-heading under \sectionhead ----
    tag_raw = ""
    m = init_profile.role_heading(body)
    if m:
        role = plain(m.group(1)).replace("\\&", "&").strip()
        tm = re.search(
            r"\\sectionhead\{" + re.escape(m.group(1)) + r"\}(.*?)(?:\\sectionhead\{|\n\s*\n)",
            body,
            re.S,
        )
        tag = ""
        if tm:
            bf = re.search(r"\\bfseries\s+(.*?)\}\\par", tm.group(1), re.S)
            if bf:
                tag = " ".join(plain(bf.group(1)).split())
                tag_raw = bf.group(1)
        # case-insensitive: a layout may set the role in capitals (\\MakeUppercase)
        idx = next((i for i, l in enumerate(lines) if role and role.lower() in l.lower()), None)
        if a.source_only:
            pass  # the one-line check reads the PDF: listed under NOT CHECKED below
        elif idx is None:
            record(
                "WARN",
                "render",
                f"couldn't find role line '{role}' in extracted text; check the sub-heading by eye",
            )
        elif not tag:
            record(
                "WARN",
                "no-wrap",
                "couldn't isolate the tagline in the .tex; check the sub-heading by eye",
            )
        else:
            key = lambda t: re.sub(r"[^a-z0-9]", "", re.sub(r"\\[a-zA-Z]+", " ", t).lower())
            after = [" ".join(l.split()) for l in lines[idx + 1 : idx + 6] if l.strip()]
            whole = next((l for l in after if key(l) == key(tag)), None)
            if whole:
                record("PASS", "no-wrap", "sub-heading renders as 1 line")
            else:
                record(
                    "FAIL",
                    "no-wrap",
                    f"sub-heading wraps (must be 1 line): {after[:3]}",
                )
    else:
        not_run.append("one-line sub-heading (no \\sectionhead{} with the role)")

    # ---- PDF metadata title matches the visible role heading ----
    # A variant that retitles the heading (e.g. drops "Senior" for a mid-level
    # req) but keeps the base's pdftitle leaks the old title to an ATS.
    pt = re.search(r"pdftitle=\{([^}]*)\}", strip_comments(src))
    if not m:
        not_run.append("pdftitle vs. role heading (no \\sectionhead{} with the role)")
    elif not pt:
        record("WARN", "metadata", "no pdftitle in \\hypersetup: an ATS may show the file name as the title")
    if m and pt:
        heading = plain(m.group(1)).replace("\\&", "&").strip()
        title = pt.group(1).replace("\\&", "&")
        title = re.split(r"\s*(?:---|—)\s*", title)[-1].strip()
        record(
            "PASS" if title == heading else "FAIL",
            "metadata",
            "pdftitle matches the role heading"
            if title == heading
            else f"pdftitle role '{title}' != visible heading '{heading}' (update \\hypersetup pdftitle)",
        )

    # ---- tagline parts & level alignment (SKILL.md step 6) ----
    if tag_raw:
        parts = [
            " ".join(re.sub(r"\\,|\$\\cdot\$", " ", p).replace("\\&", "&").split())
            for p in re.split(r"\$\\vert\$", tag_raw)
        ]
        if len(parts) != 3:
            record("WARN", "tagline", f"tagline has {len(parts)} part(s), not 3: {parts}")
        if tagline_parts:
            unknown = [p for p in parts[1:] if p not in tagline_parts]
            if unknown:
                record(
                    "WARN",
                    "tagline",
                    f"part(s) not in tagline_parts (a near-duplicate, or a new "
                    f"part to add once approved): {unknown}",
                )
    summ0 = plain(summary_of(body))
    if m and summ0.startswith("Senior") and not re.search(r"\b(?:Senior|Sr)\b", m.group(1)):
        record(
            "FAIL",
            "scope",
            f"summary opens 'Senior' under a title without it: '{plain(m.group(1))}'",
        )
    above = level_above_title(summ0, plain(m.group(1))) if m else None
    if above:
        record(
            "WARN",
            "scope",
            f"summary opens '{above}' under a title without it: '{plain(m.group(1))}' (match the title's level)",
        )
    if summ0:
        sw = len(summ0.split())
        if sw > summary_max:
            record(
                "WARN",
                "density",
                f"summary is {sw} words (target <= {summary_max}; trim so bullets start high on page 1)",
            )

    # ---- sections cut from the base (config forbidden_sections) ----
    for sec in cfg.get("forbidden_sections") or []:
        if a.source_only:
            present = re.search(r"\{\s*" + re.escape(sec) + r"\s*\}", strip_comments(body), re.I)
        else:
            present = any(re.match(rf"^\s*{re.escape(sec)}\s*$", l, re.I) for l in lines)
        if present:
            record("FAIL", "scope", f"'{sec}' section present (listed in forbidden_sections)")

    # ---- keywords ----
    approved_drops = set()
    if a.keywords:
        # -layout text keeps each page's lines in place, so in a two-column layout a
        # main-column line that wraps has the sidebar's text between its halves.
        # pdftotext's reading order keeps each column whole: a keyword counts if it
        # extracts in either.
        if a.source_only:
            flats = [source_text(body).lower().replace("-", "")]
        else:
            reading = run(["pdftotext", pdf, "-"], d).stdout
            # Match without hyphens: a line break at a compound's own hyphen extracts as
            # "exactly-\nonce" in one mode and "exactlyonce" in the other.
            flats = [" ".join(re.sub(r"-\s*\n\s*", "", t).split()).lower().replace("-", "")
                     for t in (text, reading)]
        raw = [k.strip() for k in open(a.keywords, encoding="utf-8") if k.strip()]
        kws = [k for k in raw if not k.startswith("#")]
        gaps = [k.split(":", 1)[1].strip() for k in raw if re.match(r"#\s*gap:", k, re.I)]
        asks = [k.split(":", 1)[1].strip() for k in raw if re.match(r"#\s*ask:", k, re.I)]
        drops = [k.split(":", 1)[1].strip() for k in raw if re.match(r"#\s*drop:", k, re.I)]
        for dl in drops:
            approved_drops |= atoms_of(units(dl) | counts(dl))
            for tok in re.split(r";\s*|,\s+", dl):
                if tok.strip():
                    approved_drops |= atoms(norm_metric(metric_src(tok.strip())))
        missing = [k for k in kws if not any(keyword_extracts(k, f) for f in flats)]
        page = page_words(body)
        claimed_gaps = [] if is_base else [g for g in gaps if any(on_page(t, page) for t in gap_terms(g)[0])]
        left_out = [g for g in gaps if g not in claimed_gaps]
        record(
            "PASS" if not missing else "FAIL",
            "ats",
            f"{len(kws) - len(missing)}/{len(kws)} JD keywords "
            + ("appear in the .tex text (the PDF check runs with the PDF)" if a.source_only else "extract")
            + (f"; missing: {missing}" if missing else "")
            + (f"; declared gaps (not placed): {left_out}" if left_out else ""),
        )
        if claimed_gaps:
            base_page = ""
            if base_path and os.path.exists(base_path):
                base_page = page_words(body_of(open(base_path, encoding="utf-8").read()))
            added = [g for g in claimed_gaps if gap_terms(g)[1] and not on_page(gap_terms(g)[0][0], base_page)]
            if added:
                record("FAIL", "scope", f"declared gap(s) claimed on the page: {added} (cut the claim, or, if it's real, "
                                        "record it in evidence-bank.md and drop the '# gap:' line)")
            unclear = [g for g in claimed_gaps if g not in added]
            if unclear:
                record("WARN", "scope", f"declared gap(s) that the page also mentions: {unclear} (check the page doesn't "
                                        "claim the missing part, and word the line as just that, such as '# gap: fluent Spanish')")
        if asks:
            record(
                "WARN",
                "ats",
                f"open asks (possibly real, unrecorded; resolve before sending): {asks}",
            )

    # ---- sentence shape on \item lines only ----
    items = items_of(body, bullet_macros(src))
    # list sections (certifications, courses, awards) hold names, not accomplishments: skip their shape checks
    roled_items = role_items(accomplishment_body(body), bullet_macros(src))
    shape_items = [it for it, _ in roled_items]
    strip_label = label_re(label_macros(src))
    if not items:
        not_run.append("bullet shape and skills-only-in-bullets (found no \\item bullets or a command wrapping \\item)")
    for n, (it, current) in enumerate(roled_items, 1):
        t = plain(strip_label.sub("", it, count=1))  # bold category label
        short = (t[:70] + "…") if len(t) > 70 else t
        if "---" in t or "—" in t:
            record("FAIL", "shape", f"bullet {n}: em-dash aside: {short}")
        semis = len(re.findall(r"(?<!\\);", t))
        if semis > 1:
            record("FAIL", "shape", f"bullet {n}: {semis} semicolons (max 1): {short}")
        parts = len(participial_clauses(t))
        if parts > 1:
            record("FAIL", "shape", f"bullet {n}: {parts} participial clauses (max 1): {short}")
        bw = len(t.split())
        if bw > bullet_max:
            record(
                "WARN",
                "density",
                f"bullet {n}: {bw} words (target <= {bullet_max}; trim or split to keep bullets scannable): {short}",
            )
        for sent in re.split(r"(?<=[.])\s+(?=[A-Z])", t):
            sw = len(sent.split())
            if sw > sentence_max:
                s_start = " ".join(sent.split()[:6])
                record(
                    "WARN",
                    "density",
                    f"bullet {n}: a {sw}-word sentence (over {sentence_max}; split into two crisp sentences): {s_start}…",
                )
        if first_person(t):
            record("FAIL", "shape", f"bullet {n}: first person: {short}")
        # "Cut onboarding 32% by partnering with sales": the outcome already led
        if PROCESS_END.search(t) and not units(" ".join(t.split()[:12])):
            record("WARN", "shape", f"bullet {n}: ends on process, not an outcome: …{t[-70:]}")
        first = re.sub(r"^[^A-Za-z]*", "", t).split(" ")[0].lower().strip(",.")
        if any(t.startswith(prefix) for prefix in noun_allowlist):
            continue
        if first and not opens_with_verb(first, current):
            record("WARN", "shape", f"bullet {n}: opens with '{first}', not a "
                                    + ("verb" if current else "past-tense verb") + f": {short}")

    figs, clauses = repeated_in_summary(summ0, [strip_label.sub("", it, count=1) for it in shape_items[:2]])
    if figs:
        record("WARN", "density", f"summary repeats figures from the first two bullets: {figs} (keep one at most: "
                                  "say it once, and let the bullets carry the numbers)")
    for c in clauses:
        record("WARN", "density", f"summary clause repeated in the first two bullets: '{c}' (say it once: open the "
                                  "bullet on what the summary leaves out, or cut the clause)")

    # ---- banlist (body prose: not the preamble, comments or the skills table) ----
    prose = re.sub(r"\\begin\{tabularx\}.*?\\end\{tabularx\}", "", body, flags=re.S)
    low = BANLIST_LITERAL.sub(" ", " ".join(plain(prose).lower().split()))
    allowed = {str(w).strip().lower() for w in cfg.get("banlist_allow") or []}
    hits = [w for w in BANLIST if w not in allowed and re.search(r"(?<![a-z-])" + re.escape(w) + r"(?![a-z-])", low)]
    record("PASS" if not hits else "FAIL", "shape", "banlist clean" if not hits else f"banlist hits: {hits}")

    # ---- scope lists ----
    summary = plain(summary_of(body))
    if not summary:
        not_run.append("skills-only terms in the summary (no \\sectionhead block or Summary/Profile section)")
    flat_body = " ".join(plain(body).split())
    if skills_only_re:
        # experience bullets only: not a skills list written as \\item lines, nor a Projects section
        work_items = items_of(without_sections(accomplishment_body(body), PROJECT_SECTION), bullet_macros(src))
        so = sorted({m.group(0) for t in work_items + [summary] for m in skills_only_re.finditer(plain(t))})
        record(
            "PASS" if not so else "FAIL",
            "scope",
            "skills-only terms stay in the skills list"
            if not so
            else f"skills-only term(s) in a bullet or the summary: {so}",
        )
    if off_surface_re:
        off = sorted({m.group(0) for m in off_surface_re.finditer(flat_body)})
        if off:
            record("FAIL", "scope", f"not in your verified skills (off_surface in config.json): {off}")
    bank_pos_text, bank_dnw = parse_evidence_bank(bank_path())

    # ---- facts: who, where, what title, when, and which credentials (SKILL.md, "Rules that don't bend") ----
    new_credentials = set()
    if base_path and os.path.exists(base_path) and not is_base:
        new_credentials = check_facts(src, body, tex_path, base_path, bank_pos_text, not_run)

    # ---- skills section stays inside the verified surface (bullet-craft.md, "The skills section") ----
    # off_surface catches the skills already ruled out; this catches the ones nobody recorded.
    v_skills = skills_section(body)
    core = [str(k).strip() for k in cfg.get("core_skills") or [] if str(k).strip()]
    if core and v_skills.strip():
        gone = [k for k in core if not mentions(tex_words(v_skills), k)]
        record("FAIL" if gone else "PASS", "skills",
               f"core skill(s) missing from the skills section (core_skills in config.json): {gone}" if gone
               else "every core skill is in the skills section")
    elif core:
        not_run.append("core_skills (no Skills / Proficiencies heading)")
    if base_path and os.path.exists(base_path) and not is_base:
        if not v_skills.strip():
            not_run.append("skills outside the base and evidence bank (no Skills / Proficiencies heading)")
        else:
            known = [tex_words(body_of(open(base_path, encoding="utf-8").read())), tex_words(bank_pos_text)]
            unknown = [a for a in skill_atoms(v_skills) if not any(mentions(t, a) for t in known if t)
                       and norm_fact(a) not in new_credentials]
            if unknown:
                record(
                    "WARN",
                    "evidence",
                    "skill(s) in neither the base nor evidence-bank.md (confirm with the user, then add "
                    f"them to the bank's skills, or cut them): {unknown}",
                )
        # ---- a years claim on a skill it doesn't cover ("8 years of Go" when 5 of the 8 were Go) ----
        base_tex = open(base_path, encoding="utf-8").read()
        b_body = body_of(base_tex)
        named = list(dict.fromkeys(a.lower() for a in skill_atoms(v_skills) + skill_atoms(skills_section(b_body))
                                   + [str(k) for k in cfg.get("skills_only") or []]))
        claimed = {}
        for t in [summary] + shape_items:
            for k, n in skill_years(t, named).items():
                claimed[k] = max(n, claimed.get(k, 0))
        on_record, total = {}, 0
        b_texts = [summary_of(b_body), *items_of(accomplishment_body(b_body), bullet_macros(base_tex))]
        for n in re.findall(_YEARS, " ".join(plain(b_body).split()).lower()):  # the whole page: any summary layout
            total = max(total, NUMBER_WORDS.get(n) or int(n))
        for t in [*b_texts, *bank_pos_text.splitlines()]:
            for k, n in skill_years(t, list(claimed)).items():
                on_record[k] = max(n, on_record.get(k, 0))
        over = [f"{n} years of {k}" + (f" ({on_record[k]} recorded)" if k in on_record else "")
                for k, n in claimed.items() if n > on_record.get(k, total - 1 if total else n)]  # none recorded: only the total is suspect
        if over:
            record(
                "WARN",
                "scope",
                f"total or unrecorded years pinned to one skill: {over} (say what the years cover, or record the "
                "skill's own years in evidence-bank.md)",
            )
    for rx, why in do_not_write:
        dm = re.search(rx, flat_body, re.I)
        if dm:
            record("FAIL", "scope", f"'{dm.group(0)}': {why}")
    for phrase in bank_dnw:
        lead = r"\b" if phrase[0].isalnum() else ""
        tail = r"\b" if phrase[-1].isalnum() else ""
        rx = lead + r"\s+".join(re.escape(w) for w in phrase.split()) + tail
        bm = re.search(rx, flat_body, re.I)
        if bm:
            record("FAIL", "scope", f"'{bm.group(0)}': blocked by evidence-bank.md (Do not write)")
    for rx, gate_name, why in custom_scope_fails:
        cm = re.search(rx, flat_body, re.I)
        if cm:
            record("FAIL", gate_name, f"'{cm.group(0)}': {why}")
    for rx, right in misspelled:
        sm = re.search(rx, flat_body)
        if sm:
            record("FAIL", "spelling", f"'{sm.group(0)}': the owner spells it '{right}'")
    if re.search(r"\borchestrat\w+", flat_body, re.I):
        record("WARN", "shape", "'orchestrated': only for literal workflow orchestration (bullet-craft.md banlist)")

    # ---- metric preservation vs base ----
    if base_path and os.path.exists(base_path):
        base_raw = open(base_path, encoding="utf-8").read()
        bbody = body_of(base_raw)
        b_strip = label_re(label_macros(base_raw))
        b_items = items_of(accomplishment_body(bbody), bullet_macros(base_raw))
        b_prose = [summary_of(bbody)] + [b_strip.sub("", it, count=1) for it in b_items]
        v_prose = [summary_of(body)] + [strip_label.sub("", it, count=1) for it in shape_items]

        def figures(prose):
            return set().union(*(units(t) | counts(t) for t in prose))

        base_m, var_m = units(bbody) | figures(b_prose), units(body) | figures(v_prose)
        base_a, var_a = atoms_of(base_m), atoms_of(var_m)
        bank_a = atoms_of(set().union(*(units(ln) | counts(ln) for ln in (bank_pos_text, *bank_pos_text.splitlines()))))
        lost = sorted(x for x in base_m if not atoms(x) <= var_a)
        new = sorted(x for x in var_m if not atoms(x) <= base_a and not recorded(x, base_a | bank_a))

        # Pair each base bullet with the variant bullets it became; a bullet with no pair was cut.
        v_sigs = [bullet_sig(it, strip_label) for it in shape_items]
        pairs = [(b_prose[0], [v_prose[0]])] if b_prose[0] and v_prose[0] else []
        retained_flat = " ".join(bbody.split())
        for b_it, b_text in zip(b_items, b_prose[1:]):
            b_lbl, b_words = bullet_sig(b_it, b_strip)
            became = [
                v_text
                for (v_lbl, v_words), v_text in zip(v_sigs, v_prose[1:])
                if (b_lbl and v_lbl == b_lbl)
                or (
                    b_words
                    and len(b_words & v_words) >= 3
                    and len(b_words & v_words) / min(len(b_words), max(1, len(v_words))) >= 0.4
                )
            ]
            if became:
                pairs.append((b_text, became))
            else:
                retained_flat = retained_flat.replace(b_it, "", 1)

        kept_units, kept_counts = units(retained_flat), set().union(*(counts(t) for t, _ in pairs))
        open_lost = [x for x in lost if not atoms(x) <= approved_drops]
        drop_ok = [x for x in lost if atoms(x) <= approved_drops]
        hard_lost = [x for x in open_lost if x in kept_units]
        # A figure replaced by one nothing records is an error even when the old one survives elsewhere on the page.
        changed = {}
        for b_text, became in pairs:
            now = figures(became)
            gone = sorted(x for x in figures([b_text])
                          if x not in hard_lost and not atoms(x) <= atoms_of(now) | approved_drops)
            unrecorded = sorted(x for x in now if x in new)
            if gone and unrecorded:
                changed[tuple(gone)] = unrecorded
        replaced = {x for gone in changed for x in gone}
        count_lost = [x for x in open_lost if x in kept_counts and x not in hard_lost and x not in replaced]
        gone_with_bullet = [x for x in open_lost if x not in kept_units and x not in kept_counts]
        drop_warn = [x for x in gone_with_bullet if x in units(bbody)]
        cut_counts = [x for x in gone_with_bullet if x not in drop_warn]
        present = f"{len(base_m) - len(lost)}/{len(base_m)} base metrics present"
        if hard_lost:
            record("FAIL", "evidence", f"{present}; lost: {hard_lost}")
        elif not changed:
            record("PASS", "evidence",
                   present + (f"; omitted in approved drop (# drop:): {drop_ok}" if drop_ok else "")
                   + (f"; plain counts cut with their bullets: {cut_counts}" if cut_counts else ""))
        for was, now in changed.items():
            record(
                "FAIL",
                "evidence",
                f"figure changed in a kept line: {', '.join(was)} became {', '.join(now)}, which neither the base nor the evidence "
                "bank records (restore it, or record the confirmed figure in evidence-bank.md first)",
            )
        if count_lost:
            record(
                "WARN",
                "evidence",
                f"count(s) left out of a kept line: {count_lost} (put them back, or record '# drop: <number>' in "
                "keywords.txt once the cut is approved)",
            )
        if drop_warn:
            record(
                "WARN",
                "evidence",
                "base metric(s) omitted with dropped bullet(s) (confirm cut was approved, "
                f"or record '# drop: <metric>' in keywords.txt): {drop_warn}",
            )
        if new:
            record(
                "WARN",
                "evidence",
                f"metrics in neither the base nor the evidence bank (confirm with user): {new}",
            )
        # ---- a kept bullet claims no more of the work than its base bullet (bullet-craft.md, "The verb ceiling") ----
        # Each variant bullet against the base bullet it's closest to: a loose match can pair it with several.
        b_sigs = [bullet_sig(it, b_strip) for it in b_items]
        origin = {}
        for i, (v_lbl, v_words) in enumerate(v_sigs):
            near = [(bool(b_lbl and v_lbl == b_lbl), len(b_words & v_words) / max(1, min(len(b_words), len(v_words))), -j)
                    for j, (b_lbl, b_words) in enumerate(b_sigs)
                    if (b_lbl and v_lbl == b_lbl) or len(b_words & v_words) >= 3]
            if near and (max(near)[0] or max(near)[1] >= 0.4):
                origin.setdefault(-max(near)[2], []).append(v_prose[1 + i])
        for j, became in sorted(origin.items()):
            b_text = b_prose[1 + j]
            for v_text in became:
                up = stronger_verb(b_text, v_text, b_prose[1:])
                if up:
                    record("WARN", "scope", f"stronger verb than the base bullet: '{up[0]}' became '{up[1]}' (check its "
                                            f"ceiling in evidence-bank.md): {one_line(v_text)[:70]}…")
                wider = {m.group(0).lower() for m in REACH.finditer(one_line(v_text))} - {
                    m.group(0).lower() for m in REACH.finditer(one_line(b_text))}
                if wider:
                    record("WARN", "scope", f"wider reach than the base bullet: {sorted(wider)} (check it's true of this "
                                            f"work): {one_line(v_text)[:70]}…")
            credit = CREDIT.search(one_line(b_text))
            if credit and not any(CREDIT.search(one_line(v)) or "-led" in v for v in became):
                record("WARN", "scope", f"credit to someone else is gone: '{credit.group(0).strip()}' (keep it, or an "
                                        "equivalent, where the bullet still describes that work)")
        # ---- a reworded bullet whose limit nobody has recorded yet: nothing says how far it may go ----
        todo = unfinished_claims(bank_path())
        if todo and not is_base:
            kept = {" ".join(one_line(t).split()) for t in b_prose}
            open_limits = [one_line(v)[:50] for j, became in sorted(origin.items()) for v in became
                           if one_line(v) not in kept
                           and any(len(b_sigs[j][1] & c) / max(1, min(len(b_sigs[j][1]), len(c))) >= 0.8 for c in todo)]
            if open_limits:
                record("WARN", "scope", f"{len(open_limits)} reworded bullet(s) with no limit recorded in evidence-bank.md (ask "
                                        "what part was theirs, and the most they'd say in an interview, then fill in the "
                                        f"Ceiling): {open_limits}")
        for par in sorted(set(re.findall(r"\([^()]*-led\b[^)]*\)", bbody))):
            if par not in body:
                record(
                    "WARN",
                    "scope",
                    f"the base's attribution {par} is gone: keep an equivalent "
                    f"wherever the claim it qualifies still appears",
                )

    # ---- build hygiene (SKILL.md step 8): variants only, not the base itself ----
    if not is_base:
        if not re.search(r"^%.*(?:Resume\.tex|base|https?://)", "\n".join(src.splitlines()[:6]), re.I | re.M):
            record("WARN", "render", "no lineage comment at the top of the .tex (base path, posting URL, date)")
        if not re.search(r"^\s*%\s*Thread:\s*\S", src, re.I | re.M):
            record("WARN", "thread", "no '% Thread:' comment at the top of the .tex: write the application's one "
                                     "true argument before ordering bullets (SKILL.md step 4)")
        jd = os.path.join(d, "job_description.txt")
        if not os.path.exists(jd):
            record("WARN", "ats", "no job_description.txt in the folder")
        elif len(open(jd, encoding="utf-8", errors="replace").read().split()) < 150:
            record("WARN", "ats", "job_description.txt is under 150 words: save the posting verbatim and whole")

    if not_run:
        record("WARN", "layout", "NOT CHECKED in this layout (check by eye): " + "; ".join(not_run))
    if a.source_only:
        record("WARN", "render", "NOT CHECKED without a PDF (--source-only): page count, page 1 ending on a "
                                 "whole bullet, the ATS text layer (dashes, garbled glyphs, printed email), "
                                 "the one-line sub-heading. Compile the .tex (Overleaf works), save the PDF "
                                 f"as {name[:-4]}.pdf next to it, and rerun with --no-compile")
    else:
        print("\n--- extracted header (eyeball the centered blocks) ---")
        print("\n".join(lines[:14]))
    return report()


# Each gate in everyday words, for the SUMMARY line a non-technical user reads first.
GATE_WORDS = {
    "facts": "jobs, dates, credentials and contact details", "setup": "setup", "render": "PDF build and page fit", "no-wrap": "headline fits on one line",
    "metadata": "PDF title", "ats": "applicant-tracking readability", "shape": "sentence style",
    "density": "bullet and summary length", "scope": "claims within your recorded scope",
    "evidence": "numbers and skills match your record", "spelling": "name spellings",
    "tagline": "headline wording", "skills": "core skills kept", "thread": "the application's one-line argument", "layout": "checks this layout can't run",
}
SOURCE_ONLY = False


def summary_line(counted, before="sending"):
    """One plain sentence: what failed, what to look at, in GATE_WORDS terms."""
    def names(level):
        return ", ".join(dict.fromkeys(GATE_WORDS.get(g, g) for lv, g, _ in counted if lv == level))
    fails = sum(1 for lv, _, _ in counted if lv == "FAIL")
    warns = sum(1 for lv, _, _ in counted if lv == "WARN")
    if fails:
        out = f"{fails} required check(s) failed ({names('FAIL')}): fix before {before}"
    else:
        out = "all required checks passed" + (" on the .tex; the PDF checks are still to run" if SOURCE_ONLY else "")
    if warns:
        out += f"; {warns} thing(s) to look at ({names('WARN')})"
    return "SUMMARY: " + out + "."


def report(before="sending"):
    print("\n--- gates ---")
    counted = []
    for level, gate, msg in results:
        why = next((r for rx, r in accepted if level == "WARN" and re.search(rx, f"{gate}: {msg}")), None)
        if why:
            print(f"[ACCEPTED] {gate}: {msg} (accepted_warnings: {why})")
        else:
            print(f"[{level}] {gate}: {msg}")
            counted.append((level, gate, msg))
    failed = any(l == "FAIL" for l, _, _ in results)
    print("\nRESULT:", "FAIL" if failed else ("PASS (source only)" if SOURCE_ONLY else "PASS"))
    print(summary_line(counted, before))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
