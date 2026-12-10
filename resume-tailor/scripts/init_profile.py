#!/usr/bin/env python3
"""Set up your resume-tailor profile from your resume, in any format.

Usage:
  python3 resume-tailor/scripts/init_profile.py --resume ~/Documents/resumes/Your_Name_Resume.tex

Reads any LaTeX layout (the bundled template gives the most exact draft), Word
.docx, PDF (needs pdftotext), Markdown or plain text. Tailoring itself edits a
LaTeX file, so a non-LaTeX resume drafts the profile now and fills in
base_resume when you rerun this with a .tex version.

Writes three files to your profile folder (~/.config/resume-tailor/,
$RESUME_TAILOR_HOME, or <repo>/.resume-tailor/ with --local), outside the skill
folder so they're never committed with the repo:
  config.json              your base resume path, variant filename, page limit,
                           tagline parts, and empty scope lists for you to fill
                           (skills that appear only in your skills table are
                           listed under "_suggested_skills_only" for review)
  evidence-bank.md         every company, role and bullet from your resume, each
                           with TODO notes for its Ceiling and Do-not-write lines
  recent-applications.md   an empty index of applications you've sent

Existing files are kept unless you pass --force.
Works for any career: nothing here assumes software engineering.
"""
import argparse
import hashlib
import json
import unicodedata
import os
import re
import sys
import tempfile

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


def profile_dir(local=False):
    if local:
        return local_profile_dir()
    env = os.environ.get("RESUME_TAILOR_HOME")
    if env:
        return os.path.expanduser(env)
    loc = local_profile_dir()
    if os.path.exists(os.path.join(loc, "config.json")):
        return loc
    return os.path.expanduser("~/.config/resume-tailor")


def strip_comments(tex):
    return "\n".join(re.sub(r"(?<!\\)%.*$", "", ln) for ln in tex.splitlines())


def plain(s):
    s = re.sub(r"\\(textbf|textit|emph|texttt|href\{[^}]*\})\{([^}]*)\}", r"\2", s)
    s = s.replace("\\%", "%").replace("\\&", "&").replace("\\til ", "~").replace("\\til", "~")
    s = re.sub(r"\\mbox\{([^}]*)\}", r"\1", s)
    s = s.replace("--", "–").replace("``", '"').replace("''", '"')
    return " ".join(s.split())


def label_macros(src):
    """One-argument commands the preamble defines with bold text in them
    (e.g. \\lbl{Growth:}): a bullet label written with one is read like the
    template's {\\bfseries Label:}."""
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
    """A bold label opening a bullet, with the label text as group 1:
    {\\bfseries X}, or \\textbf{X:} or a bold command around 'X:'."""
    alts = [r"\{\\bfseries\s*([^{}]*)\}", r"\\textbf\{([^{}]*:)\}"]
    alts += [rf"\\{re.escape(n)}\{{([^{{}}]*:)\}}" for n in macros]
    return re.compile(r"\s*(?:" + "|".join(alts) + r")\s*(.*)", re.S)


def mentioned(term, text):
    """True when a skill name appears in text as a whole term. \\b can't bound a name that starts or
    ends with a symbol (C++, C#, .NET), so such skills would never count as used in a bullet."""
    return re.search(r"(?<![A-Za-z0-9])" + re.escape(term) + r"(?![A-Za-z0-9])", text, re.I) is not None


