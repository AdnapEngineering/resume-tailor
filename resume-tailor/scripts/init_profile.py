#!/usr/bin/env python3
"""Set up your resume-tailor profile from your base .tex resume.

Usage:
  python3 resume-tailor/scripts/init_profile.py --resume ~/Documents/resumes/Your_Name_Resume.tex

Writes three files to your profile folder (~/.config/resume-tailor/, or
$RESUME_TAILOR_HOME), outside the skill folder so they're never committed with
the repo:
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
import json
import os
import re
import sys

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def profile_dir():
    return os.path.expanduser(os.environ.get("RESUME_TAILOR_HOME") or "~/.config/resume-tailor")


def strip_comments(tex):
    return "\n".join(re.sub(r"(?<!\\)%.*$", "", ln) for ln in tex.splitlines())


def plain(s):
    s = re.sub(r"\\(textbf|textit|emph|texttt|href\{[^}]*\})\{([^}]*)\}", r"\2", s)
    s = s.replace("\\%", "%").replace("\\&", "&").replace("\\til ", "~").replace("\\til", "~")
    s = re.sub(r"\\mbox\{([^}]*)\}", r"\1", s)
    s = s.replace("--", "–").replace("``", '"').replace("''", '"')
    return " ".join(s.split())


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
    summary = plain(sum_m.group(1)) if sum_m else ""

    # Skills table
    skills_by_cat = []
    all_skill_tokens = []
    for tab in re.findall(r"\\begin\{tabularx\}[^\n]*\n(.*?)\\end\{tabularx\}", body, re.S):
        for r in tab.split("\\\\"):
            if "&" not in r:
                continue
            cat, items_str = r.split("&", 1)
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
            label_m = re.match(r"\s*\{\\bfseries\s*([^}]*)\}\s*(.*)", p, re.S)
            if label_m:
                bullets.append((plain(label_m.group(1)).rstrip(":"), plain(label_m.group(2))))
            else:
                bullets.append(("Bullet", plain(p)))
        companies.append({"name": c_name, "location": c_loc, "roles": roles, "bullets": bullets})

    # Auto-detect skills that appear in the skills table but never in summary or bullets
    prose_text = summary + " " + " ".join(b for c in companies for _, b in c["bullets"])
    skills_only_detected = []
    verified_detected = []
    for tok in all_skill_tokens:
        # check if token appears in prose
        if re.search(r"\b" + re.escape(tok) + r"\b", prose_text, re.I):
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
        lines.append(f"## {comp['name']} ({comp['location']})")
        if role_str:
            lines.append(f"**Roles:** {role_str}")
        lines.append("")
        for label, text in comp["bullets"]:
            lines.append(f"**{label}**")
            lines.append(f"- **Claim:** {text}")
            lines.append("- **Ceiling:** *(TODO: the strongest honest verb and boundary, e.g. 'led the rollout, not the team', 'co-wrote with two analysts', 'my share of a team result')*")
            lines.append("- **Do not write:** *(TODO: overreaches, inflated numbers, or internal names to avoid)*")
            lines.append("")
        lines.append("---")
        lines.append("")

    lines.extend([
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
            lines.append(f"| {label} | {short} ({comp['name']}) |")
    lines.append("")
    return "\n".join(lines)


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


def write(path, text, force, label):
    if os.path.exists(path) and not force:
        print(f"  kept     {path} (already exists; --force overwrites)")
        return False
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"  {label:<8} {path}")
    return True


def main():
    ap = argparse.ArgumentParser(description="Set up your resume-tailor profile from your base .tex resume.")
    ap.add_argument("--resume", required=True, help="Path to your canonical base .tex resume")
    ap.add_argument("--write-evidence-bank", action="store_true", help=argparse.SUPPRESS)  # always on now
    ap.add_argument("--force", action="store_true", help="Overwrite existing profile files")
    a = ap.parse_args()

    tex_path = os.path.abspath(os.path.expanduser(a.resume))
    if not os.path.exists(tex_path):
        print(f"Error: resume file not found at {tex_path}", file=sys.stderr)
        sys.exit(1)

    parsed = parse_resume(tex_path)
    if not parsed["companies"]:
        print("Warning: found no \\company{...}{...} blocks. The skill expects the macros in "
              "templates/Candidate_Name_Resume.tex; ask Claude to convert your resume to that layout.",
              file=sys.stderr)
    out_dir, base_name = os.path.split(tex_path)
    # Convention: First_Last_Resume.tex -> First_Last_resume.tex for variants
    if base_name.endswith("_Resume.tex"):
        var_name = base_name[:-11] + "_resume.tex"
    else:
        var_name = base_name[:-4] + "_variant.tex"

    example_cfg_path = os.path.join(SKILL_DIR, "config.example.json")
    cfg = json.load(open(example_cfg_path, encoding="utf-8")) if os.path.exists(example_cfg_path) else {}
    cfg = {k: v for k, v in cfg.items() if not k.startswith("_")}
    cfg["base_resume"] = tex_path
    cfg["output_dir"] = out_dir
    cfg["variant_filename"] = var_name
    cfg["tagline_parts"] = [p for p in parsed["tagline_parts"] if p]
    cfg["_suggested_skills_only"] = parsed["skills_only_detected"]
    cfg["_note"] = ("Keys starting with _ are ignored. Move any _suggested_skills_only entry you only "
                    "have light exposure to into skills_only; see HOW_TO_CUSTOMIZE.md for each list.")

    prof = profile_dir()
    os.makedirs(prof, exist_ok=True)
    print(f"Profile folder: {prof}")
    write(os.path.join(prof, "config.json"), json.dumps(cfg, indent=2) + "\n", a.force, "wrote")
    n_bullets = sum(len(c["bullets"]) for c in parsed["companies"])
    write(os.path.join(prof, "evidence-bank.md"), build_evidence_bank_draft(parsed, tex_path),
          a.force, "drafted")
    write(os.path.join(prof, "recent-applications.md"), RECENT_APPS, a.force, "wrote")

    print(f"\nFound {len(parsed['companies'])} employer(s), {n_bullets} bullet(s), "
          f"{len(cfg['tagline_parts'])} tagline part(s).")
    if parsed["skills_only_detected"]:
        print(f"Skills in your skills section but no bullet (review for skills_only): "
              f"{', '.join(parsed['skills_only_detected'][:12])}")
    print("\nNext steps:")
    print(f"  1. Fill in the Ceiling / Do not write notes in {os.path.join(prof, 'evidence-bank.md')}.")
    print("     Easiest: ask Claude Code to \"interview me to fill in my resume-tailor evidence bank\".")
    print(f"  2. Review the lists in {os.path.join(prof, 'config.json')} (skills_only, off_surface, do_not_write).")
    print("  3. Check: python3 resume-tailor/scripts/check_variant.py --check-setup")


if __name__ == "__main__":
    main()
