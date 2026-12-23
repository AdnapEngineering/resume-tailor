# Development

[← README](../README.md)

Issues and pull requests are welcome. **The repo is public**, so keep real names, employers and resume text out of issues, fixtures and examples.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

They need only the standard library and use a throwaway profile folder, so they never touch yours. Tests that compile LaTeX are skipped if `pdflatex` isn't installed. GitHub Actions runs them all on Python 3.10 and 3.13, for every pull request and every push to `main`.

## Releases

Pushing a tag such as `v1.2.0` publishes a GitHub release with `resume-tailor.zip`, the skill folder that people upload to the Claude app. The zip doesn't change until the next tag, so tag a release when a change should reach them.

## Layout

```text
resume-tailor/
├── README.md                          # Overview, prerequisites, and quickstart
├── setup.sh / setup.ps1               # One-step tool install (LaTeX + Poppler) and setup check
├── HOW_TO_CUSTOMIZE.md                # Setting up your profile, with examples per career
├── LICENSE                            # MIT License
├── .agents/                           # Workspace skill discovery for Antigravity (agy) and Codex
├── .github/workflows/                 # Tests on every PR; release.yml attaches resume-tailor.zip to each v* tag
├── .claude/                           # Workspace skill discovery for Claude Code
├── docs/                              # Install, checks, templates and development pages, with screenshots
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
        ├── words.py                   # Verbs that open a bullet, in any field (shared by the two above)
        ├── bank.py                    # Reads a long evidence bank entry by entry, and searches it
        ├── check_application.py       # Reads the application form: cover letter field, written questions
        └── profile_bundle.py          # Packs / unpacks your profile as one zip (chat apps, new computers)
```
