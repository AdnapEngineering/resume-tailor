# Resume Tailor

[![tests](https://github.com/AdnapEngineering/resume-tailor/actions/workflows/test.yml/badge.svg)](https://github.com/AdnapEngineering/resume-tailor/actions/workflows/test.yml)

Tailor your resume to a job posting without claiming anything you can't back up. It's an agent skill for Claude Code, Codex and Antigravity: you paste a posting, it proposes changes from a record of what you've really done, and a script checks the finished PDF before you send it.

It works for any career, from nursing and sales to software and teaching. Bring your resume as Word, PDF, Markdown, plain text or LaTeX.

![A base resume next to the version tailored for a fictional posting](examples/before-after.png)

_A real run on a made-up sales posting. The title changed, finance moved first and the bullets were reordered, but every number stayed the same. The posting wanted something the resume couldn't prove, so the skill asked about it instead of writing it in. See the [full example](examples/)._

## The problem

AI resume tailoring tends to go wrong in the same four ways:

- **Bigger claims.** "Contributed to" quietly becomes "led".
- **Keyword stuffing.** The posting's words get pushed into sentences until a person can tell.
- **Lost numbers.** A figure you can defend makes way for a vague phrase that matches the posting.
- **Old wording.** A line you've dropped comes back from an earlier version.

## What it does

- **Keeps an evidence bank.** One private file records each claim you can make, how far it goes and how each number was measured. Nothing goes on the resume unless it's in there.
- **Asks instead of guessing.** Each requirement in the posting is either placed, raised as a question for you or listed as a gap. Gaps never turn into bullets.
- **Waits for your OK.** You see every change as before and after, and nothing is written until you approve it.
- **Checks the result.** A script builds the PDF and fails it if an employer, job title, date or license changed, a number went missing, a skill you've ruled out slipped in, the page count ran over or an applicant tracking system couldn't read the text. It warns you when a verb got stronger than in your original, such as "ran" becoming "led".
- **Reads the application form.** It tells you up front whether the form wants a cover letter or written answers. It never submits anything.

The agent does the writing, but the checks are plain Python with no AI, so they give the same answer every time. [What the checks verify](docs/checks.md) lists them all.

## Get started

You need Python 3.10 or newer. The setup script adds LaTeX and Poppler if they're missing, and asks before each install.

```bash
git clone https://github.com/AdnapEngineering/resume-tailor.git
cd resume-tailor
sh setup.sh        # Windows: powershell -ExecutionPolicy Bypass -File setup.ps1
```

1. **Set up, once.** Open Claude Code (`claude`), Codex (`codex`) or Antigravity (`agy`) in this folder and say:

   > Set up resume-tailor for me. My current resume is at ~/Downloads/resume.pdf.

   It drafts your evidence bank from your resume, makes a LaTeX version and then interviews you, one employer at a time. You can stop partway and pick up later.

2. **Tailor.** Give it a posting, as a link or as text:

   > Tailor my resume for this posting: https://boards.greenhouse.io/...

You can also ask "Does my resume match this posting?" or have it audit a version you've already made.

[Install](docs/install.md) covers installing by hand and using the skill from any folder. No terminal? You can [use it in the Claude app](docs/claude-app.md).

## Your data

Your evidence bank, settings and list of applications live in `~/.config/resume-tailor/`, and your resumes in `~/Documents/resumes/`. Both are outside this repo, so you can update or fork it without committing your career history.

The scripts fetch the job posting and its application form, and send nothing about you. Your agent does send what it reads, including your resume, to its own AI provider, under that provider's terms.

## More detail

- [Worked example](examples/): the posting, the proposal, the finished resume and the check results
- [How to customize](HOW_TO_CUSTOMIZE.md): setting up your profile by hand, and every setting, with examples for different careers
- [Templates](docs/templates.md): four layouts you can start from, or keep your own
- [What the checks verify](docs/checks.md): each check, and what fails or only warns
- [Install](docs/install.md): tools for each system, updating and moving to another computer
- [Use it in the Claude app](docs/claude-app.md): the steps with no terminal
- [Development](docs/development.md): tests, releases and where things are

## License

[MIT](LICENSE)
