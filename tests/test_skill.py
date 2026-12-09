"""End-to-end tests for the resume-tailor scripts.

Run from the repo root:  python3 -m unittest discover -s tests -v

Standard library only. Tests that compile LaTeX are skipped when pdflatex or
pdftotext is missing. Every test uses a throwaway profile folder
(RESUME_TAILOR_HOME), so nothing touches your own ~/.config/resume-tailor.
"""
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "resume-tailor", "scripts")
TEMPLATES = os.path.join(ROOT, "resume-tailor", "templates")
FIXTURES = os.path.join(ROOT, "tests", "fixtures")
HAS_TEX = all(shutil.which(t) for t in ("pdflatex", "pdfinfo", "pdftotext"))
needs_tex = unittest.skipUnless(HAS_TEX, "pdflatex/pdfinfo/pdftotext not installed")


def run(script, *args, home, cwd=None):
    env = dict(os.environ, RESUME_TAILOR_HOME=home)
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
        for name in ("ATS_Classic_Resume.tex", "Candidate_Name_Resume.tex", "Engineering_Manager_Resume.tex",
                     "Nurse_Example_Resume.tex", "Sales_Example_Resume.tex", "Sidebar_Two_Column_Resume.tex"):
            self.assertTrue(os.path.exists(os.path.join(TEMPLATES, name)), name)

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
        for name, employers in (("ATS_Classic_Resume.tex", 2), ("Candidate_Name_Resume.tex", 3),
                                ("Nurse_Example_Resume.tex", 2), ("Sales_Example_Resume.tex", 2),
                                ("Sidebar_Two_Column_Resume.tex", 3), ("Engineering_Manager_Resume.tex", 3)):
            with self.subTest(name):
                home = os.path.join(self.tmp, name)
                r = run("init_profile.py", "--resume", os.path.join(TEMPLATES, name), home=home)
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertIn(f"template LaTeX): {employers} employer(s)", r.stdout)

    def test_skills_table_keeps_escaped_ampersands(self):
        run("init_profile.py", "--resume", os.path.join(TEMPLATES, "Candidate_Name_Resume.tex"), home=self.home)
        self.assertIn("- **APIs & Services:** REST, gRPC & Protocol Buffers", self.bank())

    def test_starter_lists_are_empty(self):
        run("init_profile.py", "--resume", os.path.join(TEMPLATES, "Candidate_Name_Resume.tex"), home=self.home)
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

    def test_wrapped_text_bullet_is_joined(self):
        run("init_profile.py", "--resume", os.path.join(FIXTURES, "nurse.txt"), home=self.home)
        self.assertIn("cutting 30-day readmissions 14%.", self.bank())

    @needs_tex
    def test_pdf(self):
        tex = self.copy(os.path.join(FIXTURES, "plain_article.tex"))
        subprocess.run(["pdflatex", "-interaction=nonstopmode", os.path.basename(tex)],
                       cwd=self.tmp, capture_output=True)
        pdf = tex[:-4] + ".pdf"
        r = run("init_profile.py", "--resume", pdf, home=self.home)
        raw = subprocess.run(["pdftotext", pdf, "-"], capture_output=True, text=True).stdout
        self.assertIn("1 employer(s), 2 bullet(s)", r.stdout,
                      f"pdftotext output was:\n{raw!r}")

    @needs_tex
    def test_two_column_pdf_is_flagged_and_drafts_no_bank(self):
        side = "\\textbf{Skills}\\\\ " + " ".join(f"Tool{n}, Method{n}\\\\" for n in range(14))
        main = ("\\textbf{Experience}\\\\ Brightline Software, Denver CO\\\\ "
                + " ".join(f"Closed renewal deal number {n} with the regional team on schedule.\\\\" for n in range(14)))
        write(os.path.join(self.tmp, "cols.tex"),
              "\\documentclass{article}\\begin{document}\\noindent"
              f"\\begin{{minipage}}[t]{{0.28\\textwidth}}{side}\\end{{minipage}}\\hfill"
              f"\\begin{{minipage}}[t]{{0.66\\textwidth}}{main}\\end{{minipage}}\\end{{document}}")
        subprocess.run(["pdflatex", "-interaction=nonstopmode", "cols.tex"], cwd=self.tmp, capture_output=True)
        r = run("init_profile.py", "--resume", os.path.join(self.tmp, "cols.pdf"), home=self.home)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("two columns side by side", r.stdout)
        self.assertFalse(os.path.exists(os.path.join(self.home, "evidence-bank.md")))
        # the one-column PDF from test_pdf is not flagged
        tex = self.copy(os.path.join(FIXTURES, "plain_article.tex"))
        subprocess.run(["pdflatex", "-interaction=nonstopmode", os.path.basename(tex)],
                       cwd=self.tmp, capture_output=True)
        r = run("init_profile.py", "--resume", tex[:-4] + ".pdf", home=os.path.join(self.tmp, "p2"))
        self.assertNotIn("two columns", r.stdout)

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
        shutil.copy(os.path.join(TEMPLATES, "Sales_Example_Resume.tex"), tex)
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

    @needs_tex
    def test_two_column_pdf_with_bullets_still_skips_scrambled_bank(self):
        tex = self.copy(os.path.join(TEMPLATES, "Sidebar_Two_Column_Resume.tex"))
        subprocess.run(["pdflatex", "-interaction=nonstopmode", os.path.basename(tex)],
                       cwd=self.tmp, capture_output=True)
        r = run("init_profile.py", "--resume", tex[:-4] + ".pdf", home=self.home)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("two columns side by side", r.stdout)
        self.assertFalse(os.path.exists(os.path.join(self.home, "evidence-bank.md")))
        self.assertEqual(self.config()["_suggested_skills_only"], [])

    def test_never_writes_into_the_skill_folder(self):
        before = sorted(os.listdir(os.path.join(ROOT, "resume-tailor", "references")))
        run("init_profile.py", "--resume", os.path.join(TEMPLATES, "Candidate_Name_Resume.tex"), home=self.home)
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
        old_tpl_path = os.path.join(ROOT, "templates", "ATS_Classic_Resume.tex")
        write(os.path.join(glob_prof, "config.json"), json.dumps({"base_resume": old_tpl_path}))
        write(os.path.join(glob_prof, "evidence-bank.md"), "**Claim:** Kept.\n")
        env = {k: v for k, v in os.environ.items() if k not in ("RESUME_TAILOR_HOME", "RESUME_TAILOR_CONFIG")}
        env["HOME"] = fake_home
        chk = subprocess.run([sys.executable, os.path.join(SCRIPTS, "check_variant.py"), "--check-setup"],
                             capture_output=True, text=True, env=env, cwd=ws)
        self.assertIn(os.path.join(glob_prof, "config.json"), chk.stdout)
        self.assertIn(os.path.join("resume-tailor", "templates", "ATS_Classic_Resume.tex"), chk.stdout)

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


