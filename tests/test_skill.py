"""End-to-end tests for the resume-tailor scripts.

Run from the repo root:  python3 -m unittest discover -s tests -v

Standard library only. Tests that compile LaTeX are skipped when pdflatex or
pdftotext is missing. Every test uses a throwaway profile folder
(RESUME_TAILOR_HOME), so nothing touches your own ~/.config/resume-tailor.
"""
import html
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import urllib.error
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "resume-tailor", "scripts")
TEMPLATES = os.path.join(ROOT, "resume-tailor", "templates")
FIXTURES = os.path.join(ROOT, "tests", "fixtures")
HAS_TEX = all(shutil.which(t) for t in ("pdflatex", "pdfinfo", "pdftotext"))
needs_tex = unittest.skipUnless(HAS_TEX, "pdflatex/pdfinfo/pdftotext not installed")

TEMPLATE_NAMES = (
    "Classic_Resume.tex",
    "Serif_Accent_Resume.tex",
    "Sidebar_Resume.tex",
    "Leadership_Resume.tex",
)
# Non-software resumes in the template layout, gated alongside the templates:
# the worked example's base (sales) and a test fixture (nursing).
SALES_BASE = os.path.join(ROOT, "examples", "Sam_Okafor_Resume.tex")
NURSE_BASE = os.path.join(FIXTURES, "nurse_resume.tex")
GATED_RESUMES = {
    **{name: os.path.join(TEMPLATES, name) for name in TEMPLATE_NAMES},
    "Sam_Okafor_Resume.tex": SALES_BASE,
    "nurse_resume.tex": NURSE_BASE,
}


def load_script_module(module_name, filename):
    spec = importlib.util.spec_from_file_location(module_name, os.path.join(SCRIPTS, filename))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run(script, *args, home, cwd=None, extra_env=None):
    env = dict(os.environ, RESUME_TAILOR_HOME=home)
    if extra_env:
        env.update(extra_env)
    return subprocess.run([sys.executable, os.path.join(SCRIPTS, script), *args],
                          capture_output=True, text=True, env=env, cwd=cwd)


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def write(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def lines(out, level):
    return [l for l in out.splitlines() if l.startswith(f"[{level}]")]


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="rt-test-")
        self.home = os.path.join(self.tmp, "profile")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def copy(self, src, name=None):
        dst = os.path.join(self.tmp, name or os.path.basename(src))
        shutil.copy(src, dst)
        return dst

    def bank(self):
        with open(os.path.join(self.home, "evidence-bank.md"), encoding="utf-8") as f:
            return f.read()

    def config(self):
        with open(os.path.join(self.home, "config.json"), encoding="utf-8") as f:
            return json.load(f)

    def set_config(self, **kw):
        cfg = self.config()
        cfg.update(kw)
        with open(os.path.join(self.home, "config.json"), "w", encoding="utf-8") as f:
            json.dump(cfg, f)


class TestSkillFile(unittest.TestCase):
    def test_frontmatter_fits_the_skill_format(self):
        text = read(os.path.join(ROOT, "resume-tailor", "SKILL.md"))
        fm = text.split("---")[1]
        fields = dict(l.split(": ", 1) for l in fm.strip().splitlines())
        self.assertEqual(fields["name"], "resume-tailor")
        self.assertLessEqual(len(fields["description"]), 1024, "skill format caps description at 1,024 chars")
        self.assertNotIn("model", fields, "keep frontmatter portable across agy, claude, and codex")
        self.assertNotIn("effort", fields, "keep frontmatter portable across agy, claude, and codex")

    def test_workspace_discovery_and_bundled_templates(self):
        manifest = json.loads(read(os.path.join(ROOT, ".agents", "skills.json")))
        self.assertIn({"path": ".", "include_only": ["resume-tailor"]}, manifest.get("entries", []))
        for rel in ((".agents", "skills", "resume-tailor", "SKILL.md"),
                    (".claude", "skills", "resume-tailor", "SKILL.md")):
            p = os.path.join(ROOT, *rel)
            if os.path.islink(os.path.dirname(p)):
                self.assertEqual(os.path.realpath(p), os.path.realpath(os.path.join(ROOT, "resume-tailor", "SKILL.md")))
        for name in TEMPLATE_NAMES:
            self.assertTrue(os.path.exists(os.path.join(TEMPLATES, name)), name)

    def test_markdown_links_resolve(self):
        docs = (
            os.path.join(ROOT, "README.md"),
            os.path.join(ROOT, "HOW_TO_CUSTOMIZE.md"),
            os.path.join(ROOT, "examples", "README.md"),
            *(os.path.join(ROOT, "docs", f) for f in sorted(os.listdir(os.path.join(ROOT, "docs"))) if f.endswith(".md")),
            os.path.join(ROOT, "resume-tailor", "SKILL.md"),
            os.path.join(ROOT, "resume-tailor", "references", "first-run.md"),
        )
        for doc in docs:
            src = re.sub(r"```.*?```", "", read(doc), flags=re.S)
            base_dir = os.path.dirname(doc)
            for target in re.findall(r"!?\[[^\]]*\]\(([^)]+)\)", src):
                target = target.split("#", 1)[0].strip()
                if not target or re.match(r"^(?:https?|mailto):", target):
                    continue
                resolved = os.path.normpath(os.path.join(base_dir, target))
                self.assertTrue(os.path.exists(resolved), f"broken link '{target}' in {doc}")

    def test_banlist_stays_in_sync_with_bullet_craft_doc(self):
        craft = read(os.path.join(ROOT, "resume-tailor", "references", "bullet-craft.md"))
        sec = re.search(r"## Banlist\s+(.*?)(?=\n## )", craft, re.S)
        self.assertIsNotNone(sec)
        first_para = sec.group(1).strip().split("\n\n")[0]
        doc_terms = {t.lower() for t in re.findall(r"`([^`]+)`", first_para)}
        # "orchestrated" is handled separately as a WARN because of literal workflow orchestration
        self.assertIn("orchestrated", doc_terms)
        doc_hard_fails = doc_terms - {"orchestrated"}
        cv = load_script_module("check_variant_sync", "check_variant.py")
        code_banlist = set(cv.BANLIST)
        self.assertTrue(doc_hard_fails.issubset(code_banlist),
                        f"in bullet-craft.md but missing from check_variant.py BANLIST: {doc_hard_fails - code_banlist}")

    def test_no_personal_files_tracked(self):
        r = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True)
        if r.returncode != 0:
            self.skipTest("not a git checkout")
        tracked = r.stdout.split()
        for path in ("resume-tailor/config.json", "resume-tailor/references/evidence-bank.md",
                     "resume-tailor/references/recent-applications.md"):
            self.assertNotIn(path, tracked)
        self.assertFalse([p for p in tracked if p.startswith(".resume-tailor/")])


class TestInitProfile(Base):
    def test_template_resumes_parse_exactly(self):
        for name, employers in (("Classic_Resume.tex", 2), ("Serif_Accent_Resume.tex", 3),
                                ("nurse_resume.tex", 2), ("Sam_Okafor_Resume.tex", 2),
                                ("Sidebar_Resume.tex", 3), ("Leadership_Resume.tex", 3)):
            with self.subTest(name):
                home = os.path.join(self.tmp, name)
                r = run("init_profile.py", "--resume", GATED_RESUMES[name], home=home)
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertIn(f"template LaTeX): {employers} employer(s)", r.stdout)

    def test_skills_table_keeps_escaped_ampersands(self):
        run("init_profile.py", "--resume", os.path.join(TEMPLATES, "Serif_Accent_Resume.tex"), home=self.home)
        self.assertIn("- **APIs & Services:** REST, gRPC & Protocol Buffers", self.bank())

    def test_starter_lists_are_empty(self):
        run("init_profile.py", "--resume", os.path.join(TEMPLATES, "Serif_Accent_Resume.tex"), home=self.home)
        cfg = self.config()
        for key in ("skills_only", "off_surface", "do_not_write", "custom_scope_fails"):
            self.assertEqual(cfg[key], [], key)
        self.assertTrue(cfg["_suggested_skills_only"])

    def test_any_format(self):
        docx = os.path.join(self.tmp, "lee.docx")
        paras = [("h", "Experience"), ("", "Northwind Retail, Austin TX"),
                 ("", "Lifecycle Marketing Manager, 05/2022 - Present"),
                 ("b", "Rebuilt the welcome series, lifting repeat purchase 11%."),
                 ("b", "Ran 40+ A/B tests, raising open rate from 21% to 29%."),
                 ("h", "Skills"), ("", "HubSpot, Klaviyo, SQL")]
        ppr = {"h": '<w:pPr><w:pStyle w:val="Heading1"/></w:pPr>',
               "b": '<w:pPr><w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr></w:pPr>', "": ""}
        xml = ('<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
               + "".join(f"<w:p>{ppr[k]}<w:r><w:t>{t}</w:t></w:r></w:p>" for k, t in paras)
               + "</w:body></w:document>")
        with zipfile.ZipFile(docx, "w") as z:
            z.writestr("word/document.xml", xml)
        cases = [
            ("nurse.txt", 2, 3, "## Mercy General Hospital (Sacramento, CA)", "Registered Nurse, Medical ICU (06/2019 - Present)"),
            ("sales.md", 2, 3, "## Brightline Software (Denver, CO)", "Senior Account Executive (Mar 2021 - Present)"),
            ("jake_style.tex", 1, 2, "## Northwind Retail (Austin, TX)", "Lifecycle Marketing Manager (05/2022 - Present)"),
            ("plain_article.tex", 1, 2, "## Brightline Software (Denver, CO)", "Senior Account Executive (03/2021 - Present)"),
            (docx, 1, 2, "## Northwind Retail (Austin TX)", "Lifecycle Marketing Manager (05/2022 - Present)"),
        ]
        for src, employers, bullets, heading, role in cases:
            with self.subTest(os.path.basename(src)):
                home = os.path.join(self.tmp, "p-" + os.path.basename(src))
                path = src if os.path.isabs(src) else os.path.join(FIXTURES, src)
                r = run("init_profile.py", "--resume", path, home=home)
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertIn(f"{employers} employer(s), {bullets} bullet(s)", r.stdout)
                bank = read(os.path.join(home, "evidence-bank.md"))
                self.assertIn(heading, bank)
                self.assertIn(role, bank)

    def test_skills_named_with_symbols_count_as_used_in_bullets(self):
        ip = load_script_module("init_profile", "init_profile.py")
        parsed = ip.parse_lines(["# Experience", "Acme | Engineer | 2020 - 2023",
                                 "- Built pricing services in C++ and C# on .NET, with Node.js tooling.",
                                 "# Skills", "Languages: C++, C#, .NET, Node.js, Python"])
        self.assertEqual(parsed["skills_only_detected"], ["Python"])
        self.assertEqual(parsed["verified_detected"], ["C++", "C#", ".NET", "Node.js"])
        self.assertTrue(ip.mentioned("C#", "React and C# services"))

    def test_wrapped_text_bullet_is_joined(self):
        run("init_profile.py", "--resume", os.path.join(FIXTURES, "nurse.txt"), home=self.home)
        self.assertIn("cutting 30-day readmissions 14%.", self.bank())

    @needs_tex
    def test_one_and_two_column_pdfs(self):
        # 1-column PDF drafts cleanly and is NOT flagged as multi-column
        tex1 = self.copy(os.path.join(FIXTURES, "plain_article.tex"))
        subprocess.run(["pdflatex", "-interaction=nonstopmode", os.path.basename(tex1)],
                       cwd=self.tmp, capture_output=True)
        pdf1 = tex1[:-4] + ".pdf"
        r1 = run("init_profile.py", "--resume", pdf1, home=self.home)
        raw = subprocess.run(["pdftotext", pdf1, "-"], capture_output=True, text=True).stdout
        self.assertIn("1 employer(s), 2 bullet(s)", r1.stdout, f"pdftotext output was:\n{raw!r}")
        self.assertNotIn("two columns", r1.stdout)
        self.assertTrue(os.path.exists(os.path.join(self.home, "evidence-bank.md")))

        # 2-column PDF (with real bullets and sidebar skills) is flagged and skips scrambled drafts
        home2 = os.path.join(self.tmp, "profile2")
        tex2 = self.copy(os.path.join(TEMPLATES, "Sidebar_Resume.tex"))
        subprocess.run(["pdflatex", "-interaction=nonstopmode", os.path.basename(tex2)],
                       cwd=self.tmp, capture_output=True)
        r2 = run("init_profile.py", "--resume", tex2[:-4] + ".pdf", home=home2)
        self.assertEqual(r2.returncode, 0, r2.stderr)
        self.assertIn("two columns side by side", r2.stdout)
        self.assertFalse(os.path.exists(os.path.join(home2, "evidence-bank.md")))
        cfg2 = json.loads(read(os.path.join(home2, "config.json")))
        self.assertEqual(cfg2["_suggested_skills_only"], [])

    def test_empty_bank_is_replaced_by_the_tex_draft(self):
        os.makedirs(self.home)
        write(os.path.join(self.home, "evidence-bank.md"), "# Evidence bank\n\nno claims yet\n")
        r = run("init_profile.py", "--resume", os.path.join(FIXTURES, "plain_article.tex"), home=self.home)
        self.assertIn("drafted", r.stdout)
        self.assertIn("**Claim:**", self.bank())

    def test_lone_bullet_glyph_lines(self):
        txt = os.path.join(self.tmp, "r.txt")
        write(txt, "Experience\nBrightline Software\nAccount Executive\n03/2021 - Present\n"
                   "•\nClosed $4.2M in new ARR.\n\u2219\nBuilt a renewal playbook.\n")
        r = run("init_profile.py", "--resume", txt, home=self.home)
        self.assertIn("1 employer(s), 2 bullet(s)", r.stdout)

    def test_unmapped_bullet_glyphs(self):
        # what pdftotext gives for a bullet font with no Unicode map (Ubuntu CI: \x88)
        txt = os.path.join(self.tmp, "r.txt")
        write(txt, "Experience\nBrightline Software\nAccount Executive\n03/2021 - Present\n"
                   "\x88 Closed $4.2M in new ARR.\n\uf0b7 Built a renewal playbook.\n"
                   "$4.2M is not a bullet line\n")
        r = run("init_profile.py", "--resume", txt, home=self.home)
        self.assertIn("1 employer(s), 2 bullet(s)", r.stdout)
        self.assertIn("Closed $4.2M in new ARR.", self.bank())

    def test_text_first_then_tex_keeps_the_bank(self):
        run("init_profile.py", "--resume", os.path.join(FIXTURES, "sales.md"), home=self.home)
        self.assertEqual(self.config()["base_resume"], "")
        with open(os.path.join(self.home, "evidence-bank.md"), "a", encoding="utf-8") as f:
            f.write("\nmy own note\n")
        tex = self.copy(os.path.join(FIXTURES, "plain_article.tex"), "Dana_Cruz_Resume.tex")
        r = run("init_profile.py", "--resume", tex, home=self.home)
        self.assertIn("updated", r.stdout)
        self.assertEqual(self.config()["base_resume"], tex)
        self.assertEqual(self.config()["variant_filename"], "Dana_Cruz_resume.tex")
        self.assertIn("my own note", self.bank())

    def test_untouched_non_tex_draft_upgrades_on_tex_rerun(self):
        run("init_profile.py", "--resume", os.path.join(FIXTURES, "sales.md"), home=self.home)
        self.assertEqual(self.config()["tagline_parts"], [])
        self.assertNotIn("| Bullet |", self.bank())
        tex_dir = os.path.join(self.tmp, "resumes")
        os.makedirs(tex_dir)
        tex = os.path.join(tex_dir, "Sam_Okafor_Resume.tex")
        shutil.copy(SALES_BASE, tex)
        r = run("init_profile.py", "--resume", tex, home=self.home)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("drafted", r.stdout)
        self.assertIn("**New Business**", self.bank())
        cfg = self.config()
        self.assertEqual(cfg["base_resume"], tex)
        self.assertEqual(cfg["output_dir"], tex_dir)
        self.assertIn("Pipeline Generation", cfg["tagline_parts"])

    def test_labeled_plain_text_bullets_populate_requirement_map(self):
        txt = os.path.join(self.tmp, "labeled.txt")
        write(txt, "Experience\nCedarline Logistics\nOperations Manager\n05/2021 - Present\n"
                   "• Onboarding Redesign: Rebuilt the handoff in Salesforce, cutting onboarding time 32%.\n"
                   "• Audited 9,000+ tickets to isolate top blockers.\n")
        r = run("init_profile.py", "--resume", txt, home=self.home)
        self.assertEqual(r.returncode, 0, r.stderr)
        bank = self.bank()
        self.assertIn("| Onboarding Redesign | Rebuilt the handoff", bank)
        self.assertIn("| *(fill in skill / requirement)* | Audited 9,000+ tickets", bank)
        self.assertNotIn("| Bullet |", bank)

    def test_never_writes_into_the_skill_folder(self):
        before = sorted(os.listdir(os.path.join(ROOT, "resume-tailor", "references")))
        run("init_profile.py", "--resume", os.path.join(TEMPLATES, "Serif_Accent_Resume.tex"), home=self.home)
        self.assertEqual(before, sorted(os.listdir(os.path.join(ROOT, "resume-tailor", "references"))))

    def test_local_profile_works_in_workspace_sandbox(self):
        ws = os.path.join(self.tmp, "workspace")
        fake_home = os.path.join(self.tmp, "home")
        os.makedirs(ws)
        os.makedirs(fake_home)
        env = {k: v for k, v in os.environ.items() if k not in ("RESUME_TAILOR_HOME", "RESUME_TAILOR_CONFIG")}
        env["HOME"] = fake_home
        r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "init_profile.py"),
                            "--local", "--resume", os.path.join(FIXTURES, "sales.md")],
                           capture_output=True, text=True, env=env, cwd=ws)
        self.assertEqual(r.returncode, 0, r.stderr)
        local_prof = os.path.join(ws, ".resume-tailor")
        cfg = json.loads(read(os.path.join(local_prof, "config.json")))
        self.assertEqual(os.path.realpath(cfg["output_dir"]), os.path.realpath(os.path.join(local_prof, "resumes")))
        # check_variant.py discovers .resume-tailor automatically without RESUME_TAILOR_HOME
        chk = subprocess.run([sys.executable, os.path.join(SCRIPTS, "check_variant.py"), "--check-setup"],
                             capture_output=True, text=True, env=env, cwd=ws)
        self.assertIn("config loaded from", chk.stdout)
        self.assertIn(os.path.join(".resume-tailor", "config.json"), chk.stdout)

    def test_existing_global_profile_is_kept_and_moved_template_resolves(self):
        ws = os.path.join(self.tmp, "ws_existing")
        fake_home = os.path.join(self.tmp, "home_existing")
        glob_prof = os.path.join(fake_home, ".config", "resume-tailor")
        os.makedirs(ws)
        os.makedirs(glob_prof)
        old_tpl_path = os.path.join(ROOT, "templates", "Classic_Resume.tex")
        write(os.path.join(glob_prof, "config.json"), json.dumps({"base_resume": old_tpl_path}))
        write(os.path.join(glob_prof, "evidence-bank.md"), "**Claim:** Kept.\n")
        env = {k: v for k, v in os.environ.items() if k not in ("RESUME_TAILOR_HOME", "RESUME_TAILOR_CONFIG")}
        env["HOME"] = fake_home
        chk = subprocess.run([sys.executable, os.path.join(SCRIPTS, "check_variant.py"), "--check-setup"],
                             capture_output=True, text=True, env=env, cwd=ws)
        self.assertIn(os.path.join(glob_prof, "config.json"), chk.stdout)
        self.assertIn(os.path.join("resume-tailor", "templates", "Classic_Resume.tex"), chk.stdout)

    @unittest.skipIf(os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0), "POSIX non-root chmod test")
    def test_readonly_home_falls_back_to_local_profile(self):
        ws = os.path.join(self.tmp, "ro_workspace")
        ro_home = os.path.join(self.tmp, "ro_home")
        os.makedirs(ws)
        os.makedirs(ro_home)
        os.chmod(ro_home, 0o555)
        try:
            env = {k: v for k, v in os.environ.items() if k not in ("RESUME_TAILOR_HOME", "RESUME_TAILOR_CONFIG")}
            env["HOME"] = ro_home
            r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "init_profile.py"),
                                "--resume", os.path.join(FIXTURES, "sales.md")],
                               capture_output=True, text=True, env=env, cwd=ws)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertTrue(os.path.exists(os.path.join(ws, ".resume-tailor", "config.json")))
        finally:
            os.chmod(ro_home, 0o755)


