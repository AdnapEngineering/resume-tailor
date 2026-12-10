# Running in a chat app

In a chat app (the Claude app with this skill uploaded, or similar), the
sandbox's files vanish when the chat ends, so the profile travels as a zip
the user keeps and attaches at the start of each chat
(`resume-tailor-profile.zip`). If it sits in a Project's files but you
can't open it from the sandbox, ask the user to attach it to the chat.
- **Start:** if there's no profile, ask for the bundle before anything
  else. With one, run `python3 <skill>/scripts/profile_bundle.py import
  <zip> --out-dir <working dir>/resumes` and carry on. Without one, this is
  a first run.
- **Hand back the bundle** whenever the profile changes: at each first-run
  checkpoint the user approves, after new evidence is recorded (step 7),
  and after a variant is delivered. Run `profile_bundle.py export --out
  <file>` into the folder the app offers for download, attach it, and say
  in one line to replace the old copy. If the chat may end before the next
  checkpoint (a long interview), hand it back early.
- **No LaTeX in the sandbox:** run `--check-setup` first. If `pdflatex`,
  `pdfinfo` or `pdftotext` is missing and can't be installed here, gate
  with `--source-only` (step 8), then hand over the `.tex` with these
  steps: open overleaf.com (free account), New Project, Upload Project,
  pick the `.tex` (plus any `.cls` beside the base), Recompile, Download
  PDF, and upload that PDF here. Save it next to the `.tex` as
  `<name>.pdf` and rerun the gate with `--no-compile` for the PDF checks.
- **No network to the job boards:** step 10's script exits 4 (`OFFLINE`):
  read the form with the app's own web tool, or ask the user to paste the
  questions.
