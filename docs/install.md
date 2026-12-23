# Install

[← README](../README.md)

This page is for Claude Code, Codex and Antigravity on your computer. For the Claude app, see [Use it in the Claude app](claude-app.md).

## Tools

You need Python 3.10 or newer, LaTeX to build the PDF and Poppler to read it back. There are no Python packages to install.

The setup script asks before each install, skips what you already have and ends with the skill's own check:

```bash
sh setup.sh                                          # macOS, Linux, WSL (TinyTeX + Poppler)
powershell -ExecutionPolicy Bypass -File setup.ps1   # Windows (winget: MiKTeX + Poppler)
```

Add `--dry-run` (`-DryRun` on Windows) to see what it would do first.

### By hand

**The light way** is [TinyTeX](https://yihui.org/tinytex/), which takes well under 1 GB and needs no admin rights. On Windows, follow the steps on its site.

```bash
curl -sL "https://yihui.org/tinytex/install-bin-unix.sh" | sh      # macOS / Linux
tlmgr install titlesec enumitem needspace eso-pic fancyhdr microtype psnfss charter paracol
```

The second line adds the packages the [templates](templates.md) use. If your own resume needs others, the [setup check](#check-the-setup) names them and gives the `tlmgr install` line. You also need Poppler: `sudo apt-get install poppler-utils` on Debian and Ubuntu, `brew install poppler` on macOS.

**Or install a full LaTeX distribution with Poppler:**

```bash
# Debian, Ubuntu or WSL
sudo apt-get install texlive-latex-base texlive-latex-recommended texlive-latex-extra texlive-fonts-recommended poppler-utils

# macOS (Homebrew)
brew install --cask mactex-no-gui
brew install poppler
```

```powershell
# Windows
winget install MiKTeX.MiKTeX oschwartz10612.Poppler
# or, with Scoop: scoop install latex poppler
```

In MiKTeX Console, set "Install missing packages on-the-fly" to **Yes**, so `pdflatex` can run without stopping to ask.

A resume that loads `fontspec`, as Awesome-CV does, needs XeLaTeX or LuaLaTeX instead: `tlmgr install xetex`, or `texlive-xetex` on Debian and Ubuntu.

## Use it from any folder

Opening Claude Code, Codex or Antigravity (`agy`) inside this repo finds the skill on its own, through `.claude/` and `.agents/`. To use it from other folders, link it into your agent's skills folder:

| Agent | Skills folder |
|---|---|
| Claude Code (`claude`) | `~/.claude/skills` |
| Codex (`codex`) | `~/.agents/skills` (some versions read `~/.codex/skills`; see the [Codex skills docs](https://developers.openai.com/codex/skills)) |
| Antigravity (`agy`) | `~/.gemini/config/skills` |

On Linux, macOS or WSL, from the repo folder:

```bash
SKILLS=~/.claude/skills   # or the folder for your agent
mkdir -p "$SKILLS"
ln -s "$(pwd)/resume-tailor" "$SKILLS/resume-tailor"
```

On Windows (PowerShell):

```powershell
$Skills = "$HOME\.claude\skills"   # or the folder for your agent
New-Item -ItemType Directory -Force $Skills | Out-Null
New-Item -ItemType Junction -Path "$Skills\resume-tailor" -Target "$PWD\resume-tailor"
```

Restart the agent if the skill doesn't show up.

## If your agent can't write outside the repo

Some agents run commands in a sandbox where `~/.config` is read-only. `init_profile.py` then keeps your profile and resumes in `.resume-tailor/` inside the repo, which git ignores. Pass `--local` to choose that yourself.

## Check the setup

```bash
python3 resume-tailor/scripts/check_variant.py --check-setup
```

It reports missing tools, a missing config or base resume, and how many evidence-bank entries still have TODO notes.

## Update

```bash
git pull
```

Your profile is outside the repo, or ignored by git with `--local`, so an update never touches it. If an update adds a setting, its default applies until you set it.

## Move to another computer

```bash
python3 resume-tailor/scripts/profile_bundle.py export                             # on the old one
python3 resume-tailor/scripts/profile_bundle.py import resume-tailor-profile.zip   # on the new one
```

The zip holds your profile, your base resume and the text of your earlier tailored versions.