class TestAnyCareer(Base):
    """Setup loses nothing: every job and credential reaches the bank, or is reported."""

    def setup_from(self, path):
        r = run("init_profile.py", "--resume", path, "--force", home=self.home)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout, self.bank()

    def test_jobs_and_credentials_reach_the_bank(self):
        cases = {
            "electrician.txt": (
                ["Bright Electric | Journeyman Electrician | 2018 - Present", "SIERRA ELECTRIC | Apprentice Electrician | 2014 - 2018",
                 "US Army | Sergeant | 2010 - 2014"],
                ["**Claim:** Trained two apprentices.", "**Claim:** Hung and trimmed panels", "**Claim:** Pulled wire",
                 "**Licenses:** Nevada Journeyman Electrician License, exp 2027 *(TODO", "**Licenses:** OSHA 30",
                 "**Forklift Tickets:** Class IV"]),
            "teacher.md": (
                ["Lincoln High School | Math Teacher | Aug 2018 - Present", "Oak Middle School | Substitute Teacher | 2017 - 2018",
                 "Pine High School | Student Teacher | Jan 2017 - May 2017"],
                ["**Licensure:** Oregon Teaching License, Mathematics 6-12", "**Education:** M.Ed., Portland State University, 2017",
                 "**Awards:** Teacher of the Year, 2022"]),
            "new_grad.txt": (
                ["Cascade Credit Union | Finance Intern | Jun 2025 - Aug 2025", "Target | Cashier | 2023 - 2025",
                 "Campus Library | Desk Assistant | 2022 - 2023", "Food Bank of Lane County | Driver | 2024 - Present"],
                ["B.A. in Economics, University of Oregon, 2026", "nothing is listed under this job", "**Certifications:** Food Handler Card"]),
        }
        for name, (jobs, bank_has) in cases.items():
            with self.subTest(name):
                out, bank = self.setup_from(os.path.join(FIXTURES, name))
                for job in jobs:
                    self.assertIn(job, out)
                for text in bank_has:
                    self.assertIn(text, bank)

    def test_private_details_stay_out_and_are_reported(self):
        out, bank = self.setup_from(os.path.join(FIXTURES, "electrician.txt"))
        self.assertNotIn("88213", bank)
        self.assertNotIn("Bob Ray", bank)
        self.assertIn("CHECK: left a license or certificate number out", out)
        self.assertIn("CHECK: section 'FORKLIFT TICKETS' isn't one it knows", out)
        ip = load_script_module("init_profile_numbers", "init_profile.py")
        for line, kept in (("RN (Texas) #TX-882134", "RN (Texas)"), ("EPA 608 Universal", "EPA 608 Universal"),
                           ("OSHA 30, 2024", "OSHA 30, 2024"), ("PE License Number: 45821, Ohio", "PE License, Ohio")):
            self.assertEqual(ip.without_license_number(line), kept)

    def test_word_headings_for_employers_are_not_sections(self):
        para = lambda text, style="": f'<w:p>{f"<w:pPr><w:pStyle w:val={chr(34)}{style}{chr(34)}/></w:pPr>" if style else ""}<w:r><w:t>{text}</w:t></w:r></w:p>'
        doc = para("Experience", "Heading1") + para("Harbor Cafe", "Heading2") + para("Line Cook, 2019 - 2023") \
            + para("Cooked 200 covers a night on the grill station.") + para("Education", "Heading1") + para("GED, 2018")
        path = os.path.join(self.tmp, "cook.docx")
        with zipfile.ZipFile(path, "w") as z:
            z.writestr("word/document.xml", f"<w:document><w:body>{doc}</w:body></w:document>")
        out, bank = self.setup_from(path)
        self.assertIn("Harbor Cafe | Line Cook | 2019 - 2023", out)
        self.assertIn("**Claim:** Cooked 200 covers a night", bank)
        self.assertIn("**Education:** GED, 2018", bank)

    def test_wrapped_text_is_not_taken_for_a_heading_or_a_job(self):
        ip = load_script_module("init_profile_wrap", "init_profile.py")
        for line in ("customer experience", "Customer Experience", "Director of Guest Experience", "experience."):
            self.assertIsNone(ip.heading_of(line), line)
        for line in ("Sales Experience", "Clinical Rotations", "Licenses & Certifications", "Areas of Expertise", "Career Highlights"):
            self.assertEqual(ip.heading_of(line), line)
        for line in ("Lead Generation Specialist", "Bright Electric, Reno, NV", "Staff Nurse, Med-Surg"):
            self.assertFalse(ip.says_what_they_did(line), line)

    def test_licenses_are_never_suggested_as_light_exposure_skills(self):
        self.setup_from(NURSE_BASE)
        self.assertFalse({"RN", "BLS", "CCRN"} & set(self.config()["_suggested_skills_only"]))
        self.assertIn("**Certifications:** RN (California, Washington), CCRN, BLS, ACLS, NIHSS", self.bank())

    def test_hands_on_verbs_open_a_bullet(self):
        cv = load_script_module("check_variant_verbs", "check_variant.py")
        for verb in "chart wire weld cook dispatch precept greet stock discharge enroll transcribe".split():
            self.assertTrue(cv.opens_with_verb(verb, True), verb)
            self.assertFalse(cv.opens_with_verb(verb, False), verb)
        self.assertTrue(cv.opens_with_verb("hung", False))


class TestCompare(Base):
    """--compare: what changed when a resume was converted to LaTeX."""
    ORIGINAL = """# Jordan Ellis
Sacramento, CA | (555) 014-7720 | jordan.ellis@example.com
## Summary
Critical care nurse.
## Experience
### Mercy General Hospital
Charge Nurse, Medical ICU | Jan 2022 - Present
- Ran staffing and bed flow for 32 beds on 3 shifts a week, coordinating admissions with the ED and rapid response team.
### St. Vincent Medical Center
Staff Nurse, Medical-Surgical | Jun 2016 - Apr 2019
- Precepted 11 new-graduate nurses.
## Education
Bachelor of Science in Nursing, University of Washington
## Licenses
RN (California, Washington) #123456
TNCC
"""

    def compare(self, original, tex=NURSE_BASE):
        return run("check_variant.py", tex, "--compare", original, home=self.home)

    def test_slips_in_the_conversion_are_listed(self):
        path = os.path.join(self.tmp, "original.md")
        write(path, self.ORIGINAL)
        r = self.compare(path)
        self.assertEqual(r.returncode, 0, r.stderr)
        missing, rest = r.stdout.split("In the LaTeX version, not in the original")
        for says in ("education or credential: TNCC", "date: Jun 2016 - Apr 2019", "figure: 11"):
            self.assertIn(says, missing)
        for same in ("Mercy General", "Charge Nurse", "Jan 2022", "Bachelor", "RN (California", "014-7720", "123456"):
            self.assertNotIn(same, missing)
        for says in ("job title: Registered Nurse", "education or credential: CCRN, BLS, ACLS, NIHSS", "date: 06/2016 - 05/2019", "figure: 60+"):
            self.assertIn(says, rest)
        self.assertIn("- Precepted 11 new-graduate nurses.", rest)

    @needs_tex
    def test_a_faithful_copy_has_no_differences(self):
        for tex in (NURSE_BASE, os.path.join(TEMPLATES, "Classic_Resume.tex"), os.path.join(TEMPLATES, "Sidebar_Resume.tex")):
            with self.subTest(os.path.basename(tex)):
                copy = self.copy(tex)
                subprocess.run(["pdflatex", "-interaction=batchmode", os.path.basename(copy)], cwd=self.tmp, capture_output=True)
                r = self.compare(copy[:-4] + ".pdf", tex)
                self.assertIn("SUMMARY: no differences found", r.stdout)
        # the same resume with en-dash dates, an approximate figure and a running header
        tex = os.path.join(self.tmp, "dashes.tex")
        src = read(NURSE_BASE).replace("06/2019 - 01/2022", "Jun 2019 -- Jan 2022").replace("entries 30\\%", "entries \\til 30\\%")
        write(tex, src.replace("\\begin{document}", "\\AtEndDocument{\\newpage Jordan Ellis\\hfill Page 2\\par}\n\\begin{document}"))
        subprocess.run(["pdflatex", "-interaction=batchmode", "dashes.tex"], cwd=self.tmp, capture_output=True)
        self.assertIn("SUMMARY: no differences found", self.compare(tex[:-4] + ".pdf", tex).stdout)

    def test_an_unreadable_original_says_so(self):
        empty = os.path.join(self.tmp, "scan.txt")
        write(empty, "page 1")
        self.assertIn("almost no text", self.compare(empty).stderr)
        self.assertEqual(self.compare(os.path.join(self.tmp, "none.docx")).returncode, 2)


class TestCheckSetup(Base):
    def test_fresh_install_fails_with_instructions(self):
        r = run("check_variant.py", "--check-setup", home=self.home)
        self.assertEqual(r.returncode, 1)
        self.assertTrue(any("no config.json" in l for l in lines(r.stdout, "FAIL")))

    def test_counts_todos_after_init(self):
        run("init_profile.py", "--resume", os.path.join(TEMPLATES, "Serif_Accent_Resume.tex"), home=self.home)
        r = run("check_variant.py", "--check-setup", home=self.home)
        self.assertTrue(any("22 TODO note(s) across 11 claim(s)" in l for l in lines(r.stdout, "WARN")), r.stdout)

    def test_names_missing_latex_packages(self):
        if not shutil.which("kpsewhich"):
            self.skipTest("kpsewhich not installed")
        tex = self.copy(os.path.join(TEMPLATES, "Serif_Accent_Resume.tex"), "A_B_Resume.tex")
        run("init_profile.py", "--resume", tex, home=self.home)
        src = read(tex).replace(
            "\\usepackage{needspace}", "\\usepackage{needspace,nosuchpkg-rt}")
        write(tex, src)
        r = run("check_variant.py", "--check-setup", home=self.home)
        self.assertTrue(any("nosuchpkg-rt" in l and "tlmgr install" in l for l in lines(r.stdout, "FAIL")), r.stdout)