def parse_resume(tex_path):
    raw = open(tex_path, encoding="utf-8").read()
    body_m = re.search(r"\\begin\{document\}(.*)\\end\{document\}", strip_comments(raw), re.S)
    body = body_m.group(1) if body_m else strip_comments(raw)

    # Tagline parts
    tagline_parts = []
    sec_m = re.search(r"\\sectionhead\{([^}]*)\}(.*?)(?:\\sectionhead\{|\n\s*\n)", body, re.S)
    role_title = plain(sec_m.group(1)) if sec_m else ""
    if sec_m:
        bf = re.search(r"\\bfseries\s+(.*?)\}\\par", sec_m.group(2), re.S)
        if bf:
            parts = [
                " ".join(re.sub(r"\\,|\$\\cdot\$", " ", p).replace("\\&", "&").split())
                for p in re.split(r"\$\\vert\$", bf.group(1))
            ]
            tagline_parts = parts[1:] if len(parts) > 1 else parts

    # Summary
    sum_m = re.search(r"\\sectionhead\{[^}]*\}.*?\\endgroup(.*?)\\sectionhead", body, re.S)
    if not sum_m:  # a Summary / Profile section of its own, e.g. the sidebar template's \sidesection{Profile}
        sum_m = re.search(r"\\\w*section\*?\{\s*(?:professional\s+|career\s+)?(?:summary|profile|about(?: me)?|overview)"
                          r"\s*\}(.*?)(?=\\\w*section\*?\{|\\switchcolumn|\\end\{paracol\}|$)", body, re.I | re.S)
    summary = plain(re.sub(r"\\par\b|^\s*\{\\raggedright|\}\s*$", "", sum_m.group(1).strip())) if sum_m else ""

    # Skills table
    skills_by_cat = []
    all_skill_tokens = []
    rows = [re.split(r"(?<!\\)&", r, maxsplit=1)  # the column &, not an escaped \& in "APIs \& Services"
            for tab in re.findall(r"\\begin\{tabularx\}[^\n]*\n(.*?)\\end\{tabularx\}", body, re.S)
            for r in tab.split("\\\\") if re.search(r"(?<!\\)&", r)]
    # or a skills command of the layout's own: \skillgroup{Category}{items}, \skillrow{...}{...}
    arg = r"\{((?:[^{}]|\{[^{}]*\})*)\}"
    rows += [list(m) for m in re.findall(r"\\\w*[Ss]kill\w*" + arg + arg, body)]
    for cat, items_str in rows:
        cat_clean = plain(cat).strip()
        items_clean = plain(items_str).strip()
        if cat_clean and items_clean:
            skills_by_cat.append((cat_clean, items_clean))
            for tok in re.split(r",\s*", re.sub(r"\([^)]*\)", "", items_clean)):
                tok = tok.strip()
                if tok and len(tok) > 1:
                    all_skill_tokens.append(tok)

    # Companies and bullets
    companies = []
    label = label_re(label_macros(raw))
    comp_splits = re.split(r"\\company\{([^}]*)\}\{([^}]*)\}", body)
    # comp_splits[0] is before first company; then triples of (name, loc, content)
    for i in range(1, len(comp_splits), 3):
        c_name = plain(comp_splits[i])
        c_loc = plain(comp_splits[i + 1])
        c_content = comp_splits[i + 2]
        c_content = re.split(r"\\sectionhead\{", c_content)[0]
        roles = [
            (plain(m.group(1) + m.group(2)), plain(m.group(3)))
            for m in re.finditer(r"\\roleline\{([^}]*)\}\{([^}]*)\}\{([^}]*)\}", c_content)
        ]
        bullets = []
        for p in re.split(r"\\item\b", c_content)[1:]:
            p = re.split(r"\\end\{itemize\}|\\begin\{itemize\}|\\roleline", p)[0]
            label_m = label.match(p)
            if label_m:
                name = next(g for g in label_m.groups()[:-1] if g is not None)
                bullets.append((plain(name).rstrip(":"), plain(label_m.group(label_m.lastindex))))
            else:
                bullets.append(("Bullet", plain(p)))
        companies.append({"name": c_name, "location": c_loc, "roles": roles, "bullets": bullets})

    # Auto-detect skills that appear in the skills table but never in summary or bullets
    prose_text = summary + " " + " ".join(b for c in companies for _, b in c["bullets"])
    skills_only_detected = []
    verified_detected = []
    for tok in all_skill_tokens:
        # check if token appears in prose
        if mentioned(tok, prose_text):
            verified_detected.append(tok)
        else:
            skills_only_detected.append(tok)

    return {
        "role_title": role_title,
        "tagline_parts": tagline_parts,
        "summary": summary,
        "skills_by_cat": skills_by_cat,
        "companies": companies,
        "verified_detected": verified_detected,
        "skills_only_detected": skills_only_detected,
    }


# ------------------------------------------------------------------ any format
# The template's macros give exact fields. Every other resume (another LaTeX
# layout, Word, PDF, Markdown, plain text) is turned into plain lines and read
# by section headings and bullet markers. The result is a draft: the evidence
# bank interview corrects anything the heuristics got wrong.

