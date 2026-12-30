# What the checks verify

[← README](../README.md)

`check_variant.py` compiles a tailored resume and checks the result. Your agent runs it for you, and you can run it yourself:

```bash
python3 resume-tailor/scripts/check_variant.py \
  ~/Documents/resumes/toApply/Acme/Your_Name_resume.tex \
  --base ~/Documents/resumes/Your_Name_Resume.tex \
  --keywords ~/Documents/resumes/toApply/Acme/keywords.txt
```

A **FAIL** has to be fixed before the resume ships. A **WARN** is something to look at. Every run ends with a `SUMMARY:` line that says the same in everyday words, such as "1 required check(s) failed (sentence style): fix before sending". Your agent reports that line first.

| Gate | Type | What It Verifies |
| :--- | :--- | :--- |
| **`render`** | Hard FAIL / WARN | No unescaped `%` after a number in LaTeX source; LaTeX compiles cleanly (2 passes, with the engine the layout needs); PDF page count `<= max_pages`; page 1 ends on a complete bullet (WARN if split). |
| **`no-wrap`** | Hard FAIL (template layout) | The centered 3-part tagline under `\sectionhead{<Role Title>}` renders on a single line in the extracted PDF text. |
| **`metadata`** | Hard FAIL (template layout) | The `pdftitle` in `\hypersetup` matches the visible role heading, so an ATS doesn't read a stale title. |
| **`ats`** | Hard FAIL / WARN | Date ranges use ASCII hyphens (`-`), not Unicode en/em-dashes (`–`/`—`) that break Workday imports (a month-name range like `May 2022 – Present` is a WARN); zero garbled `(cid:N)` or `U+FFFD` glyphs; `mailto:` email address is printed as visible text; every placed keyword in `keywords.txt` extracts via `pdftotext` as a whole term (a plural or an -ed/-ing form counts; "Java" inside "JavaScript" doesn't), in layout or reading order so a sidebar doesn't split a wrapped line (while reporting `# gap:`, `# ask:`, and `# drop:` lines). WARN when a word breaks across lines at its own hyphen, because an ATS can read "cross-functional" as "crossfunctional". |
| **`facts`** | Hard FAIL / WARN | Every employer, job title held and date range is one your base resume gives; your name, email and phone number are unchanged; every degree, school, license and certification is in the base or your evidence bank, wherever it's named ("CEN-certified" in a summary counts). WARN if a credential was left out, a job header gained a note in brackets, or an education detail is new. |
| **`shape`** | Hard FAIL / WARN | On `\item` lines: no em-dash asides (`---` or `—`), at most 1 semicolon, at most 1 participial clause (`, <verb>ing`; a list like "sales, marketing, and engineering" isn't one), no first-person pronouns (`I`, `my`, `we`, `our`; the numeral in "Level I" is fine), zero hits from the banlist, opens with a past-tense verb, or a present-tense one under a role you still hold (WARN), and doesn't end on pure process/collaboration (WARN). |
| **`scope`** | Hard FAIL / WARN | No `skills_only` terms in work bullets or the summary (a Projects section may name them); no `off_surface` terms anywhere on the page; no `do_not_write`, `custom_scope_fails`, or quoted `evidence-bank.md` `Do not write` matches; no `forbidden_sections`; `"Senior"` not used in the summary opener when the role title isn't Senior (WARN for Principal, Staff, Lead, Director, VP, Head or Chief); your total years not pinned to one skill unless the base or bank records that many (WARN); parenthetical attributions like `(director-led …)` preserved from the base resume. No keyword marked `# gap:` is claimed on the page (WARN if the gap line has a note or a list, or the base already mentions it). No bullet uses a stronger verb than the base bullet it came from, such as "ran" becoming "led", and no credit like "led by the sales manager" has gone from it (WARN). No bullet reaches wider than its base bullet, such as gaining "hospital-wide" (WARN). No reworded bullet has a Ceiling still marked TODO in the bank (WARN). |
| **`density`** | WARN | Bullets over 60 words, sentences over 45 and summaries over 75 (change them in the config); a summary that repeats two or more figures, or a whole clause, from the first two bullets. |
| **`skills`** | Hard FAIL | Every skill in `core_skills` is still in the skills section (only when you set the list). |
| **`tagline`** | WARN | The tagline has three parts, and its middle parts are ones you've approved in `tagline_parts` (when you set the list). |
| **`thread`** | WARN | The variant opens with a `% Thread:` comment: the application's one-sentence argument, which bullet order and a cover letter follow. |
| **`spelling`** | Hard FAIL | Brand and tool names match owner casing (`GitHub`, `TypeScript`, `LinkedIn`…), plus any you add under `misspelled`. |
| **`evidence`** | Hard FAIL / WARN | Every figure in retained base bullets/summary survives unrounded in the variant: percentages, money, durations, sizes and scales (`40M+`, `850ms`, `2.3x`) `FAIL` if stripped, and any figure, plain counts like `14 services` included, `FAIL`s if it's replaced by one nothing records. A plain count simply left out is a `WARN`, as are the figures of a base bullet cut whole (`# drop:` makes either a `PASS`); any new figure not in the base or positive claims in your evidence bank triggers a WARN. |
| **`layout`** | WARN | In a LaTeX layout other than the bundled template, lists the checks that couldn't run (the two marked *template layout* above) so nothing passes silently. |

The lists named in the table (`skills_only`, `do_not_write` and the rest) are yours to fill in. [How to customize](../HOW_TO_CUSTOMIZE.md#step-4-review-configjson) explains each one, with examples for different careers.

## Keywords

`keywords.txt` holds the posting's keywords that the resume should contain, one per line. Three prefixes mark the ones that aren't on the page:

- `# gap:` you don't have it, so it's left out. The check fails if it turns up on the page anyway.
- `# ask:` you might have it, but nothing on record proves it. The check warns until you've answered.
- `# drop:` you chose to leave it out

## Facts

The script compares each tailored version with your base resume. You can change the headline at the top to match the job, shorten dates to years, cut an old job or write BSN for Bachelor of Science in Nursing. You can't change who you worked for, the title you held, when, or what you're licensed to do. No setting turns this off. If your base resume has a mistake, fix it there first.

The script can't tell whether your base resume is true. It only makes sure that tailoring doesn't change it, and `--compare` shows you what changed when it was converted.

### After converting to LaTeX

`check_variant.py Your_Name_Resume.tex --compare resume.docx` lists what differs between a new LaTeX base and the file it came from: employers, titles, dates, credentials, contact details, numbers and bullets. It never fails anything. Go through the list and fix what shouldn't have changed.

## Stronger verbs

The script compares each bullet with the one it came from in your base resume, using this order from weakest to strongest: contributed or helped, supported, built, owned, led, designed or created, managed. A verb that isn't in the list, such as "ran" or "cut", counts the same as "built". Going up is a warning, not a failure, because the stronger verb may be true. Check it against that claim's ceiling in your evidence bank.

It also warns about words that widen a claim, such as "company-wide" or "single-handedly", and about tool names that neither your base nor your evidence bank has. It can't judge a bullet that's new, or a claim made bigger in some other way. Read those yourself when you approve the changes.

## Without LaTeX

`--source-only` runs every check that reads the `.tex` and lists the ones that need the PDF as not run. The result reads `PASS (source only)`. Compile the `.tex` anywhere ([Overleaf](https://www.overleaf.com) works), save the PDF next to it, and run the check again with `--no-compile` for the rest.

## Warnings that come from your layout

Some warnings come from how your resume looks, such as a tagline drawn as separate pills that the `no-wrap` check can't read. Once you've checked one on your base resume, list it under `accepted_warnings` in `config.json` with the reason. It then prints as `[ACCEPTED]`, so a new warning stands out.

## The application form

After the resume passes, `check_application.py` reads the posting's application form from the public Greenhouse, Lever or Ashby endpoint. For a LinkedIn link, it looks for the same title on the company's own board. It reports whether the form has a cover letter field, which questions need written answers and which required ones you have to answer by hand. It submits nothing.