@needs_tex
class TestGate(Base):
    """Compiles each bundled template and jake_style.tex once in setUpClass so
    source-level checks can share compiled PDFs via --no-compile, while PDF
    layout/text-layer checks still run full pdflatex passes."""

    @classmethod
    def setUpClass(cls):
        cls.cache_dir = tempfile.mkdtemp(prefix="rt-compiled-")
        cache_home = os.path.join(cls.cache_dir, "home")
        cls.template_runs = {}
        for name, src in GATED_RESUMES.items():
            dst = os.path.join(cls.cache_dir, name)
            shutil.copy(src, dst)
            cls.template_runs[name] = run("check_variant.py", dst, "--base", dst,
                                          home=cache_home, cwd=cls.cache_dir)
        jake_dst = os.path.join(cls.cache_dir, "jake_style.tex")
        shutil.copy(os.path.join(FIXTURES, "jake_style.tex"), jake_dst)
        run("check_variant.py", jake_dst, "--base", jake_dst, home=cache_home, cwd=cls.cache_dir)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.cache_dir, ignore_errors=True)

    def gate(self, tex, *extra):
        return run("check_variant.py", tex, *extra, home=self.home, cwd=os.path.dirname(tex))

    def stage_cached(self, cached_name, dst_path=None):
        """Copy a pre-compiled .tex + .pdf pair and keep pdf mtime >= tex mtime."""
        src_tex = os.path.join(self.cache_dir, cached_name)
        src_pdf = src_tex[:-4] + ".pdf"
        dst_tex = dst_path or os.path.join(self.tmp, cached_name)
        os.makedirs(os.path.dirname(dst_tex), exist_ok=True)
        dst_pdf = dst_tex[:-4] + ".pdf"
        shutil.copy(src_tex, dst_tex)
        shutil.copy(src_pdf, dst_pdf)
        now = os.path.getmtime(dst_tex)
        os.utime(dst_pdf, (now + 1, now + 1))
        return dst_tex

    def write_fresh_pdf(self, tex_path, content):
        """Write modified .tex and touch its paired .pdf for fast --no-compile source checks."""
        write(tex_path, content)
        pdf = tex_path[:-4] + ".pdf"
        if os.path.exists(pdf):
            now = os.path.getmtime(tex_path)
            os.utime(pdf, (now + 1, now + 1))

    def test_templates_pass_against_themselves(self):
        for name in GATED_RESUMES:
            with self.subTest(name):
                r = self.template_runs[name]
                self.assertEqual(r.returncode, 0, r.stdout[-1500:])
                self.assertFalse(lines(r.stdout, "WARN"), f"{name} base vs itself should be clean:\n{r.stdout}")

    def test_no_compile_warns_when_pdf_is_stale(self):
        tex = self.stage_cached("Classic_Resume.tex")
        pdf = tex[:-4] + ".pdf"
        old = os.path.getmtime(tex) - 60
        os.utime(pdf, (old, old))
        r = self.gate(tex, "--no-compile", "--base", tex)
        self.assertTrue(any("PDF is older than the .tex" in l for l in lines(r.stdout, "WARN")), r.stdout)

    def test_own_label_and_skills_commands(self):
        # a recreated layout's own bold-label and skills commands, instead of the template's forms
        tex = self.copy(os.path.join(TEMPLATES, "Serif_Accent_Resume.tex"), "Casey_Nguyen_Resume.tex")
        src = read(tex).replace("\\newcommand{\\til}", "\\newcommand{\\lbl}[1]{{\\color{gold}\\bfseries #1}}\n"
                                "\\newcommand{\\skillgroup}[2]{{\\bfseries #1}\\par #2\\par}\n\\newcommand{\\til}")
        src = re.sub(r"\\item \{\\bfseries ([^}]*:)\}", r"\\item \\lbl{\1}", src)
        src = src.replace("\\item Built Java", "\\item \\textbf{Banking APIs:} Built Java")
        src = re.sub(r"\\noindent\\begin\{tabularx\}.*?\\end\{tabularx\}",
                     lambda m: "\n".join("\\skillgroup{%s}{%s}" % tuple(
                         x.strip() for x in re.split(r"(?<!\\)&", r.strip().rstrip("\\"), maxsplit=1))
                         for r in m.group(0).split("\n")[1:-1]), src, flags=re.S)
        write(tex, src)
        run("init_profile.py", "--resume", tex, home=self.home)
        bank = self.bank()
        self.assertIn("**Event Streaming**", bank)
        self.assertIn("**Banking APIs**", bank)
        self.assertIn("- **Languages:** Go, Python, Java, SQL, Bash", bank)
        r = self.gate(tex, "--base", tex)
        self.assertEqual(r.returncode, 0, r.stdout[-1500:])
        self.assertFalse(lines(r.stdout, "WARN"), r.stdout[-1500:])

    def test_uppercase_role_heading_is_found(self):
        tex = self.copy(os.path.join(TEMPLATES, "Serif_Accent_Resume.tex"))
        write(tex, read(tex).replace("\\bfseries #1\\par}", "\\bfseries \\MakeUppercase{#1}\\par}", 1))
        r = self.gate(tex, "--base", tex)
        self.assertFalse(lines(r.stdout, "WARN"), r.stdout[-1500:])
        self.assertTrue(any("sub-heading renders as 1 line" in l for l in lines(r.stdout, "PASS")))

    def test_accepted_warnings(self):
        base = self.stage_cached("jake_style.tex", os.path.join(self.tmp, "Lee_Park_Resume.tex"))
        run("init_profile.py", "--resume", base, home=self.home)
        self.set_config(accepted_warnings=[{"pattern": "NOT CHECKED in this layout",
                                            "reason": "no role heading in this layout"}])
        r = self.gate(base, "--no-compile", "--base", base)
        self.assertFalse(any("NOT CHECKED" in l for l in lines(r.stdout, "WARN")), r.stdout[-1500:])
        self.assertTrue(any("NOT CHECKED" in l and "no role heading" in l for l in lines(r.stdout, "ACCEPTED")))
        self.set_config(accepted_warnings=[{"pattern": "NOT CHECKED"}])  # no reason: refused, and said so
        r = self.gate(base, "--no-compile", "--base", base)
        self.assertTrue(any("needs a pattern and a reason" in l for l in lines(r.stdout, "WARN")))

    def test_sidebar_template_drafts_summary_and_skills(self):
        run("init_profile.py", "--resume", os.path.join(TEMPLATES, "Sidebar_Resume.tex"), home=self.home)
        bank = self.bank()
        self.assertIn("- **Infrastructure & Cloud:** AWS (EKS, RDS, SQS, S3, Lambda)", bank)
        self.assertIn("Distributed Systems & Event Streaming", self.config()["tagline_parts"])

    def test_keywords_extract_beside_a_sidebar_and_fail_when_missing(self):
        # each of these wraps across a main-column line next to sidebar text
        tex = self.stage_cached("Sidebar_Resume.tex")
        kw = os.path.join(self.tmp, "keywords.txt")
        write(kw, "exactly-once writes\nsub-minute status updates\nhash-partitioned PostgreSQL shards\n# gap: NetSuite\n")
        r = self.gate(tex, "--no-compile", "--base", tex, "--keywords", kw)
        self.assertEqual(r.returncode, 0)
        self.assertTrue(any("3/3 JD keywords extract" in l and "NetSuite" in l for l in lines(r.stdout, "PASS")),
                        r.stdout[-800:])
        # A placed keyword not in the PDF text layer must hard-FAIL
        write(kw, "exactly-once writes\nNonexistentQuantumFramework\n")
        r_fail = self.gate(tex, "--no-compile", "--base", tex, "--keywords", kw)
        self.assertEqual(r_fail.returncode, 1)
        self.assertTrue(any("1/2 JD keywords extract" in l and "NonexistentQuantumFramework" in l
                            for l in lines(r_fail.stdout, "FAIL")), r_fail.stdout[-800:])

    def test_keywords_match_whole_terms_not_parts_of_longer_words(self):
        cv = load_script_module("check_variant", "check_variant.py")
        flat = "built dashboards in javascript and typescript, reactive forms, scalable postgresql apis; mentored two"
        for kw in ("Java", "React", "Scala", "Script", "SQL"):  # each only inside a longer word: not placed
            with self.subTest(missing=kw):
                self.assertFalse(cv.keyword_extracts(kw, flat))
        for kw in ("JavaScript", "TypeScript", "API", "Mentor", "PostgreSQL", "reactive forms"):
            with self.subTest(present=kw):
                self.assertTrue(cv.keyword_extracts(kw, flat))
        self.assertTrue(cv.keyword_extracts("C++", "wrote c++ services"))
        self.assertTrue(cv.keyword_extracts("Front-End", "led frontend work"))  # hyphens ignored both ways
        for kw in ("HTML", "CSS"):  # a version number after a name still counts: "HTML5/CSS3"
            with self.subTest(versioned=kw):
                self.assertTrue(cv.keyword_extracts(kw, "angular, rxjs, html5/css3/scss"))

    def test_keyword_gate_fails_a_fragment_of_a_longer_word_and_passes_inflections(self):
        # On a real PDF: "API" (printed "APIs") and "Mentor" ("Mentored") count; "Kube" (only inside
        # "Kubernetes") used to pass as a substring too
        tex = self.stage_cached("Sidebar_Resume.tex")
        kw = os.path.join(self.tmp, "keywords.txt")
        write(kw, "Kubernetes\nAPI\nMentor\nKube\n")
        r = self.gate(tex, "--no-compile", "--base", tex, "--keywords", kw)
        self.assertEqual(r.returncode, 1)
        self.assertTrue(any("3/4 JD keywords extract" in l and "'Kube'" in l for l in lines(r.stdout, "FAIL")),
                        r.stdout[-800:])

    def test_source_only_runs_the_tex_checks_without_a_pdf(self):
        # A chat app's sandbox may have no LaTeX: the .tex checks still run, the PDF ones are listed
        base = self.copy(os.path.join(TEMPLATES, "Classic_Resume.tex"))
        run("init_profile.py", "--resume", base, home=self.home)
        var = os.path.join(self.tmp, "so", "Sam_resume.tex")
        os.makedirs(os.path.dirname(var))
        write(var, read(base))
        kw = os.path.join(self.tmp, "kw.txt")
        write(kw, "mid-market\n")
        r = self.gate(var, "--source-only", "--base", base, "--keywords", kw)
        self.assertEqual(r.returncode, 0, r.stdout[-1500:])
        self.assertIn("RESULT: PASS (source only)", r.stdout)
        self.assertIn("PDF checks are still to run", r.stdout)
        self.assertTrue(any("NOT CHECKED without a PDF" in l and "--no-compile" in l
                            for l in lines(r.stdout, "WARN")), r.stdout[-1500:])
        self.assertTrue(any("1/1 JD keywords appear in the .tex text" in l for l in lines(r.stdout, "PASS")))
        self.assertFalse(os.path.exists(var[:-4] + ".pdf"))  # nothing compiled
        # the source checks still bite: a stuffed keyword list and an em-dash aside fail
        write(kw, "mid-market\nKubernetes\n")
        src = read(base)
        line = "cutting median customer onboarding time 32\\% across 180+ mid-market accounts."
        self.assertIn(line, src)
        write(var, src.replace(line, line[:-1] + " --- a big win.", 1))
        bad = self.gate(var, "--source-only", "--base", base, "--keywords", kw)
        self.assertEqual(bad.returncode, 1)
        fails = "\n".join(lines(bad.stdout, "FAIL"))
        self.assertIn("'Kubernetes'", fails)
        self.assertIn("em-dash", fails)
        self.assertIn("SUMMARY: 2 required check(s) failed (applicant-tracking readability, sentence style)",
                      bad.stdout)

    def test_summary_line_names_gates_in_plain_words(self):
        tex = self.stage_cached("Classic_Resume.tex")
        r = self.gate(tex, "--no-compile", "--base", tex)
        summary = [l for l in r.stdout.splitlines() if l.startswith("SUMMARY: ")]
        self.assertEqual(len(summary), 1, r.stdout[-800:])
        self.assertTrue(summary[0].startswith("SUMMARY: all required checks passed"), summary)
        self.assertNotIn("still to run", summary[0])

    def test_config_lists_catch_violations(self):
        base = self.copy(NURSE_BASE)
        run("init_profile.py", "--resume", base, home=self.home)
        self.set_config(off_surface=["Cerner"], skills_only=["Spanish"], forbidden_sections=["Objective"],
                        do_not_write=[{"pattern": r"\bmanaged the unit\b", "reason": "led, never managed"}],
                        misspelled=[{"pattern": r"\bEPIC\b", "right": "Epic"}])
        os.makedirs(os.path.join(self.tmp, "toApply", "Mercy"))
        var = os.path.join(self.tmp, "toApply", "Mercy", "Jordan_Ellis_resume.tex")
        src = read(base)
        src = src.replace("Rebuilt the ICU-to-floor discharge checklist",
                          "Managed the unit and rebuilt the EPIC discharge checklist in Cerner and Spanish", 1)
        src = src.replace("readmissions 14\\%", "readmissions 15\\%")
        src = src.replace("\\sectionhead{Professional Experience}",
                          "\\sectionhead{Objective}\nSeeking a role.\n\n\\sectionhead{Professional Experience}", 1)
        write(var, src)
        r = self.gate(var, "--base", base)
        fails = "\n".join(lines(r.stdout, "FAIL"))
        self.assertEqual(r.returncode, 1)
        for expect in ("skills-only term(s)", "Cerner", "led, never managed", "'EPIC'",
                       "'Objective' section", "lost: ['14%']"):
            self.assertIn(expect, fails)

    def test_summary_opening_senior_is_caught_in_every_layout(self):
        # the summary is read past \vspace, {\raggedright and a \summaryhead heading
        for name, opening in (("nurse_resume.tex", "Critical care registered nurse"),
                              ("Classic_Resume.tex", "Operations and program manager"),
                              ("Leadership_Resume.tex", "Engineering manager with 12 years")):
            with self.subTest(name):
                base = self.copy(GATED_RESUMES[name])
                var = self.stage_cached(name, os.path.join(self.tmp, "v_" + name))
                self.write_fresh_pdf(var, read(base).replace(opening, "Senior " + opening, 1))
                r = self.gate(var, "--no-compile", "--base", base)
                self.assertTrue(any("summary opens 'Senior'" in l for l in lines(r.stdout, "FAIL")), r.stdout[-800:])

    def test_certification_lists_are_not_shape_checked(self):
        # a Professional Development list of course names is not a set of accomplishment bullets
        base = self.copy(os.path.join(TEMPLATES, "Leadership_Resume.tex"), "Jordan_Reyes_Resume.tex")
        src = read(base).replace(
            "{\\bfseries Certifications:} Project Management Professional (PMP)",
            "{\\bfseries Professional Development:}\n\\begin{itemize}\n\\item Systems Engineering Fundamentals Course\n"
            "\\item Leadership Development Program (in progress)\n\\end{itemize}\nProject Management Professional (PMP)")
        write(base, src)
        r = self.gate(base, "--base", base)
        self.assertEqual(r.returncode, 0, r.stdout[-1500:])
        self.assertFalse(lines(r.stdout, "WARN"), r.stdout[-1500:])
        # experience bullets are still shape-checked
        self.write_fresh_pdf(base, src.replace("Grew the team from 3 to 9", "Growing the team from 3 to 9"))
        r = self.gate(base, "--no-compile", "--base", base)
        self.assertTrue(any("opens with 'growing'" in l for l in lines(r.stdout, "WARN")), r.stdout[-1500:])

    def test_shape_banlist_and_unescaped_percent_gates(self):
        base = self.copy(os.path.join(TEMPLATES, "Classic_Resume.tex"))
        run("init_profile.py", "--resume", base, home=self.home)
        var = self.stage_cached("Classic_Resume.tex", os.path.join(self.tmp, "shape_var.tex"))
        src = read(base)
        # Inject: unescaped %, em-dash aside, >1 semicolon, >1 participial -ing, first person,
        # banlist hit ("Spearheaded", "synergy"), "orchestrated" WARN, process ending WARN, and a noun opening.
        bad_items = (
            "\\item {\\bfseries Bad One:} Spearheaded synergy --- I partnered with teams; "
            "saving 12 hours per week; driving adoption, reducing churn, cutting time 32%.\n"
            "\\item {\\bfseries Bad Two:} Solo ops owner who orchestrated workflows and collaborated with stakeholders."
        )
        mutated = src.replace(
            "\t\t\\item {\\bfseries Onboarding Redesign:} Rebuilt the implementation handoff between sales, "
            "solutions, and support in Salesforce and Asana, cutting median customer onboarding time 32\\% "
            "across 180+ mid-market accounts.",
            bad_items,
            1,
        )
        self.write_fresh_pdf(var, mutated)
        r = self.gate(var, "--no-compile")
        self.assertEqual(r.returncode, 1)
        fails = "\n".join(lines(r.stdout, "FAIL"))
        warns = "\n".join(lines(r.stdout, "WARN"))
        for expect_fail in ("unescaped %", "em-dash aside", "2 semicolons (max 1)",
                            "2 participial clauses (max 1)", "first person", "banlist hits"):
            self.assertIn(expect_fail, fails)
        for expect_warn in ("ends on process", "'orchestrated'", "opens with 'solo'"):
            self.assertIn(expect_warn, warns)

        # Adding "Solo ops owner" to noun_opening_allowlist suppresses the noun-opening WARN
        self.set_config(noun_opening_allowlist=["Solo ops owner"])
        r_allow = self.gate(var, "--no-compile")
        self.assertNotIn("opens with 'solo'", "\n".join(lines(r_allow.stdout, "WARN")))

    def test_density_warns_on_long_bullet_sentence_and_summary(self):
        base = self.copy(os.path.join(TEMPLATES, "Classic_Resume.tex"))
        run("init_profile.py", "--resume", base, home=self.home)
        var = self.stage_cached("Classic_Resume.tex", os.path.join(self.tmp, "density_var.tex"))
        src = read(base)
        # 1) Long summary (> 75 words)
        orig_summ = (
            "Operations and program manager with 7 years of experience running cross-functional delivery, "
            "vendor transitions, and reporting infrastructure for B2B software and logistics teams. Turns "
            "manual, spreadsheet-driven processes into systems that hold up under growth, from customer "
            "onboarding to billing and renewals reporting. Works across sales, finance, "
            "and support to land multi-team programs on schedule."
        )
        long_summ = orig_summ + " " + " ".join(["Delivered measurable workflow gains across regional teams."] * 6)
        self.assertIn(orig_summ, src)
        # 2) Long bullet (> 60 words) containing a single sentence over 45 words
        orig_bullet = (
            "\t\t\\item {\\bfseries Onboarding Redesign:} Rebuilt the implementation handoff between sales, "
            "solutions, and support in Salesforce and Asana, cutting median customer onboarding time 32\\% "
            "across 180+ mid-market accounts."
        )
        long_bullet = (
            "\t\t\\item {\\bfseries Onboarding Redesign:} Rebuilt the implementation handoff between sales, "
            "solutions, engineering, and customer support in Salesforce and Asana across North America and Europe "
            "with standardized launch milestones, automated escalation triggers, weekly backlog audits, executive "
            "readiness reviews, partner signoff gates, and shared client checklists that cut median customer "
            "onboarding time 32\\% across 180+ mid-market accounts. Added quarterly template reviews, post-launch "
            "retrospectives, and cross-regional training guides adopted across every delivery squad."
        )
        self.assertIn(orig_bullet, src)
        mutated = src.replace(orig_summ, long_summ, 1).replace(orig_bullet, long_bullet, 1)
        self.write_fresh_pdf(var, mutated)
        r = self.gate(var, "--no-compile")
        # Density checks are WARNs only (exit 0), never hard FAILs
        self.assertEqual(r.returncode, 0, r.stdout)
        warns = "\n".join(lines(r.stdout, "WARN"))
        self.assertIn("summary is", warns)
        self.assertIn("target <= 60", warns)
        self.assertIn("over 45", warns)
        self.assertIn("bullet and summary length", r.stdout)

    def test_a_figure_with_a_percent_inside_a_comment_is_not_unescaped(self):
        base = self.copy(os.path.join(TEMPLATES, "Classic_Resume.tex"))
        run("init_profile.py", "--resume", base, home=self.home)
        var = self.stage_cached("Classic_Resume.tex", os.path.join(self.tmp, "comment_var.tex"))
        src = read(base)
        line = ("cutting median customer onboarding time 32\\% "
                "across 180+ mid-market accounts.")
        self.assertIn(line, src)
        self.write_fresh_pdf(var, src.replace(line, line + " % was 25% before the Q3 rework", 1))
        r = self.gate(var, "--no-compile", "--base", base)
        self.assertNotIn("unescaped %", "\n".join(lines(r.stdout, "FAIL")), r.stdout[-800:])
        # a real one on the same line is still caught: "40% faster" prints as "40" in LaTeX
        self.write_fresh_pdf(var, src.replace(line, line.replace("32\\%", "32%"), 1))
        r_bad = self.gate(var, "--no-compile", "--base", base)
        self.assertIn("unescaped %", "\n".join(lines(r_bad.stdout, "FAIL")))

    def test_render_ats_and_nowrap_pdf_failures(self):
        # 1) Page-count limit failure (Serif_Accent_Resume.tex renders to 2 pages)
        cand = self.stage_cached("Serif_Accent_Resume.tex", os.path.join(self.tmp, "cand_limit.tex"))
        r_pages = self.gate(cand, "--no-compile", "--base", cand, "--max-pages", "1")
        self.assertEqual(r_pages.returncode, 1)
        self.assertTrue(any("2 page(s) (limit 1)" in l for l in lines(r_pages.stdout, "FAIL")), r_pages.stdout)

        # 2) Wrapped tagline (no-wrap FAIL), en-dash date range (ats FAIL), and hidden mailto link (ats FAIL)
        var = self.copy(os.path.join(TEMPLATES, "Classic_Resume.tex"), "ats_fail.tex")
        src = read(var)
        src = src.replace(
            "Process Redesign \\,$\\vert$\\, Cross-Functional Delivery",
            "Enterprise Cross-Functional Program Delivery \\& Executive Governance \\,$\\vert$\\, "
            "Global Vendor Lifecycle Optimization \\& Strategic ERP Transformations",
            1,
        )
        src = src.replace("04/2023 - Present", "04/2023 -- Present", 1)
        src = src.replace(
            "\\href{mailto:taylor.morgan@example.com}{taylor.morgan@example.com}",
            "\\href{mailto:hidden.address@example.com}{Email Me}",
            1,
        )
        write(var, src)
        r_ats = self.gate(var)
        self.assertEqual(r_ats.returncode, 1)
        fails = "\n".join(lines(r_ats.stdout, "FAIL"))
        self.assertIn("sub-heading wraps (must be 1 line)", fails)
        self.assertIn("date range with a Unicode dash", fails)
        self.assertIn("email hidden.address@example.com is only in a link, not printed text", fails)

        # 3) Mid-bullet page-1 split WARN on a 2-page gold template (regression test for PR #13 contpage header)
        split_tex = self.copy(os.path.join(TEMPLATES, "Serif_Accent_Resume.tex"), "split_bullet.tex")
        filler = (" across fifteen regional fulfillment clusters with deterministic replay verification" * 20)
        orig = read(split_tex)
        self.assertIn("and interviewed 30+ backend candidates.", orig)
        write(split_tex, orig.replace("and interviewed 30+ backend candidates.",
                                      "and interviewed 30+ backend candidates" + filler + ".", 1))
        r_split = self.gate(split_tex)
        self.assertTrue(any("page 2 may open mid-bullet" in l for l in lines(r_split.stdout, "WARN")),
                        r_split.stdout[-1200:])

    def test_leadership_metrics_must_survive(self):
        # "from 14 to 9 weeks" and "20-month" are metrics: dropping them fails
        base = self.copy(os.path.join(TEMPLATES, "Leadership_Resume.tex"))
        write(base, read(base).replace("saved 5 weeks per program.",
                                       "cut test time from 14 to 9 weeks on a 20-month program."))
        var = self.stage_cached("Leadership_Resume.tex", os.path.join(self.tmp, "v.tex"))
        self.write_fresh_pdf(var, read(base).replace("from 14 to 9 weeks on a 20-month program", "on one program"))
        r = self.gate(var, "--no-compile", "--base", base)
        fails = "\n".join(lines(r.stdout, "FAIL"))
        self.assertIn("14to9weeks", fails)
        self.assertIn("20-month", fails)

    def test_summary_years_claims_are_metrics(self):
        # an inflated total, or a secondary skill given more years, is caught like any re-rounded figure
        base = self.copy(os.path.join(TEMPLATES, "Serif_Accent_Resume.tex"))
        for old, new, lost in (
            ("8 years of experience", "10 years of experience", "8years"),
            ("including 5 years running Go and Python services on Kubernetes",
             "including 8 years running Kubernetes", "5years"),
        ):
            with self.subTest(new):
                var = self.stage_cached("Serif_Accent_Resume.tex", os.path.join(self.tmp, "v.tex"))
                self.write_fresh_pdf(var, read(base).replace(old, new, 1))
                r = self.gate(var, "--no-compile", "--base", base)
                self.assertEqual(r.returncode, 1)
                self.assertTrue(any("lost:" in l and lost in l for l in lines(r.stdout, "FAIL")), r.stdout[-1000:])
        var = self.stage_cached("Serif_Accent_Resume.tex", os.path.join(self.tmp, "v.tex"))
        self.write_fresh_pdf(var, read(base).replace("8 years of experience", "10 years of experience", 1))
        r = self.gate(var, "--no-compile", "--base", base)
        self.assertTrue(any("neither the base nor the evidence bank" in l and "10years" in l
                            for l in lines(r.stdout, "WARN")), r.stdout[-1000:])

    def test_skills_outside_base_and_bank_warn(self):
        # re-ordering, relabeling, trimming a parenthetical and adding an honest qualifier are fine;
        # a skill in neither the base nor the bank is not
        base = self.copy(os.path.join(TEMPLATES, "Serif_Accent_Resume.tex"))
        run("init_profile.py", "--resume", base, home=self.home)
        bank_file = os.path.join(self.home, "evidence-bank.md")
        write(bank_file, read(bank_file) + "\n- **Personal projects:** Rust (a CLI for log parsing)\n")
        src = read(base)
        src = src.replace("Languages & Go, Python, Java, SQL, Bash",
                          "Programming & Python, Go, SQL, Rust (personal projects), Elixir")
        src = src.replace("AWS (EKS, RDS, SQS, S3, Lambda)", "AWS (EKS, S3)")
        var = self.stage_cached("Serif_Accent_Resume.tex", os.path.join(self.tmp, "Casey_resume.tex"))
        self.write_fresh_pdf(var, src)
        r = self.gate(var, "--no-compile", "--base", base)
        warn = [l for l in lines(r.stdout, "WARN") if "neither the base nor evidence-bank.md" in l]
        self.assertEqual(len(warn), 1, r.stdout[-1500:])
        self.assertIn("['Elixir']", warn[0])
        # the same skill with no bank entry is reported too
        write(bank_file, read(bank_file).replace("Rust (a CLI for log parsing)", ""))
        r = self.gate(var, "--no-compile", "--base", base)
        self.assertTrue(any("['Rust', 'Elixir']" in l for l in lines(r.stdout, "WARN")), r.stdout[-1500:])

    def test_skills_only_terms_allowed_in_an_itemized_skills_list(self):
        # Jake-style layouts write the skills list as \item lines: those aren't bullets
        base = self.stage_cached("jake_style.tex", os.path.join(self.tmp, "Lee_Park_Resume.tex"))
        src = read(base).replace("\\section{Skills}\nHubSpot, Klaviyo, SQL, Meta Ads",
                                 "\\section{Technical Skills}\n\\begin{itemize}\n"
                                 "\\item \\textbf{Tools}{: HubSpot, Klaviyo, SQL, Meta Ads, Python (coursework)}\n"
                                 "\\end{itemize}")
        self.write_fresh_pdf(base, src)
        run("init_profile.py", "--resume", base, home=self.home)
        self.set_config(skills_only=["Python"])
        r = self.gate(base, "--no-compile", "--base", base)
        self.assertTrue(any("skills-only terms stay in the skills list" in l for l in lines(r.stdout, "PASS")),
                        r.stdout[-1500:])
        var = os.path.join(self.tmp, "v.tex")
        shutil.copy(base[:-4] + ".pdf", var[:-4] + ".pdf")
        self.write_fresh_pdf(var, src.replace("Rebuilt the welcome series in HubSpot",
                                              "Rebuilt the welcome series in HubSpot and Python"))
        r = self.gate(var, "--no-compile", "--base", base)
        self.assertTrue(any("skills-only term(s)" in l and "Python" in l for l in lines(r.stdout, "FAIL")),
                        r.stdout[-1500:])

    def test_pdftitle_must_match_heading(self):
        tex = self.stage_cached("Serif_Accent_Resume.tex", os.path.join(self.tmp, "v_title.tex"))
        self.write_fresh_pdf(tex, read(tex).replace("--- Senior Backend", "--- Staff Backend"))
        r = self.gate(tex, "--no-compile")
        self.assertTrue(any("pdftitle" in l for l in lines(r.stdout, "FAIL")))

    def test_own_layout_lists_unrun_checks_and_still_gates(self):
        base = self.copy(os.path.join(FIXTURES, "jake_style.tex"), "Lee_Park_Resume.tex")
        run("init_profile.py", "--resume", base, home=self.home)
        self.set_config(skills_only=["Klaviyo"])
        var = self.stage_cached("jake_style.tex", os.path.join(self.tmp, "Lee_Park_resume.tex"))
        self.write_fresh_pdf(var, read(base).replace("series in HubSpot", "series in Klaviyo"))
        r = self.gate(var, "--no-compile", "--base", base)
        self.assertTrue(any("NOT CHECKED in this layout" in l for l in lines(r.stdout, "WARN")))
        self.assertTrue(any("Klaviyo" in l for l in lines(r.stdout, "FAIL")))

    def test_worked_example_passes_and_matches_checked_in_gate_txt(self):
        ex = os.path.join(self.tmp, "example")
        shutil.copytree(os.path.join(ROOT, "examples", "ledgerly-senior-ae"), ex)
        r = run("check_variant.py", "Sam_Okafor_resume.tex", "--base",
                SALES_BASE, "--keywords", "keywords.txt",
                home=self.home, cwd=ex)
        self.assertEqual(r.returncode, 0, r.stdout[-1500:])
        self.assertTrue(any("open asks" in l and "$100K" in l for l in lines(r.stdout, "WARN")))
        self.assertTrue(any(re.search(r"10/10 JD keywords extract", l) for l in lines(r.stdout, "PASS")))
        recorded_gates = [l for l in read(os.path.join(ex, "gate.txt")).splitlines() if l.startswith("[")]
        actual_gates = [l for l in r.stdout.splitlines() if l.startswith("[")]
        self.assertEqual(actual_gates, recorded_gates, "examples/ledgerly-senior-ae/gate.txt drifted from check_variant.py")

    def test_evidence_bank_parser_reads_wrapped_do_not_write_lines_and_skips_unverified_sections(self):
        cv = load_script_module("check_variant", "check_variant.py")
        bank = os.path.join(self.tmp, "evidence-bank.md")
        write(bank, "\n".join([
            "## Northwind Health",
            "- **Claim:** Cut discharge time 25% across 2 units.",
            '- **Do not write:** "led the hospital rollout", or anything implying',
            '  ownership of "the Epic migration".',
            "- **Ceiling:** co-led with the unit manager",
            "<!-- \"a hidden note\" -->",
            "## Open metric gaps — never fill these",
            "- Baseline behind 91% compliance",
            "---",
            "## Skills and years",
            "- *(TODO: list skills)*",
            "- Epic, Cerner",
        ]) + "\n")
        positive, blocked = cv.parse_evidence_bank(bank)
        self.assertEqual(blocked, ["led the hospital rollout", "the Epic migration"])  # the wrapped line too
        self.assertIn("25%", positive)
        self.assertIn("co-led with the unit manager", positive)
        for kept_out in ("91%", "Do not write", "TODO", "hidden note"):
            self.assertNotIn(kept_out, positive)
        self.assertIn("Epic, Cerner", positive)  # a --- ends the skipped section
        self.assertEqual(cv.parse_evidence_bank(os.path.join(self.tmp, "missing.md")), ("", []))

    def test_custom_scope_fails_and_missing_pdftitle(self):
        base = self.copy(os.path.join(TEMPLATES, "Classic_Resume.tex"))
        run("init_profile.py", "--resume", base, home=self.home)
        self.set_config(custom_scope_fails=[
            {"pattern": r"\bmid-market accounts\b", "gate": "attribution", "reason": "say 'my book of accounts'"}])
        var = self.stage_cached("Classic_Resume.tex", os.path.join(self.tmp, "custom_var.tex"))
        src = read(base)
        self.assertIn("pdftitle=", src)
        self.write_fresh_pdf(var, re.sub(r"pdftitle=\{[^}]*\},?", "", src, count=1))
        r = self.gate(var, "--no-compile", "--base", base)
        self.assertEqual(r.returncode, 1)
        self.assertTrue(any(l.startswith("[FAIL] attribution:") and "my book of accounts" in l
                            for l in lines(r.stdout, "FAIL")), r.stdout[-800:])
        self.assertIn("no pdftitle", "\n".join(lines(r.stdout, "WARN")))

    def test_a_word_broken_at_its_own_hyphen_warns(self):
        """Without \\exhyphenpenalty a line may end on "cross-", which extracts as "crossfunctional"."""
        src = read(os.path.join(TEMPLATES, "Classic_Resume.tex"))
        bullets = "".join(f"\\item Rebuilt {'x' * n} " + "cross-functional " * 30 + "handoffs.\n" for n in range(1, 13, 2))
        src = src.replace("\\end{itemize}", bullets + "\\end{itemize}", 1)
        fixed, broken = os.path.join(self.tmp, "fixed.tex"), os.path.join(self.tmp, "broken.tex")
        write(fixed, src)
        write(broken, re.sub(r"\\exhyphenpenalty=\d+.*", "", src))
        says = "broken across lines at their own hyphen: ['cross-functional'] (an ATS may read 'crossfunctional'"
        self.assertTrue(any(says in l for l in lines(self.gate(broken).stdout, "WARN")))
        self.assertNotIn("at their own hyphen", self.gate(fixed).stdout)

    def test_broken_compounds_reads_what_the_parser_reads(self):
        broken = load_script_module("check_variant_compounds", "check_variant.py").broken_compounds
        for source, reading, says in (
            ("cut time-to-launch by half", "cut time-tolaunch by half", {"time-to-launch": "time-tolaunch"}),
            ("a React micro-frontend", "a React micro-\nfrontend", {"micro-frontend": "microfrontend"}),
            ("a React micro-frontend", "a React\nmicro-frontend", {}),
            ("follow-up and followup", "follow-up and followup", {}),  # the page has both spellings
            ("onboarding work", "onboarding work", {}),
            ("reports to 5--10-minute", "reports to 5\u201310-minute", {}),
        ):
            with self.subTest(source):
                self.assertEqual(broken(source, reading), says)

    def test_templates_never_break_a_word_at_its_hyphen(self):
        for name, path in GATED_RESUMES.items():
            if "nurse" not in name:
                self.assertRegex(read(path), r"(?m)^\\exhyphenpenalty=10000", name)

    def test_missing_pdf_with_no_compile_is_a_fail_not_a_crash(self):
        base = self.copy(os.path.join(TEMPLATES, "Classic_Resume.tex"))
        run("init_profile.py", "--resume", base, home=self.home)
        r = self.gate(base, "--no-compile")
        self.assertEqual(r.returncode, 1)
        self.assertTrue(any("no PDF at" in l for l in lines(r.stdout, "FAIL")), r.stdout[-400:])
        self.assertNotIn("Traceback", r.stderr)

    def test_evidence_bank_do_not_write_enforced_and_excluded_from_metrics(self):
        base = self.copy(NURSE_BASE)
        run("init_profile.py", "--resume", base, home=self.home)
        bank_file = os.path.join(self.home, "evidence-bank.md")
        bank_txt = (read(bank_file)
                    + '\n- **Claim:** Precepted 18 float nurses across 2 telemetry units, cutting orientation time 25%.\n'
                    + '- **Do not write:** "managed the ICU" or "cut readmissions 78%."\n'
                    + '\n## Open metric gaps — never fill these\n- Baseline behind 91% compliance\n')
        write(bank_file, bank_txt)
        var = self.stage_cached("nurse_resume.tex", os.path.join(self.tmp, "Jordan_Ellis_resume.tex"))
        src = read(base).replace(
            "Rebuilt the ICU-to-floor discharge checklist",
            "Managed the ICU and rebuilt the ICU-to-floor discharge checklist (78\\%, 91\\%, 25\\%)",
            1,
        )
        self.write_fresh_pdf(var, src)
        r = self.gate(var, "--no-compile", "--base", base)
        self.assertEqual(r.returncode, 1)
        self.assertTrue(any("Managed the ICU" in l and "evidence-bank.md" in l for l in lines(r.stdout, "FAIL")),
                        r.stdout[-1000:])
        warns = "\n".join(lines(r.stdout, "WARN"))
        self.assertIn("78%", warns)
        self.assertIn("91%", warns)
        self.assertNotIn("25%", warns)

    def test_dropping_or_swapping_entire_bullet_warns_or_passes_with_drop_tag(self):
        base = self.copy(os.path.join(TEMPLATES, "Classic_Resume.tex"))
        run("init_profile.py", "--resume", base, home=self.home)
        with open(os.path.join(self.home, "evidence-bank.md"), "a", encoding="utf-8") as f:
            f.write("\n## Off-resume evidence (swap-in pool)\n"
                    "- **Claim:** Built a vendor scorecard across 40+ carriers, cutting SLA misses 45%.\n")
        var_dir = os.path.join(self.tmp, "toApply", "Acme")
        var = self.stage_cached("Classic_Resume.tex", os.path.join(var_dir, "Taylor_Morgan_resume.tex"))
        write(os.path.join(var_dir, "job_description.txt"), "https://example.com/job\n" + ("word " * 160))
        dropped = ("\t\t\\item {\\bfseries Support Operations:} Audited 9,000+ Zendesk tickets to isolate top setup "
                   "blockers, published 25 self-serve runbooks, and lowered onboarding ticket volume 24\\% over two quarters.")
        swapped = ("% Base: Classic_Resume.tex | https://example.com/job | 2026-12-09\n% Thread: runs vendors at scale\n"
                   + read(base).replace(dropped,
                                        "\t\t\\item {\\bfseries Vendor Operations:} Built a vendor scorecard across "
                                        "40+ carriers, cutting SLA misses 45\\%."))
        self.assertNotIn("9,000+", swapped)
        self.write_fresh_pdf(var, swapped)
        # Without # drop:, omitting an entire bullet warns rather than hard-failing
        r1 = self.gate(var, "--no-compile", "--base", base)
        self.assertEqual(r1.returncode, 0, r1.stdout[-1200:])
        self.assertTrue(any("omitted with dropped bullet" in l and "24%" in l and "9,000+" in l
                            for l in lines(r1.stdout, "WARN")), r1.stdout[-1200:])
        # With # drop: in keywords.txt, it passes cleanly with zero WARNs
        kw = os.path.join(var_dir, "keywords.txt")
        write(kw, "Salesforce\n# drop: 9,000+, 24%\n")
        r2 = self.gate(var, "--no-compile", "--base", base, "--keywords", kw)
        self.assertEqual(r2.returncode, 0, r2.stdout[-1200:])
        self.assertFalse(lines(r2.stdout, "WARN"), r2.stdout[-1200:])
        self.assertTrue(any("omitted in approved drop" in l for l in lines(r2.stdout, "PASS")))


