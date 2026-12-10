#!/usr/bin/env python3
"""Pack your resume-tailor profile into one zip, or unpack it, so it can travel.

For a session whose files vanish when it ends (a chat app's sandbox, such as the
Claude app with a skill uploaded) or a move to another computer. Keep the zip
where you'll find it next time (a Claude Project's files, a cloud drive), and
upload it at the start of the next session.

Usage:
  profile_bundle.py export [--out resume-tailor-profile.zip] [--no-variants]
  profile_bundle.py import resume-tailor-profile.zip [--local] [--out-dir DIR] [--force]

export   packs config.json, evidence-bank.md and recent-applications.md from the
         profile folder, the base resume (.tex and its PDF, plus any .cls/.sty/image
         files beside it), and the text files of earlier tailored versions under
         output_dir (.tex, job_description.txt, keywords.txt, notes; no PDFs).
         --no-variants leaves the earlier versions out.
import   unpacks a bundle into the profile folder (or <repo>/.resume-tailor/ with
         --local) and the resumes into --out-dir (default: <profile>/resumes), then
         points base_resume and output_dir in config.json at the new places.
         Existing profile files are kept unless you pass --force.

Exit code 0 = done, 1 = refused (nothing written), 2 = not a bundle.
"""
import argparse
import datetime
import json
import os
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
from init_profile import local_profile_dir, profile_dir  # noqa: E402

FORMAT = "resume-tailor-profile"
PROFILE_FILES = ("config.json", "evidence-bank.md", "recent-applications.md")
BASE_SIDE_EXT = (".cls", ".sty", ".png", ".jpg", ".jpeg", ".eps")
VARIANT_EXT = (".tex", ".txt", ".md", ".json")


def export(out, with_variants):
    prof = profile_dir()
    cfg_path = os.path.join(prof, "config.json")
    if not os.path.exists(cfg_path):
        print(f"REFUSED: no config.json in {prof}; set up the profile first (init_profile.py)")
        return 1
    cfg = json.load(open(cfg_path, encoding="utf-8"))
    files = {}  # path in zip -> path on disk
    for name in PROFILE_FILES:
        if os.path.exists(os.path.join(prof, name)):
            files["profile/" + name] = os.path.join(prof, name)

    out_dir = os.path.realpath(os.path.expanduser(cfg.get("output_dir") or ""))
    base = os.path.realpath(os.path.expanduser(cfg.get("base_resume") or ""))
    base_rel = None
    if base and os.path.isfile(base):
        bdir = os.path.dirname(base)
        # keep the base where it sits under output_dir, so variant folders keep their place beside it
        in_out = out_dir and os.path.commonpath([bdir, out_dir]) == out_dir
        prefix = os.path.relpath(bdir, out_dir) if in_out else "."
        stem = os.path.splitext(os.path.basename(base))[0]
        for f in sorted(os.listdir(bdir)):
            full = os.path.join(bdir, f)
            if os.path.isfile(full) and (f in (stem + ".tex", stem + ".pdf") or f.lower().endswith(BASE_SIDE_EXT)):
                files[os.path.normpath(os.path.join("resumes", prefix, f)).replace(os.sep, "/")] = full
        base_rel = os.path.normpath(os.path.join(prefix, os.path.basename(base))).replace(os.sep, "/")

    if with_variants and out_dir and os.path.isdir(out_dir):
        for root, dirs, names in os.walk(out_dir):
            dirs[:] = sorted(d for d in dirs if not d.startswith("."))
            if os.path.realpath(root) == out_dir:
                continue  # top level: the base and its files are handled above
            for f in sorted(names):
                if f.lower().endswith(VARIANT_EXT):
                    rel = os.path.relpath(os.path.join(root, f), out_dir).replace(os.sep, "/")
                    files.setdefault("resumes/" + rel, os.path.join(root, f))

    manifest = {"format": FORMAT, "version": 1, "base_resume": base_rel,
                "exported": datetime.date.today().isoformat()}
    out = os.path.abspath(os.path.expanduser(out))
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("bundle.json", json.dumps(manifest, indent=2) + "\n")
        for arc, disk in sorted(files.items()):
            z.write(disk, arc)
    variants = len({a.split("/")[-2] for a in files if a.startswith("resumes/") and a.count("/") >= 2})
    print(f"EXPORTED: {out}")
    print(f"  profile files: {sum(a.startswith('profile/') for a in files)}; base resume: {base_rel or 'none'}; "
          f"earlier versions: {variants if with_variants else 'left out'}")
    print("  Keep this file and upload it at the start of your next session.")
    return 0