SUMMARY_SEC = re.compile(r"^(?:professional |career |executive )?(?:summary|profile|about(?: me)?|overview|objective)$", re.I)
EXPERIENCE_SEC = re.compile(
    r"^(?:(?:professional|work|relevant|clinical|teaching|research|leadership|volunteer|industry)\s+)?"
    r"(?:experience|employment(?: history)?|work history|career history|positions)$"
    r"|^(?:projects|selected projects|leadership|volunteering|volunteer work)$", re.I)
SKILLS_SEC = re.compile(
    r"^(?:(?:technical|core|key|clinical|professional)\s+)?(?:skills|competencies|proficiencies|expertise)"
    r"(?:\s*(?:&|and)\s*(?:tools|certifications|languages))?$|^tools(?: & technologies)?$", re.I)
OTHER_SEC = re.compile(
    r"^(?:education|certifications?|licenses?(?: (?:&|and) certifications)?|awards|honors|publications|"
    r"languages|interests|references|training|affiliations|memberships|courses|coursework)$", re.I)
LOCATION = re.compile(r"(?:[A-Z][\w.'-]*(?: [A-Z][\w.'-]*)*(?:, ?(?:[A-Z]{2}|[A-Z][a-z]+(?: [A-Z][a-z]+)?)| [A-Z]{2})"
                      r"(?: \((?:[Rr]emote|[Hh]ybrid)\))?|Remote|Hybrid)")
MARKS = "-*•▪◦●■–·∙‣⁃"
NOT_MARKS = "'\"%&#@!?.,;:/\\$€£"


def is_mark(ch):
    """A bullet glyph: the usual ones, or any lone symbol / control / private-use
    character. PDFs whose bullet font has no Unicode map extract it as junk
    such as \\x88 or \\uf0b7, depending on the pdftotext version."""
    if ch in MARKS:
        return True
    return ch not in NOT_MARKS and unicodedata.category(ch) in ("Cc", "Co", "So", "Sm", "Pd", "Po")


class _Bullet:
    """Line-start bullet: a mark or "1." / "1)" followed by whitespace."""
    num = re.compile(r"^\s*\d+[.)]\s+")

    def match(self, line):
        t = line.lstrip()
        return bool(self.num.match(line) or (len(t) > 1 and is_mark(t[0]) and t[1].isspace()))

    def sub(self, _repl, line):
        if self.num.match(line):
            return self.num.sub("", line)
        return line.lstrip()[1:].lstrip() if self.match(line) else line


BULLET = _Bullet()


class _LoneMark:
    def match(self, line):
        t = line.strip()
        return len(t) == 1 and is_mark(t)


LONE_MARK = _LoneMark()
DATE = re.compile(
    r"(?:(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s+)?(?:\d{1,2}/)?(?:19|20)\d\d"
    r"\s*(?:-|–|—|to)\s*(?:(?:(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s+)?"
    r"(?:\d{1,2}/)?(?:19|20)\d\d|present|current|now)", re.I)


def latex_to_lines(raw):
    """Any LaTeX layout -> plain lines: headings as '# X', bullets as '- X'."""
    tex = strip_comments(raw)
    m = re.search(r"\\begin\{document\}(.*)\\end\{document\}", tex, re.S)
    body = m.group(1) if m else tex
    bullets = []
    for d in re.finditer(r"\\(?:re)?newcommand\*?\{?\\(\w+)\}?(?:\[\d\])?(?:\[[^\]]*\])?\{", tex):
        depth, i = 1, d.end()
        while i < len(tex) and depth:
            depth += {"{": 1, "}": -1}.get(tex[i], 0)
            i += 1
        defn = tex[d.end():i]
        if re.search(r"\\item\b", defn) and not re.search(r"tabular|\\textbf\{#", defn):
            bullets.append(d.group(1))
    for n in bullets:
        body = re.sub(rf"\\{n}\b", "\n- ", body)
    body = re.sub(r"\\\w*section\*?\{([^}]*)\}", r"\n# \1\n", body)
    body = re.sub(r"\\item\b(?:\[[^\]]*\])?", "\n- ", body)
    body = re.sub(r"\\\\(?:\[[^\]]*\])?|\\newline|\\par\b", "\n", body)
    body = re.sub(r"\\hfill|&", " | ", body)
    body = body.replace("\\%", "%").replace("\\&", "&").replace("\\$", "$").replace("--", "–")
    body = re.sub(r"\\(?:begin|end)\{[^}]*\}(?:\{[^}]*\}|\[[^\]]*\])*", "\n", body)
    body = re.sub(r"\\(?:vspace|hspace)\*?\{[^}]*\}", "", body)
    body = re.sub(r"\}\s*\{", " | ", body)  # \resumeSubheading{Co}{City}{Title}{Dates}
    body = re.sub(r"\\href\{[^}]*\}", "", body)
    for _ in range(4):  # unwrap formatting commands, innermost first
        body = re.sub(r"\\[a-zA-Z]+\*?(?:\[[^\]]*\])?\{([^{}]*)\}\s*(?=\{)", r"\1 | ", body)
        body = re.sub(r"\\[a-zA-Z]+\*?(?:\[[^\]]*\])?\{([^{}]*)\}", r"\1", body)
    body = re.sub(r"\\[a-zA-Z]+\*?", " ", body)
    body = body.replace("{", "").replace("}", "").replace("~", " ")
    return [" ".join(l.split()) for l in body.splitlines()]