class TestGateAcrossCareers(Base):
    """Wording, figures and layouts the gate once misread. --source-only, so no LaTeX is needed."""

    BASE = os.path.join(TEMPLATES, "Classic_Resume.tex")

    def check(self, *edits, src=None, bank=None, **config):
        """Gate a variant of the base with (old, new) edits applied."""
        base = os.path.join(self.tmp, "Base_Resume.tex")
        src = src or read(self.BASE)
        write(base, src)
        os.makedirs(self.home, exist_ok=True)
        write(os.path.join(self.home, "config.json"), json.dumps({"base_resume": base, **config}))
        write(os.path.join(self.home, "evidence-bank.md"), bank or "")
        for old, new in edits:
            self.assertIn(old, src)
            src = src.replace(old, new, 1)
        var = os.path.join(self.tmp, "variant.tex")
        write(var, src)
        kw = os.path.join(self.tmp, "keywords.txt")
        extra = ["--keywords", kw] if os.path.exists(kw) else []
        r = run("check_variant.py", var, "--base", base, "--source-only", *extra, home=self.home, cwd=self.tmp)
        self.assertEqual(r.stderr, "")
        return "\n".join(lines(r.stdout, "FAIL")), "\n".join(lines(r.stdout, "WARN")), r.stdout

    def test_changed_figures_fail_whatever_their_unit(self):
        src = read(os.path.join(TEMPLATES, "Sidebar_Resume.tex"))
        for old, new, was in (
            ("850ms to 190ms", "850ms to 90ms", "190ms"),
            ("a 4TB shipments", "a 40TB shipments", "4TB"),
            ("from 6 hours to 70 minutes", "from 6 hours to 7 minutes", "70minutes"),
            ("Moved 14 services", "Moved 40 services", "14 became 40"),  # a plain count
            ("40M+ events per day with", "400M+ events per day with", "40M+ became 400M+"),  # 40M+ stays in the summary
        ):
            with self.subTest(new):
                fails, _, _ = self.check((old, new), src=src)
                self.assertIn(was, fails)
        money = read(self.BASE).replace("negotiating SLA credits", "growing savings 2.3x to €3M and £400K through SLA credits")
        fails, _, _ = self.check(("2.3x to €3M and £400K", "5x to €9M and £900K"), src=money)
        for was in ("2.3x", "€3M", "£400K"):
            self.assertIn(was, fails)

    def test_a_count_left_out_warns_and_can_be_approved(self):
        edit = ("Replaced 14 manual Monday spreadsheets", "Replaced manual Monday spreadsheets")
        fails, warns, _ = self.check(edit)
        self.assertEqual(fails, "")
        self.assertIn("count(s) left out of a kept line: ['14']", warns)
        write(os.path.join(self.tmp, "keywords.txt"), "Salesforce\n# drop: 14\n")
        fails, warns, out = self.check(edit)
        self.assertNotIn("left out", fails + warns)
        self.assertIn("omitted in approved drop (# drop:): ['14']", out)
        # "9,000+" approves that figure, not a stray 9 or 000
        write(os.path.join(self.tmp, "keywords.txt"), "Salesforce\n# drop: 14,000+\n")
        self.assertIn("['14']", self.check(edit)[1])

    def test_a_reworded_figure_is_the_same_figure(self):
        src = read(os.path.join(TEMPLATES, "Sidebar_Resume.tex"))
        fails, warns, _ = self.check(("replacing a 15-minute polling job", "replacing a job that polled every 15 minutes"),
                                     ("from 40 minutes to 8 minutes", "from 40 to 8 minutes"), src=src)
        self.assertNotIn("evidence", fails + warns)

    def test_new_figures_match_the_bank_whole(self):
        edit = ("late shipments 16\\%", "late shipments 16\\% and damage claims 5\\% across 3 depots")
        _, warns, _ = self.check(edit, bank="- **Claim:** Cut errors 45% in 13 depots.\n")
        self.assertIn("['3', '5%']", warns)  # 45% doesn't record 5%, nor 13 a 3
        _, warns, _ = self.check(edit, bank="- **Claim:** Cut damage claims ~5% in 3 depots.\n")
        self.assertNotIn("neither the base nor", warns)

    def test_numbers_that_name_things_are_not_counts(self):
        cv = load_script_module("check_variant", "check_variant.py")
        for text, expect in (
            ("Closed SOC 2 Type II findings for 5 APIs on Python 3.12 in 2024", {"5"}),
            ("Passed Series 7, then ran 24/7 coverage from 7 a.m. for 9 B2B clients", {"9"}),
            ("Taught grade 5 math to 28 students in a K-12 school", {"28"}),
            ("Cleared 2 510(k) submissions under ISO 13485", {"2"}),
            ("Built HL7 and S3 feeds. Trained 12 nurses on Sev-2 triage", {"12"}),
            ("Ranked 2nd of 14 reps", {"2nd", "14"}),
        ):
            with self.subTest(text):
                self.assertEqual(cv.counts(text) | cv.units(text), expect)

    def test_roman_numeral_is_not_first_person(self):
        fails, _, _ = self.check(("across 4 regional hubs", "across 4 Level I trauma centers"),
                                 ("Standardized vendor", "Supported a Title I school and standardized vendor"))
        self.assertEqual(fails, "")
        for pronoun in ("at Acme I managed", "where I owned", "improved our"):
            with self.subTest(pronoun):
                fails, _, _ = self.check(("across 4 regional hubs", f"across 4 regional hubs {pronoun} routing"))
                self.assertIn("first person", fails)

    def test_ing_nouns_in_a_list_are_not_clauses(self):
        fails, _, _ = self.check(("sales, solutions, and support", "sales, marketing, engineering, staffing and support"))
        self.assertEqual(fails, "")
        fails, _, _ = self.check(("cutting median", "training 12 managers, cutting median"))
        self.assertIn("2 participial clauses", fails)

    def test_terms_of_art_pass_the_banlist(self):
        self.assertEqual(self.check(("Standardized vendor", "Modeled leverage ratios for a leveraged buyout and standardized vendor"))[0], "")
        buzz = ("Standardized vendor", "Leveraged robust vendor")
        self.assertIn("banlist hits: ['leveraged', 'robust']", self.check(buzz)[0])
        self.assertIn("banlist hits: ['leveraged']", self.check(buzz, banlist_allow=["Robust"])[0])

    def test_skills_only_terms_may_appear_in_personal_projects_only(self):
        def section(name):
            return ("\\sectionhead{Education}", "\\sectionhead{" + name + "}\n\\begin{itemize}\n\\item Built a recall "
                    "alert site in Python.\n\\end{itemize}\n\\sectionhead{Education}")
        self.assertNotIn("skills-only", self.check(section("Projects"), skills_only=["Python"])[0])
        self.assertIn("skills-only term(s)", self.check(section("Client Projects"), skills_only=["Python"])[0])
        self.assertIn("skills-only term(s)", self.check(("in SQL and Tableau", "in Python"), skills_only=["Python"])[0])

    def test_present_tense_only_under_a_current_role(self):
        _, warns, _ = self.check(("Rebuilt the implementation", "Manage the implementation"),
                                 ("Led the 6-team", "Oversee the 6-team"), ("Replaced 14", "Hit 14"))
        self.assertNotIn("opens with", warns)
        _, warns, _ = self.check(("Tracked carrier", "Track carrier"))  # Harborview ended in 2021
        self.assertIn("opens with 'track', not a past-tense verb", warns)
        _, warns, _ = self.check(("Rebuilt the implementation", "Sole owner of the implementation"))
        self.assertIn("opens with 'sole', not a verb", warns)

    def test_current_role_is_read_in_other_layouts(self):
        cv = load_script_module("check_variant", "check_variant.py")
        jake = read(os.path.join(FIXTURES, "jake_style.tex"))
        self.assertEqual([c for _, c in cv.role_items(cv.body_of(jake), cv.bullet_macros(jake))], [True, True])
        nested = ("\\section{Experience}\\begin{itemize}\\item Acme, 2021 -- Present\\begin{itemize}\\item Run A\\end{itemize}"
                  "\\item Beta, 2018 -- 2021\\begin{itemize}\\item Ran B\\end{itemize}\\end{itemize}"
                  "\\section{Projects}\\begin{itemize}\\item Built C\\end{itemize}")
        roles = dict(cv.role_items(nested))
        self.assertEqual((roles["Run A"], roles["Ran B"], roles["Built C"]), (True, False, False))

    def test_replacement_wording_on_a_do_not_write_line_is_not_blocked(self):
        cv = load_script_module("check_variant", "check_variant.py")
        bank = os.path.join(self.tmp, "bank.md")
        for line, blocked in (
            ('"managed the team"; write "Led the cutover" instead.', ["managed the team"]),
            ('"cut 78%." Write "cut 45%" or "nearly half" instead.', ["cut 78%"]),
            ('"sole owner," use "co-owner"', ["sole owner"]),
            ('"owned it" (say "supported it")', ["owned it"]),
            ('"led it" \u2192 "helped lead it"', ["led it"]),
            ('"team lead". Never use "Project Chimera"', ["team lead", "Project Chimera"]),
            ('"managed the ICU" or say "I ran it"', ["managed the ICU", "I ran it"]),
        ):
            with self.subTest(line):
                write(bank, f"- **Do not write:** {line}\n")
                self.assertEqual(cv.parse_evidence_bank(bank)[1], blocked)

    def test_summary_that_repeats_the_first_bullets_warns(self):
        summary = "from customer onboarding to billing and renewals reporting"
        _, warns, _ = self.check((summary, "most recently cutting onboarding time 32\\% across 180+ accounts"))
        self.assertIn("summary repeats figures from the first two bullets: ['180+', '32%']", warns)
        _, warns, _ = self.check((summary, "most recently cutting onboarding time 32\\%"))  # one headline figure is fine
        self.assertNotIn("summary repeats", warns)
        _, warns, _ = self.check((summary, "and rebuilt the implementation handoff between sales, solutions, and support"))
        self.assertIn("summary clause repeated in the first two bullets: 'rebuilt the implementation handoff", warns)

    def test_thread_comment_is_asked_for_on_variants_only(self):
        self.assertIn("no '% Thread:' comment", self.check()[1])
        doc = "\\documentclass"
        self.assertNotIn("Thread:", self.check((doc, "% Thread: Runs cutovers finance can trust.\n" + doc))[1])
        base = os.path.join(self.tmp, "Base_Resume.tex")
        r = run("check_variant.py", base, "--base", base, "--source-only", home=self.home, cwd=self.tmp)
        self.assertNotIn("Thread:", r.stdout)

    def test_core_skills_are_never_cut(self):
        cut = ("Salesforce, Jira, Asana, Airtable, Zendesk, NetSuite", "Jira, Asana, Airtable, Zendesk, NetSuite")
        fails, _, _ = self.check(cut, core_skills=["salesforce", "SQL"])  # bullets still say Salesforce
        self.assertIn("core skill(s) missing from the skills section (core_skills in config.json): ['salesforce']", fails)
        fails, _, out = self.check(core_skills=["Salesforce", "SQL"])
        self.assertEqual(fails, "")
        self.assertIn("every core skill is in the skills section", out)
        self.assertNotIn("core skill", self.check(cut)[2])  # no list, no check

    def test_word_limits_come_from_the_config(self):
        self.assertNotIn("(target <=", self.check()[1])
        _, warns, _ = self.check(bullet_max_words=20, sentence_max_words=18, summary_max_words=30)
        for expect in ("(target <= 20;", "(over 18;", "(target <= 30;"):
            self.assertIn(expect, warns)
        _, warns, _ = self.check(bullet_max_words="short")
        self.assertIn("bullet_max_words in config.json should be a whole number", warns)
        self.assertNotIn("(target <=", warns)

    def test_summary_level_above_the_title_warns(self):
        opening = "Operations and program manager with 7"
        for start, level in (("Principal operations manager with 7", "Principal"), ("VP of operations with 7", "VP"),
                             ("Head of operations with 7", "Head")):
            with self.subTest(start):
                self.assertIn(f"summary opens '{level}' under a title without it", self.check((opening, start))[1])
        cv = load_script_module("check_variant", "check_variant.py")
        for summary, title, above in (
            ("Staff software engineer with 9 years", "Software Engineer", "Staff"),
            ("Staff nurse with 5 years", "Registered Nurse", None),
            ("Lead generation specialist", "Marketing Specialist", None),
            ("Principal investigator on 3 trials", "Research Scientist", None),
            ("Vice President of Sales", "VP, Sales", None),
            ("Director of nursing", "Nursing Director", None),
        ):
            with self.subTest(summary):
                self.assertEqual(cv.level_above_title(summary, title), above)

    def test_total_years_pinned_to_one_skill_warn(self):
        opening = "7 years of experience running cross-functional delivery"
        pinned = (opening, "7 years of SQL and Salesforce experience")
        _, warns, _ = self.check(pinned)
        self.assertIn("pinned to one skill: ['7 years of salesforce', '7 years of sql']", warns.replace(
            "['7 years of sql', '7 years of salesforce']", "['7 years of salesforce', '7 years of sql']"))
        bank = "- **Analytics:** SQL (7 yrs), Salesforce (`4` yrs, Cedarline only)\n"
        self.assertIn("['7 years of salesforce (4 recorded)']", self.check(pinned, bank=bank)[1])
        # years at an employer, or fewer than the total, aren't a claim about the whole career
        _, warns, _ = self.check((opening, "7 years of experience, including 3 years at Cedarline building SQL reporting"))
        self.assertNotIn("pinned to one skill", warns)
        # a base that states no total gives nothing to compare with
        src = read(self.BASE).replace("with 7 years of experience running", "running")
        _, warns, _ = self.check(("manager running", "manager with 3 years of SQL running"), src=src)
        self.assertNotIn("pinned to one skill", warns)

    def test_outcome_first_bullet_may_end_on_how(self):
        old = "Tracked carrier on-time delivery and warehouse throughput across 4 regional hubs in SQL and Tableau, " \
              "identifying routing delays that cut late shipments 16\\% in 9 months."
        _, warns, _ = self.check((old, "Cut late shipments 16\\% in 9 months across 4 regional hubs by partnering with carriers."))
        self.assertNotIn("ends on process", warns)
        _, warns, _ = self.check((old, "Tracked late shipments across 4 regional hubs, partnering with carriers."))
        self.assertIn("ends on process", warns)

    def test_engine_follows_the_layout(self):
        cv = load_script_module("check_variant", "check_variant.py")
        plain_tex = "\\documentclass{article}\n\\begin{document}x\\end{document}"
        fontspec = plain_tex.replace("\n", "\n\\usepackage{fontspec}\n", 1)
        with mock.patch.object(cv.shutil, "which", lambda t: "/bin/" + t):
            self.assertEqual(cv.latex_engine(plain_tex, self.tmp), "pdflatex")
            self.assertEqual(cv.latex_engine(fontspec, self.tmp), "xelatex")
            self.assertEqual(cv.latex_engine(fontspec, self.tmp, {"latex_engine": "lualatex"}), "lualatex")
            self.assertEqual(cv.latex_engine("% !TEX program = lualatex\n" + plain_tex, self.tmp), "lualatex")
            self.assertEqual(cv.latex_engine(plain_tex.replace("\n", "\n%\\usepackage{fontspec}\n", 1), self.tmp), "pdflatex")
            write(os.path.join(self.tmp, "my-cv.cls"), "\\RequirePackage{fontspec}")
            self.assertEqual(cv.latex_engine(plain_tex.replace("article", "my-cv"), self.tmp), "xelatex")
        with mock.patch.object(cv.shutil, "which", lambda t: "/bin/lualatex" if t == "lualatex" else None):
            self.assertEqual(cv.latex_engine(fontspec, self.tmp), "lualatex")

    def test_missing_engine_says_what_to_do(self):
        tex = os.path.join(self.tmp, "cv.tex")
        write(tex, "\\documentclass{article}\\usepackage{fontspec}\\begin{document}x\\end{document}")
        r = run("check_variant.py", tex, home=self.home, cwd=self.tmp, extra_env={"PATH": self.tmp})
        fails = "\n".join(lines(r.stdout, "FAIL"))
        self.assertIn("compiles with xelatex, which isn't installed here", fails)
        self.assertIn("--no-compile", fails)

    @needs_tex
    def test_fontspec_resume_with_month_name_dates_compiles_and_gates(self):
        if not (shutil.which("xelatex") or shutil.which("lualatex")):
            self.skipTest("no XeLaTeX or LuaLaTeX")
        tex = os.path.join(self.tmp, "Lee_Park_Resume.tex")
        write(tex, read(os.path.join(FIXTURES, "jake_style.tex"))
              .replace("\\usepackage{hyperref}", "\\usepackage{fontspec}\n\\usepackage{hyperref}")
              .replace("05/2022 - Present", "May 2022 -- Present"))
        r = run("check_variant.py", tex, "--base", tex, home=self.home, cwd=self.tmp)
        self.assertEqual(r.returncode, 0, r.stdout[-1500:])
        self.assertIn("month-name date range with an en-dash", "\n".join(lines(r.stdout, "WARN")))


