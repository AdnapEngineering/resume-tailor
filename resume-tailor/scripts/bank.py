#!/usr/bin/env python3
"""Read the evidence bank entry by entry, so a long one doesn't have to be read whole.

  bank.py                      index: every section and entry, with its size
  bank.py --core               everything that isn't a claim: skills and years, exclusions, open
                               gaps, angles, the requirement -> evidence map (read before mapping)
  bank.py "Sharding" Acme      print in full the entries whose title, or whose employer/section
                               heading, contains each term
  bank.py --grep Redis "P&L"   the entries that mention each term anywhere, with the matching
                               lines (run before calling a requirement a gap)

Reads evidence-bank.md in your profile folder. Terms ignore case. Exit code 1 when there is no
bank, or a title term matches nothing.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_variant import bank_path, keyword_extracts  # noqa: E402

USAGE = __doc__
CLAIM = re.compile(r"\*\*Claim:?\*\*:?\s*(.*)")


def load(text):
    """[(section, title, [lines])]. A section's own lines are an entry titled like the section."""
    text = re.sub(r"<!--.*?-->\n?", "", text, flags=re.S)
    out, section, blank = [], "", True
    for line in text.splitlines():
        head = re.match(r"(#{2,4})\s+(.*)", line)
        bold = re.match(r"\*\*(.+?)\*\*", line)
        if head and len(head.group(1)) == 2:
            section = head.group(2).strip()
            out.append((section, section, [line]))
        elif section and (head or (bold and blank)):
            out.append((section, (head.group(2) if head else bold.group(1)).strip(" :"), [line]))
        elif out and line.strip() != "---":
            out[-1][2].append(line)
        blank = not line.strip()
    return [(sec, label(title, lines), lines) for sec, title, lines in out if title != "Contents"]


def label(title, lines):
    """A bullet drafted with no label of its own is titled "Bullet": show its claim instead."""
    if title != "Bullet":
        return title
    claim = next((m.group(1) for m in map(CLAIM.search, lines) if m), "")
    return f"Bullet: {claim[:70]}{'…' if len(claim) > 70 else ''}"


def paragraphs(lines):
    """Wrapped lines joined, so a phrase split across two lines is still found."""
    out = []
    for ln in lines:
        if not ln.strip():
            out.append("")
        elif out and out[-1] and not re.match(r"\s*(?:[-*|#]|\d+\.)", ln):
            out[-1] += " " + ln.strip()
        else:
            out.append(ln.strip())
    return [p for p in out if p]


def show(entry):
    print("\n".join(entry[2]).rstrip() + "\n")


def grep(entries, term):
    """Whole-term matches ("Go" isn't in "Google"), or plain substrings when there are none."""
    whole = lambda p: keyword_extracts(term, p.lower().replace("-", ""))
    part = lambda p: term.lower() in p.lower()
    for found, note in ((whole, ""), (part, " (inside longer words only)")):
        hits = [(e, rows) for e in entries if (rows := [p for p in paragraphs(e[2]) if found(p)])]
        if hits:
            print(f"=== {term}{note}")
            for (sec, title, _), rows in hits:
                print(f"[{title}]" if sec == title else f"[{sec} > {title}]")
                for r in rows[:4]:
                    print("   " + (r if len(r) <= 240 else r[:240] + "…"))
                if len(rows) > 4:
                    print(f"   (+{len(rows) - 4} more)")
            return
    print(f"=== {term}\n   nothing in the bank")


def main(args):
    if args and args[0] in ("-h", "--help"):
        print(USAGE)
        return 0
    path = bank_path()
    if not os.path.exists(path):
        print(f"No evidence bank at {path}: run init_profile.py --resume <your resume> first.", file=sys.stderr)
        return 1
    with open(path, encoding="utf-8") as f:
        entries = load(f.read())
    if not args:
        for sec, title, lines in entries:
            size = f"({sum(len(ln) + 1 for ln in lines) / 1000:.1f}k)"
            print(f"## {title} {size}" if sec == title else f"- {title} {size}")
        return 0
    if args[0] == "--core":
        claims = {e[0] for e in entries if any(CLAIM.search(ln) for ln in e[2])}
        for e in entries:
            if e[0] not in claims:
                show(e)
        return 0
    if args[0] == "--grep":
        if len(args) < 2:
            print("--grep needs at least one term", file=sys.stderr)
            return 1
        for term in args[1:]:
            grep(entries, term)
        return 0
    missing, shown = [], set()
    for term in args:
        found = [i for i, e in enumerate(entries) if term.lower() in e[0].lower() or term.lower() in e[1].lower()]
        if not found:
            missing.append(term)
        for i in found:
            if i not in shown:
                shown.add(i)
                show(entries[i])
    for term in missing:
        print(f"No entry titled '{term}': try  bank.py --grep '{term}'", file=sys.stderr)
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
