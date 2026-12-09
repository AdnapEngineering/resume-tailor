# Fetching a posting that won't load

A failed fetch is not always a missing posting. Work through these sanctioned
paths in order—never spoof browser headers or try to bypass a 403 firewall,
`robots.txt` block, login wall, or CAPTCHA / anti-bot challenge:

1. **Greenhouse, Lever, or Ashby postings:** read the posting from the job
   board's documented public API instead of scraping HTML:
   - **Greenhouse:** `https://boards-api.greenhouse.io/v1/boards/<board_token>/jobs/<job_id>`
   - **Lever:** `https://api.lever.co/v0/postings/<company>/<job_id>`
   - **Ashby:** `https://api.ashbyhq.com/posting-api/job-board/<company>`
   *(In a network-disabled command sandbox such as `agy` or `codex`, prefer your
   agent's built-in web-search / web-fetch tool first, or request network
   permission for the single API read if needed.)*
2. **Login wall, anti-bot gate, or truncated aggregator listing** (e.g. LinkedIn
   returning a sign-in page, Cloudflare challenge, or HTTP 403): stop trying to
   fetch that URL directly. Never attempt to bypass or solve the gate. Move to
   step 3.
3. **Search for the employer's own careers posting** by company and title using
   your agent's built-in web search tool. The employer's own board (often
   Greenhouse, Lever, or Ashby) is the better source anyway: aggregators drop
   the level, the team paragraph, and the full required/preferred split. Note
   any material difference between the two versions to the user rather than
   silently picking one.
4. **Ask the user for the text** once steps 1 to 3 can't retrieve the posting,
   or immediately on a real 404 / "no longer accepting applications" page.

A fetch whose content doesn't match the expected company and title (a listing
page, a sign-in prompt, or a different req) is a failed fetch, not posting text.