class TestClaims(Base):
    """A tailored resume claims no more than its base: declared gaps, verbs and credits.
    --source-only, so these need no LaTeX."""

    KEYWORDS = "Salesforce\n# ask: deals over $100K ACV\n"

    @classmethod
    def setUpClass(cls):
        cls.cv = load_script_module("check_variant_claims", "check_variant.py")

    def gate(self, edit=None, keywords=KEYWORDS):
        """Gate the worked example's base after one edit, against the untouched base."""
        tex, kw = os.path.join(self.tmp, "variant.tex"), os.path.join(self.tmp, "keywords.txt")
        src = read(SALES_BASE)
        for old, new in [edit] if edit else []:
            self.assertEqual(src.count(old), 1, old)
            src = src.replace(old, new)
        write(tex, src)
        write(kw, keywords)
        return run("check_variant.py", tex, "--base", SALES_BASE, "--keywords", kw, "--source-only", home=self.home)

    def scope(self, r, level):
        return [l for l in lines(r.stdout, level) if "] scope:" in l]

    def test_a_declared_gap_on_the_page_fails(self):
        edit = ("used on every deal.", "used on every deal in NetSuite.")
        r = self.gate(edit, "Salesforce\n# gap: NetSuite\n# gap: Tableau\n")
        self.assertEqual(r.returncode, 1)
        self.assertIn("declared gap(s) claimed on the page: ['NetSuite']", r.stdout)
        self.assertIn("declared gaps (not placed): ['Tableau']", r.stdout)
        clean = self.gate(None, "Salesforce\n# gap: NetSuite\n")
        self.assertEqual(clean.returncode, 0, clean.stdout)
        self.assertFalse(self.scope(clean, "WARN") + self.scope(clean, "FAIL"), clean.stdout)

    def test_a_gap_that_may_be_narrower_than_the_term_only_warns(self):
        edit = ("used on every deal.", "used on every deal in NetSuite.")
        for gap in ("NetSuite (administration)", "NetSuite / SAP"):
            with self.subTest(gap):
                r = self.gate(edit, f"Salesforce\n# gap: {gap}\n")
                self.assertEqual(r.returncode, 0, r.stdout)
                self.assertIn(f"declared gap(s) that the page also mentions: ['{gap}']", r.stdout)
        in_base = self.gate(None, "Salesforce\n# gap: MEDDICC\n")  # the base already says it
        self.assertEqual(in_base.returncode, 0, in_base.stdout)
        self.assertIn("that the page also mentions: ['MEDDICC']", in_base.stdout)

    def test_gap_terms_match_whole_words_and_names_keep_their_case(self):
        on_page = self.cv.on_page
        for term, page in (("Go", "services in Go, and more"), ("LLM", "tuned LLMs"), ("multi-tenant", "a multi tenant app"),
                           ("C++", "wrote C++ and C"), ("lifecycle email", "Lifecycle email campaigns")):
            self.assertTrue(on_page(term, page), (term, page))
        for term, page in (("Go", "the go live date"), ("Java", "JavaScript"), ("C", "C++ and C#"), ("React Native", "React")):
            self.assertFalse(on_page(term, page), (term, page))

    def test_a_stronger_verb_and_a_lost_credit_warn(self):
        r = self.gate(("Ran discovery and MEDDICC call reviews for 4 new reps in onboarding (team led by the sales manager)",
                       "Led discovery and MEDDICC call reviews for 4 new reps in onboarding"))
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("stronger verb than the base bullet: 'ran' became 'led'", r.stdout)
        self.assertIn("credit to someone else is gone: 'led by the sales manager'", r.stdout)

    def test_verbs_follow_the_ladder(self):
        up = self.cv.stronger_verb
        for base, variant, verbs in (
            ("Contributed to a billing rewrite.", "Built a billing rewrite.", ("contributed", "built")),
            ("Helped cut costs 12\\%.", "Cut costs 12\\% across the unit.", None),  # "cut" was already there
            ("Supported the Epic rollout.", "Ran the Epic rollout.", ("supported", "ran")),
            ("Built the forecast model.", "Owned the forecast model.", ("built", "owned")),
            ("Led the audit project.", "Managed the audit team.", ("led", "managed")),
            ("Cut costs 12\\% with a new schedule.", "Cut costs 12\\% by leading a new schedule.", ("cut", "led")),
            ("Led the audit project.", "Built the audit checklist.", None),
            ("Built a site and led its launch.", "Led a site launch.", None),
            ("Ran the site for a team.", "Ran the site, designed by an agency.", None),
            ("Ran the ward.", "Ran the ward on managed care plans.", None),
            ("Ran the launch.", "Ran the launch, partnering with product, design, and marketing.", None),
            ("Ran the launch.", "Ran the launch with product and design.", None),
            ("Ran the launch.", "Ran the launch with product and design in weekly reviews.", None),
            ("Ran the launch.", "Ran the launch by designing, building, and testing the site.", ("ran", "designed")),
            ("Ran the launch.", "Designed, built, and shipped the launch.", ("ran", "designed")),
        ):
            with self.subTest(variant):
                self.assertEqual(up(base, variant), verbs)

    def test_a_clause_moved_from_another_bullet_is_not_an_upgrade(self):
        base, moved = "Cut load time by 1s.", "Created incident dashboards and runbooks."
        merged = "Cut load time by 1s; created incident dashboards and runbooks."
        self.assertEqual(self.cv.stronger_verb(base, merged), ("cut", "created"))
        self.assertIsNone(self.cv.stronger_verb(base, merged, [base, moved]))