def docx_to_lines(path):
    import zipfile
    import html as _html
    xml = zipfile.ZipFile(path).read("word/document.xml").decode("utf-8", "replace")
    lines = []
    for p in re.findall(r"<w:p[ >].*?</w:p>", xml, re.S):
        text = "".join(_html.unescape(t) for t in re.findall(r"<w:t[^>]*>([^<]*)</w:t>", p))
        if not text.strip():
            continue
        if "<w:numPr>" in p:
            text = "- " + text
        elif re.search(r'<w:pStyle w:val="(?:Heading|Title)', p):
            text = "# " + text
        lines.append(" ".join(text.split()))
    return lines


def pdf_to_lines(path):
    import subprocess
    r = subprocess.run(["pdftotext", path, "-"], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if r.returncode != 0:
        sys.exit(f"Error: pdftotext couldn't read {path}: {r.stderr.strip()}")
    return [" ".join(l.split()) for l in r.stdout.splitlines()]


def pdf_is_multi_column(path):
    """True when page 1 has two text columns side by side (a sidebar layout).
    pdftotext reads such a page across both columns, so sidebar lines land in
    the middle of the experience section and the draft can't be trusted.
    A column gutter is an x position that many text lines end before and
    many start after, with few lines crossing it; a one-column resume's
    full-width bullets cross every candidate."""
    import subprocess
    r = subprocess.run(["pdftotext", "-bbox-layout", "-f", "1", "-l", "1", path, "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    pm = re.search(r'<page width="([\d.]+)"', r.stdout)
    if r.returncode != 0 or not pm:
        return False
    width = float(pm.group(1))
    lines = [tuple(float(v) for v in m.groups()) for m in re.finditer(
        r'<line xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)"', r.stdout)]
    if len(lines) < 8:
        return False
    for step in range(20, 81):
        x = width * step / 100
        left = [b for b in lines if b[2] <= x]
        right = [b for b in lines if b[0] >= x]
        crossing = len(lines) - len(left) - len(right)
        if len(left) < 4 or len(right) < 4 or crossing > 0.15 * len(lines):
            continue
        # side by side, not a header above a body: the columns share vertical space
        top, bottom = max(min(b[1] for b in left), min(b[1] for b in right)), \
            min(max(b[3] for b in left), max(b[3] for b in right))
        if bottom - top > 0.3 * (max(b[3] for b in lines) - min(b[1] for b in lines)):
            return True
    return False


def heading_of(line):
    t = re.sub(r"^#+\s*", "", line).strip().strip(":").strip()
    if line.startswith("#") or (t.isupper() and 2 < len(t) < 40 and not DATE.search(t)):
        return t
    if SUMMARY_SEC.match(t) or EXPERIENCE_SEC.match(t) or SKILLS_SEC.match(t) or OTHER_SEC.match(t):
        return t
    return None


def parse_lines(lines):
    """Plain resume lines -> the same shape parse_resume returns."""
    sec, summary, companies, skills_by_cat = None, [], [], []
    header, cur = [], None

    def open_company():
        nonlocal header, cur
        text = re.sub(r"\*\*|__", "", " | ".join(header))
        dm = DATE.search(text)
        date = dm.group(0) if dm else ""
        if dm:
            text = text[:dm.start()] + " | " + text[dm.end():]
        parts = [p.strip(" ,;()") for p in re.split(r"\s*\|\s*|\t|\s{2,}|\s+[—–]\s+", text)]
        parts = [p for p in parts if p]
        loc = next((p for p in parts if LOCATION.fullmatch(p)), "")
        if not loc:  # "Northwind Retail, Austin TX"
            for k, p in enumerate(parts):
                lm = re.search(r",\s*(" + LOCATION.pattern + r")$", p)
                if lm:
                    loc, parts[k] = lm.group(1), p[:lm.start()]
                    break
        rest = [p for p in parts if p != loc]
        cur = {"name": rest[0] if rest else "Employer", "location": loc,
               "roles": [(" / ".join(rest[1:3]) or "Role", date)], "bullets": []}
        companies.append(cur)
        header = []

    pending_mark = False
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        if LONE_MARK.match(line):  # some pdftotext versions put the bullet glyph on its own line
            pending_mark = True
            continue
        if pending_mark:
            line, pending_mark = "- " + line, False
        h = heading_of(line)
        if h:
            sec = ("summary" if SUMMARY_SEC.match(h) else "exp" if EXPERIENCE_SEC.match(h)
                   else "skills" if SKILLS_SEC.match(h) else "other")
            header, cur = [], None
            continue
        if sec == "summary":
            summary.append(BULLET.sub("", line))
        elif sec == "skills":
            cat, sep, items = BULLET.sub("", line).partition(":")
            skills_by_cat.append((cat.strip(), items.strip()) if sep else ("Skills", cat.strip()))
        elif sec == "exp":
            if BULLET.match(line):
                if header or cur is None:
                    open_company()
                btxt = BULLET.sub("", line)
                lm = re.match(r"^(?:\*\*([^*:]{2,40}?):?\*\*:?|([A-Z][A-Za-z&/ -]{1,35}):)\s+([A-Z].*)$", btxt)
                if lm and len((lm.group(1) or lm.group(2)).split()) <= 4:
                    cur["bullets"].append(((lm.group(1) or lm.group(2)).strip(), lm.group(3).strip()))
                else:
                    cur["bullets"].append(("Bullet", btxt))
            elif cur and cur["bullets"] and not header and not DATE.search(line) and (
                    line[:1].islower() or not re.search(r"[.!?]$", cur["bullets"][-1][1])):
                label, text = cur["bullets"][-1]  # a wrapped bullet line (PDF, plain text)
                cur["bullets"][-1] = (label, text + " " + line)
            else:
                header.append(line)
    companies = [c for c in companies if c["bullets"]]

    tokens = [t.strip() for _, items in skills_by_cat for t in re.split(r",\s*|;\s*", re.sub(r"\([^)]*\)", "", items))
              if len(t.strip()) > 1]
    prose = " ".join(summary) + " " + " ".join(b for c in companies for _, b in c["bullets"])
    only = [t for t in tokens if not mentioned(t, prose)]
    return {"role_title": "", "tagline_parts": [], "summary": " ".join(summary),
            "skills_by_cat": skills_by_cat, "companies": companies,
            "verified_detected": [t for t in tokens if t not in only], "skills_only_detected": only}


def read_any(path):
    """Returns (parsed, is_template_tex)."""
    ext = os.path.splitext(path)[1].lower()
    if ext == ".tex":
        raw = open(path, encoding="utf-8").read()
        if re.search(r"\\company\{", raw):
            return parse_resume(path), True
        return parse_lines(latex_to_lines(raw)), False
    if ext == ".docx":
        return parse_lines(docx_to_lines(path)), False
    if ext == ".pdf":
        return parse_lines(pdf_to_lines(path)), False
    return parse_lines(open(path, encoding="utf-8", errors="replace").read().splitlines()), False


def build_evidence_bank_draft(parsed, tex_path):
    lines = [
        "# Evidence bank — verified claims and their locked attribution",
        "",
        f"Auto-drafted from `{tex_path}` by `scripts/init_profile.py`.",
        "Review each bullet below and fill in any **Ceiling** or **Do not write** boundaries so the AI never overclaims your scope.",
        "",
        "---",
        "",
    ]
    for comp in parsed["companies"]:
        role_str = "; ".join(f"{r} ({d})" for r, d in comp["roles"])
        lines.append(f"## {comp['name']}" + (f" ({comp['location']})" if comp["location"] else ""))
        if role_str:
            lines.append(f"**Roles:** {role_str}")
        lines.append("")
        for label, text in comp["bullets"]:
            lines.append(f"**{label}**")
            lines.append(f"- **Claim:** {text}")
            lines.append("- **Ceiling:** *(TODO: the strongest honest verb and boundary, e.g. 'led the rollout, not the team', 'co-wrote with two analysts', 'my share of a team result')*")
            lines.append('- **Do not write:** *(TODO: exact overreaches, inflated numbers, or internal names to block, in quotes — e.g. "managed a team", "Project X")*')
            lines.append("")
        lines.append("---")
        lines.append("")

    lines.extend([
        "## Off-resume evidence (swap-in pool)",
        "",
        "- *(Add verified projects, metrics, or responsibilities that didn't fit on your base resume so tailored variants can swap them in when a posting asks for them — use the same Claim / Ceiling / Do not write lines)*",
        "",
        "---",
        "",
        "## Skills and years",
        "",
        "### 1. Verified skills from your skills section",
    ])
    for cat, items in parsed["skills_by_cat"]:
        lines.append(f"- **{cat}:** {items}")
    lines.extend([
        "",
        "### 2. Skills-list-only (`skills_only` in `config.json` — never in bullets or summary)",
        "- *(Skills you have only light or side-project exposure to: list them here and in `skills_only` in `config.json`)*",
        "",
        "### 3. Off-surface (`off_surface` in `config.json` — never anywhere on the page)",
        "- *(Tools, methods or credentials that postings in your field ask for and you don't have: list them in `off_surface` in `config.json`)*",
        "",
        "---",
        "",
        "## Company / industry exclusions",
        "",
        "- *(Employers or industries you won't apply to; mirror them in `excluded_companies` in `config.json`)*",
        "",
        "---",
        "",
        "## Open metric gaps — never fill these",
        "",
        "- *(List any unrecorded baselines or numbers you don't have so the AI never estimates them)*",
        "",
        "---",
        "",
        "## Requirement → evidence map",
        "",
        "| JD asks for | Reach for |",
        "|---|---|",
    ])
    for comp in parsed["companies"]:
        for label, text in comp["bullets"]:
            short = (text[:90] + "…") if len(text) > 90 else text
            ask_col = "*(fill in skill / requirement)*" if label == "Bullet" else label
            lines.append(f"| {ask_col} | {short} ({comp['name']}) |")
    lines.append("")
    body = "\n".join(lines)
    sig = hashlib.sha256(body.encode("utf-8")).hexdigest()
    return f"{body}\n<!-- auto-draft-sha256: {sig} -->\n"


RECENT_APPS = """# Recent applications: prior materials to reuse

An index of applications you've sent, so a new posting can start from the
closest sibling instead of from the base resume alone. Add an entry only once
you've applied. The files in each folder are the source of truth, not this
index, and the evidence bank still sets the ceiling on every reused line.

**Entry template** (about six short lines):

    ### <Company>: <posting title> (<field or industry>; <location notes>)
    - **Folder / status:** `<Company>/`; tracker <URL> (<status>); letter or none
    - **Title note:** only when choosing between titles or parts, and why
    - **Thesis:** one sentence, plus any summary change
    - **Order and rewrites:** bullet order; rewrites (reused or new); skills-row moves
    - **Not adopted:** posting language left out because it would overclaim
    - **Gaps:** coverage gaps, and any gap decision made

## Find the closest sibling by role type

| Role type | Closest prior applications |
|---|---|

## Title and sub-heading choices already made

| Company | `\\sectionhead` title | Sub-heading |
|---|---|---|

---

## Application entries (newest first)
"""


def is_empty_draft(path):
    """An evidence bank with no claims in it: a draft from a resume the reader
    couldn't split. A rerun replaces it instead of keeping it."""
    with open(path, encoding="utf-8") as f:
        return "**Claim:**" not in f.read()


def is_untouched_non_tex_draft(path):
    """True when evidence-bank.md is still an unmodified auto-draft from a
    non-LaTeX resume (.pdf, .docx, .md, .txt), so rerunning init_profile.py on
    the newly created .tex base resume upgrades it cleanly without losing edits."""
    txt = open(path, encoding="utf-8").read()
    m = re.search(r"\n<!-- auto-draft-sha256: ([0-9a-f]{64}) -->\s*$", txt)
    if not m:
        return False
    src_m = re.search(r"^Auto-drafted from `([^`]+)` by `scripts/init_profile\.py`\.$", txt, re.M)
    if not src_m or src_m.group(1).lower().endswith(".tex"):
        return False
    return hashlib.sha256(txt[:m.start()].encode("utf-8")).hexdigest() == m.group(1)


def write(path, text, force, label):
    if os.path.exists(path) and not force:
        print(f"  kept     {path} (already exists; --force overwrites)")
        return False
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"  {label:<8} {path}")
    return True


def main():
    ap = argparse.ArgumentParser(description="Set up your resume-tailor profile from your resume.")
    ap.add_argument("--resume", required=True,
                    help="Your resume: any LaTeX layout (.tex), Word (.docx), PDF, Markdown or plain text")
    ap.add_argument("--write-evidence-bank", action="store_true", help=argparse.SUPPRESS)  # always on now
    ap.add_argument("--local", action="store_true",
                    help="Store profile and default output_dir in gitignored .resume-tailor/ (for workspace sandboxes)")
    ap.add_argument("--force", action="store_true", help="Overwrite existing profile files")
    a = ap.parse_args()

    src_path = os.path.abspath(os.path.expanduser(a.resume))
    if not os.path.exists(src_path):
        print(f"Error: resume file not found at {src_path}", file=sys.stderr)
        sys.exit(1)

    parsed, is_template = read_any(src_path)
    is_tex = src_path.lower().endswith(".tex")
    out_dir, base_name = os.path.split(src_path)
    stem = os.path.splitext(base_name)[0]
    # Convention: First_Last_Resume.tex -> First_Last_resume.tex for variants
    var_name = (stem[:-7] + "_resume.tex") if stem.endswith("_Resume") else (stem + "_variant.tex")

    is_local = a.local
    prof = profile_dir(local=is_local)
    try:
        os.makedirs(prof, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=prof, prefix=".probe-", delete=True):
            pass
    except OSError:
        if is_local or os.environ.get("RESUME_TAILOR_HOME"):
            raise
        if os.path.exists(os.path.join(prof, "config.json")):
            sys.exit(f"Error: existing profile at {prof} is read-only in this sandbox. "
                     " Grant write access to update it, or pass --local to create a separate workspace profile.")
        is_local = True
        prof = local_profile_dir()
        os.makedirs(prof, exist_ok=True)
        print(f"Note: ~/.config/resume-tailor is read-only in this sandbox; using {prof} (gitignored).")
    else:
        if os.path.abspath(prof) == os.path.abspath(local_profile_dir()) and not os.environ.get("RESUME_TAILOR_HOME"):
            is_local = True
    print(f"Profile folder: {prof}")
    cfg_path = os.path.join(prof, "config.json")

    n_bullets = sum(len(c["bullets"]) for c in parsed["companies"])
    multi_col = src_path.lower().endswith(".pdf") and pdf_is_multi_column(src_path)

    tex_fields = {"base_resume": src_path, "output_dir": out_dir, "variant_filename": var_name} if is_tex else {}
    if os.path.exists(cfg_path) and not a.force:
        cfg = json.load(open(cfg_path, encoding="utf-8"))
        was_unset_base = not cfg.get("base_resume")
        filled = [k for k, v in tex_fields.items() if not cfg.get(k)]
        if is_tex and was_unset_base:
            if cfg.get("output_dir") in ("~/Documents/resumes", os.path.join(prof, "resumes")) and cfg.get("output_dir") != out_dir:
                cfg["output_dir"] = out_dir
                if "output_dir" not in filled:
                    filled.append("output_dir")
            if not cfg.get("tagline_parts") and parsed["tagline_parts"]:
                cfg["tagline_parts"] = [p for p in parsed["tagline_parts"] if p]
                filled.append("tagline_parts")
            if not cfg.get("skills_only") and parsed["skills_only_detected"] != cfg.get("_suggested_skills_only"):
                cfg["_suggested_skills_only"] = parsed["skills_only_detected"]
                filled.append("_suggested_skills_only")
        for k in ("base_resume", "output_dir", "variant_filename"):
            if k in filled and k in tex_fields:
                cfg[k] = tex_fields[k]
        if filled:
            with open(cfg_path, "w", encoding="utf-8") as f:
                f.write(json.dumps(cfg, indent=2) + "\n")
            print(f"  updated  {cfg_path} ({', '.join(filled)}; the rest kept)")
        else:
            print(f"  kept     {cfg_path} (already exists; --force overwrites)")
    else:
        example_cfg_path = os.path.join(SKILL_DIR, "config.example.json")
        cfg = json.load(open(example_cfg_path, encoding="utf-8")) if os.path.exists(example_cfg_path) else {}
        cfg = {k: v for k, v in cfg.items() if not k.startswith("_")}
        if is_local and not is_tex:
            cfg["output_dir"] = os.path.join(prof, "resumes")
        cfg.update({"base_resume": "", "variant_filename": ""}, **tex_fields)
        cfg["tagline_parts"] = [p for p in parsed["tagline_parts"] if p]
        cfg["_suggested_skills_only"] = [] if multi_col else parsed["skills_only_detected"]
        cfg["_note"] = ("Keys starting with _ are ignored. Move any _suggested_skills_only entry you only "
                        "have light exposure to into skills_only; see HOW_TO_CUSTOMIZE.md for each list.")
        write(cfg_path, json.dumps(cfg, indent=2) + "\n", True, "wrote")

    bank = os.path.join(prof, "evidence-bank.md")
    if multi_col:
        print(f"  skipped  {bank} (two-column PDF mixes columns; convert to LaTeX first, then rerun)")
    elif not n_bullets:
        # An empty draft would only block the rerun on the .tex (which never
        # overwrites a bank without --force), so write none.
        print(f"  skipped  {bank} (no bullets found; nothing to draft)")
    else:
        replace_bank = a.force or (
            os.path.exists(bank) and (is_empty_draft(bank) or (is_tex and is_untouched_non_tex_draft(bank)))
        )
        write(bank, build_evidence_bank_draft(parsed, src_path), replace_bank, "drafted")
    write(os.path.join(prof, "recent-applications.md"), RECENT_APPS, a.force, "wrote")

    print(f"\nRead {base_name} ({'template LaTeX' if is_template else 'any-format reader'}): "
          f"{len(parsed['companies'])} employer(s), {n_bullets} bullet(s).")
    if multi_col:
        print("  This PDF has two columns side by side (a sidebar layout). Its text comes out with the\n"
              "  columns mixed together, so don't trust this draft: convert the resume to LaTeX first,\n"
              "  then run init_profile.py --resume <that .tex> to draft the evidence bank from it.")
    elif not n_bullets:
        print("  Found no bullets. Check that experience sits under a heading like 'Experience' and each "
              "achievement starts with a bullet (-, *, •) or \\item. PDFs exported from a browser or design "
              "tool often carry no bullet marks in their text: convert the resume to LaTeX first, then "
              "run init_profile.py --resume <that .tex>.")
    if parsed["skills_only_detected"]:
        print(f"Skills in your skills section but no bullet (review for skills_only): "
              f"{', '.join(parsed['skills_only_detected'][:12])}")
    print("\nNext steps:")
    step = 1
    if not is_tex:
        print(f"  {step}. Tailoring edits and checks a LaTeX file. Ask your agent to convert this resume to LaTeX")
        print("     (keeping your own look, or using resume-tailor/templates/Classic_Resume.tex for a plain")
        print("     black-and-white layout, resume-tailor/templates/Serif_Accent_Resume.tex for the accented")
        print("     layout or resume-tailor/templates/Sidebar_Resume.tex for a sidebar layout), then run")
        print("     init_profile.py --resume <that .tex>: it fills in base_resume")
        print("     and drafts your evidence bank, or keeps the one already drafted.")
        step += 1
    print(f"  {step}. Fill in the Ceiling / Do not write notes in {os.path.join(prof, 'evidence-bank.md')}.")
    print("     Easiest: ask your agent to \"interview me to fill in my resume-tailor evidence bank\".")
    print(f"  {step + 1}. Review the lists in {cfg_path} (skills_only, off_surface, do_not_write).")
    print("  " + str(step + 2) + ". Check: python3 resume-tailor/scripts/check_variant.py --check-setup")


if __name__ == "__main__":
    main()
