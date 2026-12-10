#!/usr/bin/env sh
# One-step setup for resume-tailor on macOS, Linux or WSL.
#
#   sh setup.sh            ask before each install
#   sh setup.sh --yes      install without asking
#   sh setup.sh --dry-run  print what it would do, change nothing
#
# Installs what the checks need and nothing else:
#   - LaTeX (pdflatex): TinyTeX in your home folder (no admin password), plus the
#     LaTeX packages the bundled templates use
#   - Poppler (pdfinfo, pdftotext): Homebrew on macOS, your package manager on Linux
#     (asks for your password through sudo)
# Then runs the skill's own setup check. Python 3.10+ must already be installed.
set -eu

YES=0
DRY=0
for arg in "$@"; do
  case "$arg" in
    --yes|-y) YES=1 ;;
    --dry-run) DRY=1 ;;
    -h|--help) sed -n '2,14p' "$0"; exit 0 ;;
    *) echo "unknown option: $arg (try --help)"; exit 2 ;;
  esac
done

HERE=$(cd "$(dirname "$0")" && pwd)
TEX_PACKAGES="titlesec enumitem needspace eso-pic fancyhdr microtype psnfss charter paracol"

say() { printf '%s\n' "$*"; }
run() {
  say "  \$ $*"
  [ "$DRY" -eq 1 ] || sh -c "$*"
}
ask() {
  [ "$YES" -eq 1 ] && return 0
  [ "$DRY" -eq 1 ] && return 0
  printf '%s [y/N] ' "$1"
  read -r reply </dev/tty || reply=""
  case "$reply" in y|Y|yes|YES) return 0 ;; *) return 1 ;; esac
}
have() { command -v "$1" >/dev/null 2>&1; }

say "== resume-tailor setup =="

# 1. Python
PY=""
for p in python3 python; do
  if have "$p" && "$p" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' 2>/dev/null; then
    PY=$p; break
  fi
done
if [ -z "$PY" ]; then
  say "Python 3.10 or newer is needed and wasn't found."
  say "  macOS: brew install python   |   Ubuntu/Debian: sudo apt-get install python3   |   or https://www.python.org/downloads/"
  exit 1
fi
say "Python: $($PY --version 2>&1)"

OS=$(uname -s)

# TinyTeX puts its programs here; add them to this run's PATH when they exist
for d in "$HOME"/.TinyTeX/bin/* "$HOME"/Library/TinyTeX/bin/* "$HOME"/bin; do
  [ -d "$d" ] && PATH="$d:$PATH"
done
export PATH

# 2. LaTeX
if have pdflatex; then
  say "LaTeX: $(command -v pdflatex)"
else
  say "LaTeX (pdflatex) isn't installed. TinyTeX is the lightest option: under 1 GB, in your home folder."
  if ask "Install TinyTeX now?"; then
    if have curl; then
      run 'curl -sL "https://yihui.org/tinytex/install-bin-unix.sh" | sh'
    elif have wget; then
      run 'wget -qO- "https://yihui.org/tinytex/install-bin-unix.sh" | sh'
    else
      say "Neither curl nor wget is available to download TinyTeX."; exit 1
    fi
    for d in "$HOME"/.TinyTeX/bin/* "$HOME"/Library/TinyTeX/bin/*; do
      [ -d "$d" ] && PATH="$d:$PATH"
    done
    export PATH
  else
    say "Skipped. See the README's Prerequisites for other ways to install LaTeX."
  fi
fi

# LaTeX packages the bundled templates load (only where tlmgr manages the install)
if { [ -d "$HOME/.TinyTeX" ] || [ -d "$HOME/Library/TinyTeX" ]; } && have tlmgr; then
  run "tlmgr install $TEX_PACKAGES"
elif [ "$DRY" -eq 1 ] && ! have pdflatex; then
  run "tlmgr install $TEX_PACKAGES"  # what a TinyTeX install would run next
fi

# 3. Poppler (pdfinfo, pdftotext)
if have pdftotext && have pdfinfo; then
  say "Poppler: $(command -v pdftotext)"
else
  say "Poppler (pdfinfo, pdftotext) isn't installed. The checks read the finished PDF with it."
  if [ "$OS" = "Darwin" ]; then
    if have brew; then
      ask "Install it with Homebrew (brew install poppler)?" && run "brew install poppler"
    else
      say "Install Homebrew from https://brew.sh first, then run: brew install poppler"
    fi
  elif have apt-get; then
    ask "Install it with apt (asks for your password)?" && run "sudo apt-get install -y poppler-utils"
  elif have dnf; then
    ask "Install it with dnf (asks for your password)?" && run "sudo dnf install -y poppler-utils"
  elif have pacman; then
    ask "Install it with pacman (asks for your password)?" && run "sudo pacman -S --noconfirm poppler"
  elif have zypper; then
    ask "Install it with zypper (asks for your password)?" && run "sudo zypper install -y poppler-tools"
  else
    say "Install Poppler with your system's package manager (the package is usually poppler-utils)."
  fi
fi

# 4. The skill's own check
say ""
say "== setup check =="
if [ "$DRY" -eq 1 ]; then
  say "  \$ $PY $HERE/resume-tailor/scripts/check_variant.py --check-setup"
  exit 0
fi
"$PY" "$HERE/resume-tailor/scripts/check_variant.py" --check-setup || true
say ""
say "Tools are ready when pdflatex, pdfinfo and pdftotext show PASS above."
say "A missing config.json or base resume is expected on a first run: open your agent in this"
say "folder and say \"Set up resume-tailor for me. My resume is at <path>.\""
case ":$PATH:" in
  *TinyTeX*) say "TinyTeX was added for this run only. If pdflatex isn't found later, open a new terminal." ;;
esac