def safe_members(z):
    """Zip entries that stay inside the folder they unpack to (no absolute paths, no '..')."""
    out = []
    for info in z.infolist():
        name = info.filename
        parts = name.replace("\\", "/").split("/")
        if name.startswith(("/", "\\")) or ".." in parts or ":" in parts[0]:
            raise ValueError(f"unsafe path in bundle: {name}")
        if not info.is_dir():
            out.append(info)
    return out


def import_bundle(path, local, out_dir, force):
    try:
        z = zipfile.ZipFile(path)
        manifest = json.loads(z.read("bundle.json"))
        if manifest.get("format") != FORMAT:
            raise ValueError("bundle.json is not a resume-tailor profile")
        members = safe_members(z)
    except (zipfile.BadZipFile, KeyError, ValueError, OSError) as e:
        print(f"NOT A BUNDLE: {path} ({e})")
        return 2
    prof = local_profile_dir() if local else profile_dir()
    out_dir = os.path.abspath(os.path.expanduser(out_dir or os.path.join(prof, "resumes")))
    clash = [n for n in PROFILE_FILES if os.path.exists(os.path.join(prof, n))
             and any(m.filename == "profile/" + n for m in members)]
    if clash and not force:
        print(f"REFUSED: {prof} already has {', '.join(clash)}; pass --force to replace them")
        return 1
    os.makedirs(prof, exist_ok=True)
    written = 0
    for m in members:
        if m.filename.startswith("profile/"):
            dest = os.path.join(prof, m.filename[len("profile/"):])
        elif m.filename.startswith("resumes/"):
            dest = os.path.join(out_dir, m.filename[len("resumes/"):])
        else:
            continue
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, "wb") as f:
            f.write(z.read(m))
        written += 1

    cfg_path = os.path.join(prof, "config.json")
    if os.path.exists(cfg_path):
        cfg = json.load(open(cfg_path, encoding="utf-8"))
        cfg["output_dir"] = out_dir
        if manifest.get("base_resume"):
            cfg["base_resume"] = os.path.normpath(os.path.join(out_dir, manifest["base_resume"]))
        with open(cfg_path, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
            f.write("\n")
    print(f"IMPORTED: {written} file(s) from {path} (exported {manifest.get('exported', '?')})")
    print(f"  profile: {prof}")
    print(f"  resumes: {out_dir}")
    if local:
        print("  (local profile: set RESUME_TAILOR_HOME to it if the scripts run from another folder)")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    ex = sub.add_parser("export", help="pack the profile into a zip")
    ex.add_argument("--out", default="resume-tailor-profile.zip")
    ex.add_argument("--no-variants", action="store_true", help="leave earlier tailored versions out")
    im = sub.add_parser("import", help="unpack a profile zip")
    im.add_argument("bundle")
    im.add_argument("--local", action="store_true", help="unpack into <repo>/.resume-tailor/")
    im.add_argument("--out-dir", help="where the resumes go (default: <profile>/resumes)")
    im.add_argument("--force", action="store_true", help="replace existing profile files")
    a = ap.parse_args()
    if a.cmd == "export":
        return export(a.out, not a.no_variants)
    return import_bundle(a.bundle, a.local, a.out_dir, a.force)


if __name__ == "__main__":
    sys.exit(main())
