# Use it in the Claude app

[← README](../README.md)

You can use the skill in Claude on the web or in the desktop app, with no terminal. Two things differ from running it on your computer. Files don't last between chats, so your profile travels as a zip you keep. And if Claude has no LaTeX there, you build the PDF in Overleaf, which is free.

I haven't tested this route end to end yet. If you try it, please [open an issue](https://github.com/AdnapEngineering/resume-tailor/issues) with what you see.

1. **Get the skill.** Download `resume-tailor.zip` from the [latest release](https://github.com/AdnapEngineering/resume-tailor/releases/latest).
2. **Add it to Claude.** In **Settings → Capabilities**, turn on code execution and file creation. Then open **Plugins** in the sidebar, click **Add → Upload plugin** and choose the zip. If your sidebar says **Customize** instead, go to **Customize → Skills**, click **+**, then **Create skill → Upload a skill**. Custom skills work on every plan, including Free, though on a work plan an owner may have to allow them. The menus change now and then, and [Claude's help page](https://support.claude.com/en/articles/12512180-use-skills-in-claude) has the current steps.
3. **Set up, once.** Start a chat, attach your resume (Word, PDF or text) and say:
   > *"Set up resume-tailor for me."*

   Claude reads your resume, rebuilds it as a LaTeX file, and interviews you one employer at a time about what was yours and how each number was measured. At each step it gives you a file called **`resume-tailor-profile.zip`**: download it and keep the newest one. You can stop partway and pick up in a new chat.
4. **Tailor.** In a new chat, attach `resume-tailor-profile.zip` and paste a job posting link or its text:
   > *"Tailor my resume for this posting: https://..."*

   It proposes each change as before → after sentences and waits for your OK before writing anything. You get the tailored PDF and an updated profile zip back.
5. **If Claude says it can't build the PDF here** (no LaTeX in its sandbox), it gives you a `.tex` file instead. Open [overleaf.com](https://www.overleaf.com) (free account), choose **New Project → Upload Project**, pick the `.tex`, then **Recompile → Download PDF**, and upload that PDF back to the chat. Claude finishes the checks that read the PDF.

**Tip:** in a Claude Project, keep the newest profile zip in the Project's files so it's easy to find for each new chat.

The Gemini app isn't supported yet. Its skills can't reach the internet from scripts, and it likely has no LaTeX.