class TestFacts(Base):
    """Tailoring never changes who, where, what title, when or which credentials.
    --source-only, so these need no LaTeX."""

    def gate(self, *edits, base=NURSE_BASE, bank=None, name="variant.tex"):
        os.makedirs(self.home, exist_ok=True)
        if bank:
            write(os.path.join(self.home, "evidence-bank.md"), bank)
        src = read(base)
        for old, new in edits:
            self.assertIn(old, src)
            src = src.replace(old, new)
        tex = os.path.join(self.tmp, name)
        write(tex, src)
        return run("check_variant.py", tex, "--base", base, "--source-only", home=self.home)

    def facts(self, r, level):
        return "\n".join(l for l in lines(r.stdout, level) if "] facts:" in l)

    def test_changed_facts_fail(self):
        for edit, says in (
            (("Mercy General Hospital", "Stanford Health Care"), "employer 'Stanford Health Care'"),
            (("\\roleline{Charge Nurse,}", "\\roleline{Nurse Manager,}"), "job title 'Nurse Manager, Medical ICU'"),
            (("\\roleline{Charge Nurse,}", "\\roleline{Charge Nurse, Trauma,}"), "job title"),
            (("06/2016 - 05/2019", "01/2014 - 05/2019"), "dates '01/2014 - 05/2019'"),
            (("06/2016 - 05/2019", "06/2016 - Present"), "dates '06/2016 - Present'"),
            (("Jordan Ellis}", "Pat Kim}"), "name (the base says 'Jordan Ellis')"),
            (("jordan.ellis@example.com", "pat@example.com"), "email pat@example.com"),
            (("555-014-7720", "555-014-9999"), "phone number ending 9999"),
            (("Bachelor of Science in Nursing", "Master of Science in Nursing"), "'Master of Science in Nursing'"),
            (("University of Washington", "Stanford University"), "'Stanford University'"),
        ):
            with self.subTest(says):
                r = self.gate(edit)
                self.assertEqual(r.returncode, 1, r.stdout)
                self.assertIn(says, self.facts(r, "FAIL"))

    def test_invented_credentials_fail_wherever_they_are_named(self):
        for edit, says in (
            (("CCRN, BLS", "CCRN, CEN, BLS"), "['CEN']"),
            (("CCRN-certified charge nurse", "CCRN- and CEN-certified charge nurse"), "['CEN']"),
            (("CCRN-certified charge nurse", "Certified Wound Specialist"), "['Certified Wound Specialist']"),
            (("rapid response team.", "rapid response team while licensed in Oregon."), "['licensed in Oregon']"),
            (("Clinical Skills \\& Certifications}", "Clinical Skills \\& Certifications}\n\\skillrow{Licenses}{LPN, Texas}"),
             "'Texas'"),
        ):
            with self.subTest(says):
                r = self.gate(edit)
                self.assertEqual(r.returncode, 1, r.stdout)
                self.assertIn(says, self.facts(r, "FAIL"))
        # once the user confirms it and the bank records it, it may go on the page
        ok = self.gate(("CCRN, BLS", "CCRN, CEN, BLS"), bank="# Bank\n## Skills\n- **Certifications:** CEN (confirmed by user 2026-12-23)\n")
        self.assertEqual(ok.returncode, 0, ok.stdout)

    def test_honest_tailoring_raises_no_fact_warning(self):
        for edits in (
            [("Registered Nurse, Critical Care", "ICU Charge Nurse")],                      # the target headline
            [("06/2016 - 05/2019", "2016 - 2019")],                                          # less exact, still true
            [("06/2016 - 05/2019", "Jun 2016 - May 2019")],
            [("\\roleline{Staff Nurse,}{ Medical-Surgical}", "\\roleline{Staff Nurse}{}")],  # the unit left out
            [("\\company{Mercy General Hospital}", "\\company{Mercy General Hospital (continued)}")],
            [("Bachelor of Science in Nursing", "BSN")],
            [("Sacramento, CA \\,$\\vert$\\, 555", "Seattle, WA \\,$\\vert$\\, 555")],          # moving for the job
            [("the unit went 400+ days without a CLABSI", "kept the unit CLABSI-free for 400+ days")],
        ):
            with self.subTest(edits[0][1]):
                r = self.gate(*edits)
                self.assertEqual(r.returncode, 0, r.stdout)
                self.assertFalse(self.facts(r, "WARN"), r.stdout)
                self.assertNotIn("name(s) in the summary", r.stdout)
        for name, path in GATED_RESUMES.items():
            with self.subTest(name):
                r = self.gate(base=path)
                self.assertEqual(r.returncode, 0, r.stdout)
                self.assertFalse(self.facts(r, "WARN"), r.stdout)
                self.assertNotIn("name(s) in the summary", r.stdout)

    def test_projects_under_the_last_employer_are_not_jobs(self):
        r = self.gate(("\\sectionhead{Education}", "\\sectionhead{Projects}\n\\roleline{Ward Rota App}{}{2025}\n\\sectionhead{Education}"))
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_left_out_and_added_details_only_warn(self):
        for edit, says in (
            (("RN (California, Washington), CCRN", "CCRN"), "left out of this version: ['RN (California, Washington)']"),
            (("{ Medical-Surgical}", "{ Medical-Surgical (promoted)}"), "added to a job header that the base doesn't have: ['promoted']"),
            (("University of Washington", "University of Washington \\,$\\vert$\\, Honors thesis on sepsis"), "Honors thesis on sepsis"),
        ):
            with self.subTest(says):
                r = self.gate(edit)
                self.assertEqual(r.returncode, 0, r.stdout)
                self.assertIn(says, self.facts(r, "WARN"))

    def test_wider_reach_new_tools_and_open_ceilings_warn(self):
        self.assertEqual(run("init_profile.py", "--resume", NURSE_BASE, home=self.home).returncode, 0)
        same = self.gate()
        self.assertNotIn("no limit recorded", same.stdout)  # nothing reworded, nothing to ask
        r = self.gate(("compliance weekly with the infection prevention team", "compliance hospital-wide in Cerner"))
        self.assertEqual(r.returncode, 0, r.stdout)
        for says in ("wider reach than the base bullet: ['hospital-wide']", "neither the base nor evidence-bank.md has: ['Cerner']",
                     "1 reworded bullet(s) with no limit recorded"):
            self.assertIn(says, r.stdout)
        filled = re.sub(r"\*\*Ceiling:\*\* \*\(TODO.*?\)\*", "**Ceiling:** Audited the unit's lines.", self.bank())
        self.assertNotIn("no limit recorded", self.gate(("compliance weekly", "compliance each week"), bank=filled).stdout)

    def test_facts_are_checked_in_any_layout(self):
        jake = os.path.join(FIXTURES, "jake_style.tex")
        for edit, says in (
            (("Northwind Retail", "Nike"), "employer 'Nike'"),
            (("{Lifecycle Marketing Manager}", "{Marketing Director}"), "job title 'Marketing Director'"),
            (("05/2022 - Present", "05/2019 - Present"), "dates '05/2019 - Present'"),
            (("lee@example.com", "sam@example.com"), "email sam@example.com"),
        ):
            with self.subTest(says):
                r = self.gate(edit, base=jake)
                self.assertEqual(r.returncode, 1, r.stdout)
                self.assertIn(says, self.facts(r, "FAIL"))
        same = self.gate(("pdftitle={Lee Park Resume}", "pdftitle={Lee Park, Email Marketing}"), base=jake)
        self.assertEqual(same.returncode, 0, same.stdout)
        plain_article = os.path.join(self.tmp, "nojobs.tex")
        write(plain_article, read(jake).replace("05/2022 - Present", ""))
        self.assertIn("employers, job titles and dates against the base", self.gate(base=plain_article).stdout)


