# Worked example

A full run of the skill on a fictional posting, so you can see what it produces before installing anything. Everyone and everything here is made up.

![Base resume next to the version tailored for the Ledgerly posting](before-after.png)

| File | What it is |
|---|---|
| [`ledgerly-senior-ae/job_description.txt`](ledgerly-senior-ae/job_description.txt) | The posting, saved verbatim (step 1) |
| [`ledgerly-senior-ae/proposal.md`](ledgerly-senior-ae/proposal.md) | The change set the skill proposes and waits for approval on (step 6) |
| [`ledgerly-senior-ae/keywords.txt`](ledgerly-senior-ae/keywords.txt) | Keywords the approved set places, plus one open question (`# ask:`) and one declared gap (`# gap:`) |
| [`ledgerly-senior-ae/Sam_Okafor_resume.tex`](ledgerly-senior-ae/Sam_Okafor_resume.tex) / [`.pdf`](ledgerly-senior-ae/Sam_Okafor_resume.pdf) | The tailored resume |
| [`ledgerly-senior-ae/gate.txt`](ledgerly-senior-ae/gate.txt) | `check_variant.py` output for it (step 8) |

The base resume is [`Sam_Okafor_Resume.tex`](Sam_Okafor_Resume.tex), next to the example folder the way your base sits in `output_dir` above each company folder.

**What to notice**
- **Mostly re-ordering, little rewriting.** The title takes the posting's team name, the tagline swaps in a finance part, finance moves ahead of operations in the summary, the Pipeline bullet moves up, and MEDDICC's row goes first. Every number is unchanged.
- **The posting asked for something the resume can't prove.** It wants deals over $100K; the evidence only shows an average of $96K. The skill doesn't write it in. It raises it as a question (`# ask:`), and the gate warns until it's answered.
- **A nice-to-have with no evidence stays a gap.** NetSuite is listed as `# gap:` and appears nowhere on the page.

In a real run every change traces to your own evidence bank in `~/.config/resume-tailor/`; this example has none, so the proposal cites the base resume's lines instead.

Regenerate the gate output from the repo root:

```bash
cd examples/ledgerly-senior-ae
python3 ../../resume-tailor/scripts/check_variant.py Sam_Okafor_resume.tex \
  --base ../Sam_Okafor_Resume.tex --keywords keywords.txt
```