class TestCheckSetup(Base):
    def test_fresh_install_fails_with_instructions(self):
        r = run("check_variant.py", "--check-setup", home=self.home)
        self.assertEqual(r.returncode, 1)
        self.assertTrue(any("no config.json" in l for l in lines(r.stdout, "FAIL")))

    def test_counts_todos_after_init(self):
        run("init_profile.py", "--resume", os.path.join(TEMPLATES, "Candidate_Name_Resume.tex"), home=self.home)
        r = run("check_variant.py", "--check-setup", home=self.home)
        self.assertTrue(any("22 TODO note(s) across 11 claim(s)" in l for l in lines(r.stdout, "WARN")), r.stdout)

    def test_names_missing_latex_packages(self):
        if not shutil.which("kpsewhich"):
            self.skipTest("kpsewhich not installed")
        tex = self.copy(os.path.join(TEMPLATES, "Candidate_Name_Resume.tex"), "A_B_Resume.tex")
        run("init_profile.py", "--resume", tex, home=self.home)
        src = read(tex).replace(
            "\\usepackage{needspace}", "\\usepackage{needspace,nosuchpkg-rt}")
        write(tex, src)
        r = run("check_variant.py", "--check-setup", home=self.home)
        self.assertTrue(any("nosuchpkg-rt" in l and "tlmgr install" in l for l in lines(r.stdout, "FAIL")), r.stdout)


