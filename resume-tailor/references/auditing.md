# Auditing an existing variant

For "does this match the posting," run SKILL.md's workflow steps 1, 3, 4, and 5, then:

```bash
python3 <skill>/scripts/check_variant.py <folder>/<variant_filename> --no-compile \
  --base <base_resume> --keywords <folder>/keywords.txt
```

`--no-compile` reads the PDF already in the folder. If the script warns
that the PDF is older than the `.tex`, the results describe the old version.
Rerun without `--no-compile` (which rewrites that folder's PDF) only if
the user agrees. A variant built before a base change fails checks the base
has since fixed; report those as dated rather than as new drift. A `facts` FAIL
(an employer, title or date that differs from today's base) may be dated too, but
always name it: one of the two resumes is wrong. Also dated is a
missing `% Thread:` comment on a variant built before the gate asked for one. Re-run the
step 5 triage on the folder's `# gap:` lines: an older variant may file an
ask or an "or" alternative as a gap. Report the coverage table, any scope
drift, and any gate failures. This is read-only: don't rewrite unless asked.