class TestHeadlineOutsideSectionhead(Base):
    """A layout that prints the role as a plain centered line, so its first \\sectionhead is
    already a section ("Skills & Tools"). --source-only, so these need no LaTeX."""

    def setUp(self):
        super().setUp()
        src = read(os.path.join(TEMPLATES, "Classic_Resume.tex"))
        role = "\\sectionhead{Operations \\& Program Manager}"
        self.assertEqual(src.count(role), 1)
        self.base = os.path.join(self.tmp, "Pat_Kim_Resume.tex")
        write(self.base, src.replace(role, "{\\centering\\bfseries Operations \\& Program Manager\\par}"))
        run("init_profile.py", "--resume", self.base, home=self.home)

    def gate(self, *edits):
        src = read(self.base)
        for old, new in edits:
            self.assertIn(old, src)
            src = src.replace(old, new, 1)
        tex = os.path.join(self.tmp, "variant.tex")
        write(tex, src)
        return run("check_variant.py", tex, "--base", self.base, "--source-only", home=self.home)

    def test_a_section_is_not_taken_for_the_headline(self):
        r = self.gate()
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertNotIn("visible heading", r.stdout)
        self.assertIn("pdftitle vs. role heading (no \\sectionhead{} with the role)", r.stdout)

    def test_the_summary_and_skills_are_still_checked(self):
        cv = load_script_module("check_variant_headline", "check_variant.py")
        template = cv.body_of(read(os.path.join(TEMPLATES, "Classic_Resume.tex")))
        body = cv.body_of(read(self.base))
        self.assertTrue(cv.summary_of(template))
        self.assertEqual(cv.summary_of(body), cv.summary_of(template))
        self.assertTrue(cv.skills_section(template))
        self.assertEqual(cv.skills_section(body), cv.skills_section(template))
        self.set_config(core_skills=["Salesforce", "COBOL"])
        self.assertIn("COBOL", "\n".join(lines(self.gate().stdout, "FAIL")))

    def test_setup_reads_the_summary_and_no_false_role(self):
        ip = load_script_module("init_profile_headline", "init_profile.py")
        template = ip.parse_resume(os.path.join(TEMPLATES, "Classic_Resume.tex"))
        parsed = ip.parse_resume(self.base)
        self.assertEqual(parsed["role_title"], "")
        self.assertIn(parsed["summary"][:60], template["summary"])

    def test_role_titles_that_name_a_section_word_are_still_roles(self):
        ip = load_script_module("init_profile_roles", "init_profile.py")
        for name, is_role in (("Director of Education", True), ("Project Manager", True), ("Skills Trainer", True),
                              ("Customer Experience Lead", True), ("Technical Skills", False), ("Skills \\& Tools", False),
                              ("Education \\& Certifications", False), ("Professional Experience", False), ("Projects", False)):
            with self.subTest(name):
                self.assertEqual(ip.role_heading("\\sectionhead{%s}" % name) is not None, is_role)


class TestBank(Base):
    """bank.py: one entry at a time from the profile's evidence bank."""

    def bank_cli(self, *args):
        return run("bank.py", *args, home=self.home)

    def test_reads_by_entry_employer_and_mention(self):
        os.makedirs(self.home)
        shutil.copy(os.path.join(ROOT, "resume-tailor", "references", "evidence-bank.example.md"),
                    os.path.join(self.home, "evidence-bank.md"))
        index = self.bank_cli().stdout
        self.assertIn("- Project 3: [e.g. Database Sharding Migration]", index)
        self.assertNotIn("Contents", index)
        entry = self.bank_cli("sharding")
        self.assertIn("- **Ceiling:** \"Led\" a 3-person workstream.", entry.stdout)
        self.assertNotIn("Redis", entry.stdout)
        self.assertIn("HL7 and FHIR", self.bank_cli("Company B").stdout)  # an employer prints all its entries
        core = self.bank_cli("--core").stdout
        for section in ("## Skills and years", "## Open metric gaps", "## Requirement → evidence map"):
            self.assertIn(section, core)
        self.assertNotIn("**Claim:**", core)
        hits = self.bank_cli("--grep", "read-through cache", "Go", "Fortran").stdout
        self.assertIn("API Latency Work", hits)
        self.assertNotIn("Google", hits)
        self.assertIn("=== Fortran\n   nothing in the bank", hits)
        missing = self.bank_cli("sharding", "Nope")
        self.assertEqual(missing.returncode, 1)
        self.assertIn("No entry titled 'Nope'", missing.stderr)

    def test_unlabeled_bullets_are_told_apart_and_a_missing_bank_says_so(self):
        r = self.bank_cli()
        self.assertEqual(r.returncode, 1)
        self.assertIn("No evidence bank at", r.stderr)
        run("init_profile.py", "--resume", os.path.join(FIXTURES, "nurse.txt"), home=self.home)
        titles = [l for l in self.bank_cli().stdout.splitlines() if l.startswith("- Bullet")]
        self.assertTrue(titles)
        self.assertEqual(len(titles), len(set(titles)))
        self.assertTrue(all(l.startswith("- Bullet: ") for l in titles), titles)