@needs_tex
class TestGate(Base):
    def gate(self, tex, *extra):
        return run("check_variant.py", tex, *extra, home=self.home, cwd=os.path.dirname(tex))

    def test_templates_pass_against_themselves(self):
        for name in ("ATS_Classic_Resume.tex", "Candidate_Name_Resume.tex",
                     "Nurse_Example_Resume.tex", "Sales_Example_Resume.tex", "Sidebar_Two_Column_Resume.tex",
                     "Engineering_Manager_Resume.tex"):
            with self.subTest(name):
                tex = self.copy(os.path.join(TEMPLATES, name))
                r = self.gate(tex, "--base", tex)
                self.assertEqual(r.returncode, 0, r.stdout[-1500:])
                self.assertFalse(lines(r.stdout, "WARN"), "base vs itself should be clean")

    def test_own_label_and_skills_commands(self):
        # a recreated layout's own bold-label and skills commands, instead of the template's forms
        tex = self.copy(os.path.join(TEMPLATES, "Candidate_Name_Resume.tex"), "Casey_Nguyen_Resume.tex")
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
        tex = self.copy(os.path.join(TEMPLATES, "Candidate_Name_Resume.tex"))
        write(tex, read(tex).replace("\\bfseries #1\\par}", "\\bfseries \\MakeUppercase{#1}\\par}", 1))
        r = self.gate(tex, "--base", tex)
        self.assertFalse(lines(r.stdout, "WARN"), r.stdout[-1500:])
        self.assertTrue(any("sub-heading renders as 1 line" in l for l in lines(r.stdout, "PASS")))

    def test_accepted_warnings(self):
        base = self.copy(os.path.join(FIXTURES, "jake_style.tex"), "Lee_Park_Resume.tex")
        run("init_profile.py", "--resume", base, home=self.home)
        self.set_config(accepted_warnings=[{"pattern": "NOT CHECKED in this layout",
                                            "reason": "no role heading in this layout"}])
        r = self.gate(base, "--base", base)
        self.assertFalse(any("NOT CHECKED" in l for l in lines(r.stdout, "WARN")), r.stdout[-1500:])
        self.assertTrue(any("NOT CHECKED" in l and "no role heading" in l for l in lines(r.stdout, "ACCEPTED")))
        self.set_config(accepted_warnings=[{"pattern": "NOT CHECKED"}])  # no reason: refused, and said so
        r = self.gate(base, "--base", base)
        self.assertTrue(any("needs a pattern and a reason" in l for l in lines(r.stdout, "WARN")))

    def test_sidebar_template_drafts_summary_and_skills(self):
        run("init_profile.py", "--resume", os.path.join(TEMPLATES, "Sidebar_Two_Column_Resume.tex"), home=self.home)
        bank = self.bank()
        self.assertIn("- **Infrastructure & Cloud:** AWS (EKS, RDS, SQS, S3, Lambda)", bank)
        self.assertIn("Distributed Systems & Event Streaming", self.config()["tagline_parts"])

    def test_keywords_extract_beside_a_sidebar(self):
        # each of these wraps across a main-column line next to sidebar text
        tex = self.copy(os.path.join(TEMPLATES, "Sidebar_Two_Column_Resume.tex"))
        kw = os.path.join(self.tmp, "keywords.txt")
        write(kw, "exactly-once writes\nsub-minute status updates\nhash-partitioned PostgreSQL shards\n")
        r = self.gate(tex, "--base", tex, "--keywords", kw)
        self.assertTrue(any("3/3 JD keywords extract" in l for l in lines(r.stdout, "PASS")), r.stdout[-800:])

    def test_config_lists_catch_violations(self):
        base = self.copy(os.path.join(TEMPLATES, "Nurse_Example_Resume.tex"))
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
        for name, opening in (("Nurse_Example_Resume.tex", "Critical care registered nurse"),
                              ("ATS_Classic_Resume.tex", "Operations and program manager"),
                              ("Engineering_Manager_Resume.tex", "Engineering manager with 12 years")):
            with self.subTest(name):
                base = self.copy(os.path.join(TEMPLATES, name))
                var = self.copy(base, "v_" + name)
                write(var, read(base).replace(opening, "Senior " + opening, 1))
                r = self.gate(var, "--base", base)
                self.assertTrue(any("summary opens 'Senior'" in l for l in lines(r.stdout, "FAIL")), r.stdout[-800:])

    def test_certification_lists_are_not_shape_checked(self):
        # a Professional Development list of course names is not a set of accomplishment bullets
        base = self.copy(os.path.join(TEMPLATES, "Engineering_Manager_Resume.tex"), "Jordan_Reyes_Resume.tex")
        src = read(base).replace(
            "{\\bfseries Certifications:} Project Management Professional (PMP)",
            "{\\bfseries Professional Development:}\n\\begin{itemize}\n\\item Systems Engineering Fundamentals Course\n"
            "\\item Leadership Development Program (in progress)\n\\end{itemize}\nProject Management Professional (PMP)")
        write(base, src)
        r = self.gate(base, "--base", base)
        self.assertEqual(r.returncode, 0, r.stdout[-1500:])
        self.assertFalse(lines(r.stdout, "WARN"), r.stdout[-1500:])
        # experience bullets are still shape-checked
        write(base, src.replace("Grew the team from 3 to 9", "Growing the team from 3 to 9"))
        r = self.gate(base, "--base", base)
        self.assertTrue(any("opens with 'growing'" in l for l in lines(r.stdout, "WARN")), r.stdout[-1500:])

    def test_leadership_metrics_must_survive(self):
        # "from 14 to 9 weeks" and "20-month" are metrics: dropping them fails
        base = self.copy(os.path.join(TEMPLATES, "Engineering_Manager_Resume.tex"))
        write(base, read(base).replace("saved 5 weeks per program.",
                                       "cut test time from 14 to 9 weeks on a 20-month program."))
        var = self.copy(base, "v.tex")
        write(var, read(base).replace("from 14 to 9 weeks on a 20-month program", "on one program"))
        r = self.gate(var, "--base", base)
        fails = "\n".join(lines(r.stdout, "FAIL"))
        self.assertIn("14to9weeks", fails)
        self.assertIn("20-month", fails)

    def test_pdftitle_must_match_heading(self):
        tex = self.copy(os.path.join(TEMPLATES, "Candidate_Name_Resume.tex"), "v.tex")
        src = read(tex).replace("--- Senior Backend", "--- Staff Backend")
        write(tex, src)
        r = self.gate(tex)
        self.assertTrue(any("pdftitle" in l for l in lines(r.stdout, "FAIL")))

    def test_own_layout_lists_unrun_checks_and_still_gates(self):
        base = self.copy(os.path.join(FIXTURES, "jake_style.tex"), "Lee_Park_Resume.tex")
        run("init_profile.py", "--resume", base, home=self.home)
        self.set_config(skills_only=["Klaviyo"])
        var = os.path.join(self.tmp, "Lee_Park_resume.tex")
        src = read(base).replace("series in HubSpot", "series in Klaviyo")
        write(var, src)
        r = self.gate(var, "--base", base)
        self.assertTrue(any("NOT CHECKED in this layout" in l for l in lines(r.stdout, "WARN")))
        self.assertTrue(any("Klaviyo" in l for l in lines(r.stdout, "FAIL")))

    def test_worked_example_passes_with_its_open_ask(self):
        ex = os.path.join(self.tmp, "example")
        shutil.copytree(os.path.join(ROOT, "examples", "ledgerly-senior-ae"), ex)
        r = run("check_variant.py", "Sam_Okafor_resume.tex", "--base",
                os.path.join(TEMPLATES, "Sales_Example_Resume.tex"), "--keywords", "keywords.txt",
                home=self.home, cwd=ex)
        self.assertEqual(r.returncode, 0, r.stdout[-1500:])
        self.assertTrue(any("open asks" in l and "$100K" in l for l in lines(r.stdout, "WARN")))
        self.assertTrue(any(re.search(r"10/10 JD keywords extract", l) for l in lines(r.stdout, "PASS")))

    def test_evidence_bank_do_not_write_enforced_and_excluded_from_metrics(self):
        base = self.copy(os.path.join(TEMPLATES, "Nurse_Example_Resume.tex"))
        run("init_profile.py", "--resume", base, home=self.home)
        bank_file = os.path.join(self.home, "evidence-bank.md")
        bank_txt = (read(bank_file)
                    + '\n- **Claim:** Precepted 18 float nurses across 2 telemetry units, cutting orientation time 25%.\n'
                    + '- **Do not write:** "managed the ICU" or "cut readmissions 78%."\n'
                    + '\n## Open metric gaps — never fill these\n- Baseline behind 91% compliance\n')
        write(bank_file, bank_txt)
        var = self.copy(base, "Jordan_Ellis_resume.tex")
        # 1) Quoted Do-not-write phrase in evidence-bank.md fails scope gate even with empty config.json lists;
        #    78% (in Do not write) and 91% (in Open metric gaps) are NOT whitelisted, while 25% (in Claim) IS.
        src = read(base).replace(
            "Rebuilt the ICU-to-floor discharge checklist",
            "Managed the ICU and rebuilt the ICU-to-floor discharge checklist (78\\%, 91\\%, 25\\%)",
            1,
        )
        write(var, src)
        r = self.gate(var, "--base", base)
        self.assertEqual(r.returncode, 1)
        self.assertTrue(any("Managed the ICU" in l and "evidence-bank.md" in l for l in lines(r.stdout, "FAIL")),
                        r.stdout[-1000:])
        warns = "\n".join(lines(r.stdout, "WARN"))
        self.assertIn("78%", warns)
        self.assertIn("91%", warns)
        self.assertNotIn("25%", warns)

    def test_dropping_or_swapping_entire_bullet_warns_or_passes_with_drop_tag(self):
        base = self.copy(os.path.join(TEMPLATES, "ATS_Classic_Resume.tex"))
        run("init_profile.py", "--resume", base, home=self.home)
        # Swap the Support Operations bullet (9,000+ and 24%) for a verified off-resume evidence-bank claim (45%)
        with open(os.path.join(self.home, "evidence-bank.md"), "a", encoding="utf-8") as f:
            f.write("\n## Off-resume evidence (swap-in pool)\n"
                    "- **Claim:** Built a vendor scorecard across 40+ carriers, cutting SLA misses 45%.\n")
        var_dir = os.path.join(self.tmp, "toApply", "Acme")
        os.makedirs(var_dir)
        var = os.path.join(var_dir, "Taylor_Morgan_resume.tex")
        write(os.path.join(var_dir, "job_description.txt"), "https://example.com/job\n" + ("word " * 160))
        dropped = ("\t\t\\item {\\bfseries Support Operations:} Audited 9,000+ Zendesk tickets to isolate top setup "
                   "blockers, published 25 self-serve runbooks, and lowered onboarding ticket volume 24\\% over two quarters.")
        swapped = ("% Base: ATS_Classic_Resume.tex | https://example.com/job | 2026-12-09\n"
                   + read(base).replace(dropped,
                                        "\t\t\\item {\\bfseries Vendor Operations:} Built a vendor scorecard across "
                                        "40+ carriers, cutting SLA misses 45\\%."))
        self.assertNotIn("9,000+", swapped)
        write(var, swapped)
        # Without # drop:, omitting an entire bullet warns rather than hard-failing
        r1 = self.gate(var, "--base", base)
        self.assertEqual(r1.returncode, 0, r1.stdout[-1200:])
        self.assertTrue(any("omitted with dropped bullet" in l and "24%" in l and "9,000+" in l
                            for l in lines(r1.stdout, "WARN")), r1.stdout[-1200:])
        # With # drop: in keywords.txt, it passes cleanly with zero WARNs
        kw = os.path.join(var_dir, "keywords.txt")
        write(kw, "Salesforce\n# drop: 9,000+, 24%\n")
        r2 = self.gate(var, "--base", base, "--keywords", kw)
        self.assertEqual(r2.returncode, 0, r2.stdout[-1200:])
        self.assertFalse(lines(r2.stdout, "WARN"), r2.stdout[-1200:])
        self.assertTrue(any("omitted in approved drop" in l for l in lines(r2.stdout, "PASS")))


class TestApplicationForm(unittest.TestCase):
    """classify() only: no network."""

    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("check_application",
                                                      os.path.join(SCRIPTS, "check_application.py"))
        cls.mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.mod)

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


if __name__ == "__main__":
    unittest.main()