class TestProfileBundle(Base):
    """profile_bundle.py: a profile carried out of one session and into another (no LaTeX needed)."""

    def test_export_then_import_into_a_fresh_session(self):
        out_dir = os.path.join(self.tmp, "resumes")
        os.makedirs(os.path.join(out_dir, "toApply", "Acme"))
        base = os.path.join(out_dir, "Sam_Okafor_Resume.tex")
        shutil.copy(os.path.join(TEMPLATES, "Classic_Resume.tex"), base)
        write(base[:-4] + ".pdf", "%PDF-1.4 base")
        r = run("init_profile.py", "--resume", base, home=self.home)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.set_config(skills_only=["Tableau"])
        variant = os.path.join(out_dir, "toApply", "Acme")
        write(os.path.join(variant, "Sam_Okafor_resume.tex"), "% variant\n")
        write(os.path.join(variant, "keywords.txt"), "SQL\n")
        write(os.path.join(variant, "Sam_Okafor_resume.pdf"), "%PDF-1.4 variant")

        bundle = os.path.join(self.tmp, "bundle.zip")
        r = run("profile_bundle.py", "export", "--out", bundle, home=self.home)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        names = zipfile.ZipFile(bundle).namelist()
        self.assertIn("profile/evidence-bank.md", names)
        self.assertIn("resumes/Sam_Okafor_Resume.tex", names)
        self.assertIn("resumes/Sam_Okafor_Resume.pdf", names)
        self.assertIn("resumes/toApply/Acme/keywords.txt", names)
        self.assertNotIn("resumes/toApply/Acme/Sam_Okafor_resume.pdf", names)  # variant PDFs stay out

        home2, out2 = os.path.join(self.tmp, "home2"), os.path.join(self.tmp, "sandbox", "resumes")
        r = run("profile_bundle.py", "import", bundle, "--out-dir", out2, home=home2)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        cfg = json.loads(read(os.path.join(home2, "config.json")))
        self.assertEqual(cfg["base_resume"], os.path.join(out2, "Sam_Okafor_Resume.tex"))
        self.assertEqual(cfg["output_dir"], out2)
        self.assertEqual(cfg["skills_only"], ["Tableau"])
        self.assertEqual(read(os.path.join(home2, "evidence-bank.md")), self.bank())
        self.assertTrue(os.path.exists(os.path.join(out2, "toApply", "Acme", "Sam_Okafor_resume.tex")))
        setup = run("check_variant.py", "--check-setup", home=home2)
        self.assertTrue(any("base_resume found" in l for l in lines(setup.stdout, "PASS")), setup.stdout)

        again = run("profile_bundle.py", "import", bundle, "--out-dir", out2, home=home2)
        self.assertEqual(again.returncode, 1)  # never overwrites a profile without --force
        self.assertIn("--force", again.stdout)
        self.assertEqual(run("profile_bundle.py", "import", bundle, "--out-dir", out2, "--force",
                             home=home2).returncode, 0)

    def test_import_refuses_a_zip_that_is_not_a_safe_bundle(self):
        evil = os.path.join(self.tmp, "evil.zip")
        with zipfile.ZipFile(evil, "w") as z:
            z.writestr("bundle.json", json.dumps({"format": "resume-tailor-profile", "version": 1}))
            z.writestr("resumes/../../escaped.txt", "x")
        r = run("profile_bundle.py", "import", evil, home=self.home)
        self.assertEqual(r.returncode, 2)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "escaped.txt")))
        other = os.path.join(self.tmp, "other.zip")
        with zipfile.ZipFile(other, "w") as z:
            z.writestr("notes.txt", "hello")
        self.assertEqual(run("profile_bundle.py", "import", other, home=self.home).returncode, 2)

    def test_export_without_a_profile_is_refused(self):
        r = run("profile_bundle.py", "export", "--out", os.path.join(self.tmp, "b.zip"), home=self.home)
        self.assertEqual(r.returncode, 1)
        self.assertIn("init_profile.py", r.stdout)


class TestApplicationForm(unittest.TestCase):
    """Offline tests for check_application.py: classify, Greenhouse/Lever/Ashby parsers,
    LinkedIn board resolution, and folder CLI exit codes (fetch is stubbed, no network)."""

    @classmethod
    def setUpClass(cls):
        cls.mod = load_script_module("check_application", "check_application.py")

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="rt-app-")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_classify(self):
        res = self.mod.classify([
            {"label": "Cover Letter", "required": False, "long": False},
            {"label": "Why do you want to work here?", "required": True, "long": True},
            {"label": "Will you require visa sponsorship?", "required": True, "long": False,
             "choice": True, "custom": True},
            {"label": "LinkedIn Profile", "required": False, "long": False},
        ])
        self.assertEqual(res["cover_letter"], "optional")
        self.assertEqual([q["label"] for q in res["written_questions"]], ["Why do you want to work here?"])
        self.assertEqual([q["label"] for q in res["by_hand"]], ["Will you require visa sponsorship?"])

    def test_logistics_words_inside_other_words_do_not_hide_an_essay(self):
        # "velocity" and "capacity" contain "city"; "unzip" contains "zip": these are essays, not logistics
        essays = ["How do you balance velocity and quality on a small team?",
                  "Walk through a time you grew a team's capacity to ship.",
                  "Tell us about a build tool you'd unzip and rewrite."]
        res = self.mod.classify([{"label": q, "required": True, "long": True, "custom": True} for q in essays]
                                + [{"label": "City", "required": True, "long": False, "custom": True},
                                   {"label": "Zip code", "required": True, "long": False, "custom": True}])
        self.assertEqual([q["label"] for q in res["written_questions"]], essays)
        self.assertEqual([q["label"] for q in res["by_hand"]], ["City", "Zip code"])

    def test_greenhouse_embed_link_uses_its_board_token(self):
        payload = json.dumps({"title": "Frontend Engineer", "questions": [
            {"label": "Why Acme?", "required": True, "fields": [{"type": "textarea"}]}]})
        tried = []

        def fake_fetch(url, data=None, headers=None):
            tried.append(url)
            if "boards/acme/jobs/4455" in url:
                return payload
            raise urllib.error.HTTPError(url, 404, "Not Found", {}, None)

        with mock.patch.object(self.mod, "fetch", side_effect=fake_fetch):
            res = self.mod.greenhouse("https://boards.greenhouse.io/embed/job_app?for=acme&token=4455", None)
        self.assertEqual((res["token"], res["job_id"]), ("acme", "4455"))
        self.assertEqual(len(tried), 1)  # the named board first, no guessing
        self.assertEqual([q["label"] for q in res["written_questions"]], ["Why Acme?"])

    def test_greenhouse_direct_and_gh_jid_slug_resolution(self):
        payload = json.dumps({
            "title": "Senior Backend Engineer",
            "questions": [
                {"label": "First Name", "required": True, "fields": [{"type": "input_text"}]},
                {"label": "Cover Letter", "required": True, "fields": [{"type": "input_file"}, {"type": "textarea"}]},
                {"label": "What draws you to Acme?", "required": True, "fields": [{"type": "textarea"}]},
                {"label": "Desired salary range", "required": True, "fields": [{"type": "input_text"}]},
            ],
        })

        def fake_fetch(url, data=None, headers=None):
            if "boards/acmecorp/jobs/98765" in url:
                return payload
            raise urllib.error.HTTPError(url, 404, "Not Found", {}, None)

        with mock.patch.object(self.mod, "fetch", side_effect=fake_fetch):
            res = self.mod.greenhouse("https://careers.example.com/openings?gh_jid=98765", "Acme Corp")
        self.assertEqual(res["board"], "greenhouse")
        self.assertEqual(res["token"], "acmecorp")
        self.assertEqual(res["cover_letter"], "required")
        self.assertEqual([q["label"] for q in res["written_questions"]], ["What draws you to Acme?"])
        self.assertEqual([q["label"] for q in res["by_hand"]], ["Desired salary range"])

    def test_lever_html_cards_and_additional_info(self):
        card = html.escape(json.dumps({
            "fields": [
                {"text": "Tell us about a system you built.", "required": True, "type": "textarea"},
                {"text": "Are you authorized to work in the US?", "required": True, "type": "multiple-choice"},
            ]
        }), quote=True)
        page = (f'<div class="posting-headline"><h2>Staff Engineer</h2></div>'
                f'<form id="application-form">'
                f'<input type="hidden" name="cards[abc][baseTemplate]" value="{card}">'
                f'<textarea name="comments"></textarea></form>')
        uid = "11111111-2222-3333-4444-555555555555"
        with mock.patch.object(self.mod, "fetch", return_value=page):
            res = self.mod.lever(f"https://jobs.lever.co/northwind/{uid}")
        self.assertEqual(res["board"], "lever")
        self.assertEqual(res["title"], "Staff Engineer")
        self.assertIn("Additional information", res["cover_letter"])
        self.assertEqual([q["label"] for q in res["written_questions"]], ["Tell us about a system you built."])
        self.assertEqual([q["label"] for q in res["by_hand"]], ["Are you authorized to work in the US?"])

    def test_closed_lever_and_ashby_postings_raise_a_clear_error(self):
        uid = "11111111-2222-3333-4444-555555555555"
        with mock.patch.object(self.mod, "fetch", return_value="<html>This job is no longer available</html>"):
            with self.assertRaisesRegex(RuntimeError, "no form"):
                self.mod.lever(f"https://jobs.lever.co/northwind/{uid}")
        with mock.patch.object(self.mod, "fetch", return_value=json.dumps({"data": {"jobPosting": None}})):
            with self.assertRaisesRegex(RuntimeError, "no posting"):
                self.mod.ashby(f"https://jobs.ashbyhq.com/ledgerly/{uid}")
        self.assertIsNone(self.mod.lever("https://example.com/careers/1"))
        self.assertIsNone(self.mod.ashby("https://example.com/careers/1"))

    def test_classify_skips_blank_labels_and_keeps_required_custom_choices_by_hand(self):
        res = self.mod.classify([
            {"label": "   ", "required": True, "long": True},
            {"label": "Years of production React experience", "required": True, "long": False,
             "choice": True, "custom": True},
            {"label": "Favorite editor", "required": False, "long": False, "choice": True, "custom": True},
        ])
        self.assertEqual(res["written_questions"], [])
        self.assertEqual([q["label"] for q in res["by_hand"]], ["Years of production React experience"])

    def test_find_board_url_matches_one_exact_title_across_boards(self):
        def fake_fetch(url, data=None, headers=None):
            if "boards-api.greenhouse.io/v1/boards/northwindhealth/jobs" in url:
                return json.dumps({"jobs": [{"title": "Senior Frontend Engineer (Remote)",
                                             "absolute_url": "https://gh/1"}]})
            if "api.lever.co/v0/postings/northwindhealth" in url:
                return json.dumps([{"text": "Senior Frontend Engineer", "hostedUrl": "https://lever/a"},
                                   {"text": "Senior Frontend Engineer", "hostedUrl": "https://lever/b"}])
            raise urllib.error.HTTPError(url, 404, "Not Found", {}, None)

        with mock.patch.object(self.mod, "fetch", side_effect=fake_fetch):
            # the Greenhouse title isn't exact; Lever lists it twice (two locations, one form): the first wins
            self.assertEqual(self.mod.find_board_url("Northwind Health", "Senior Frontend Engineer"),
                             "https://lever/a")
            self.assertIsNone(self.mod.find_board_url("Northwind Health", "Staff Data Engineer"))
        self.assertIsNone(self.mod.find_board_url("", "Senior Frontend Engineer"))
        self.assertEqual(self.mod.slug_guesses("Northwind Health, Inc."),
                         ["northwindhealthinc", "northwind-health-inc", "northwind"])

    def test_folder_without_a_url_on_line_one_is_not_checked(self):
        folder = os.path.join(self.tmp, "Acme_Frontend")
        os.makedirs(folder)
        write(os.path.join(folder, "job_description.txt"), "Senior Frontend Engineer\nAbout Acme...\n")
        r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "check_application.py"), folder],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 3)
        self.assertIn("no URL on line 1", r.stdout)

    def test_ashby_linkedin_resolution_and_cli_exit_codes(self):
        uid = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
        ashby_url = f"https://jobs.ashbyhq.com/ledgerly/{uid}"
        ashby_gql = json.dumps({
            "data": {
                "jobPosting": {
                    "id": uid,
                    "title": "Senior Account Executive",
                    "applicationForm": {
                        "sections": [{
                            "fieldEntries": [
                                {"isRequired": True, "field": {"title": "Name", "type": "String", "path": "_systemfield_name"}},
                                {"isRequired": False, "field": {"title": "Why Ledgerly?", "type": "LongText", "path": "why_us"}},
                            ]
                        }]
                    },
                }
            }
        })

        def fake_fetch(url, data=None, headers=None):
            if "posting-api/job-board/ledgerly" in url:
                return json.dumps({"jobs": [{"title": "Senior Account Executive", "jobUrl": ashby_url}]})
            if "non-user-graphql" in url:
                return ashby_gql
            raise urllib.error.HTTPError(url, 404, "Not Found", {}, None)

        # Folder with LinkedIn URL + --title resolves to Ashby and saves application_form.json
        folder = os.path.join(self.tmp, "Ledgerly")
        os.makedirs(folder)
        write(os.path.join(folder, "job_description.txt"), "https://www.linkedin.com/jobs/view/12345\nFull JD text\n")
        out = io.StringIO()
        with mock.patch.object(self.mod, "fetch", side_effect=fake_fetch), \
             mock.patch.object(sys, "argv", ["check_application.py", folder, "--save",
                                               "--title", "Senior Account Executive"]), \
             redirect_stdout(out):
            self.mod.main()
        self.assertIn("RESOLVED:", out.getvalue())
        saved = json.loads(read(os.path.join(folder, "application_form.json")))
        self.assertEqual(saved["board"], "ashby")
        self.assertEqual([q["label"] for q in saved["written_questions"]], ["Why Ledgerly?"])

        # Unsupported Workday URL -> exit code 3 (NOT CHECKED)
        wd_folder = os.path.join(self.tmp, "WorkdayCo")
        os.makedirs(wd_folder)
        write(os.path.join(wd_folder, "job_description.txt"), "https://acme.wd5.myworkdayjobs.com/en-US/job/123\n")
        with mock.patch.object(sys, "argv", ["check_application.py", wd_folder]), \
             redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as cm3:
            self.mod.main()
        self.assertEqual(cm3.exception.code, 3)

        # A posting that's gone (404) -> exit code 2 (FETCH FAILED)
        gone = urllib.error.HTTPError(ashby_url, 404, "Not Found", {}, None)
        with mock.patch.object(self.mod, "fetch", side_effect=gone), \
             mock.patch.object(sys, "argv", ["check_application.py", ashby_url]), \
             redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as cm2:
            self.mod.main()
        self.assertEqual(cm2.exception.code, 2)

    def test_no_network_is_offline_not_a_closed_posting(self):
        # A chat app's sandbox may have no network, or allow only some hosts: that's exit 4 with a
        # fallback, never "the posting may have closed"
        uid = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
        blocked = urllib.error.HTTPError("https://jobs.ashbyhq.com", 403, "Forbidden",
                                         {"x-deny-reason": "host_not_allowed"}, None)
        for err in (urllib.error.URLError("Name or service not known"), TimeoutError("timed out"), blocked):
            for url in (f"https://jobs.ashbyhq.com/ledgerly/{uid}",
                        "https://boards.greenhouse.io/acme/jobs/4455"):
                with self.subTest(err=type(err).__name__, url=url):
                    out = io.StringIO()
                    with mock.patch.object(self.mod, "fetch", side_effect=err), \
                         mock.patch.object(sys, "argv", ["check_application.py", url]), \
                         redirect_stdout(out), self.assertRaises(SystemExit) as cm:
                        self.mod.main()
                    self.assertEqual(cm.exception.code, 4)
                    self.assertIn("OFFLINE", out.getvalue())
                    self.assertIn("paste the form", out.getvalue())
        # an ordinary 403 from the board itself is a failed fetch, not a missing network
        plain_403 = urllib.error.HTTPError("https://jobs.ashbyhq.com", 403, "Forbidden", {}, None)
        self.assertFalse(self.mod.unreachable(plain_403))


if __name__ == "__main__":
    unittest.main()
