# Cold Email Automation Tool

A CLI tool that stores your default cold-email template, researches the
company you're emailing, adapts the email to a job description (JD) and
to that company when useful, shows you a preview, and sends it via your
Gmail account — only after you confirm.

## How it works

1. **One-time:** save your default cold email template.
2. **Each send:** give the tool a recipient email, optionally their name,
   optionally the company's name + website, and optionally a JD.
3. If a company website is given, the tool fetches real text from it and
   gives it to Gemini so it can add ONE grounded sentence connecting your
   background to what that company actually does — never invented, only
   based on what it actually found on their site. If nothing useful is
   found, it skips this rather than writing something vague.
4. If the JD's role differs from your template's default role, Gemini
   rewrites the email to fit (e.g. Full Stack → AI Engineering, or vice
   versa) while keeping your voice and structure.
5. If you entered a name, it replaces the name placeholder in the subject
   and body (e.g. `[Name of the hr, founder]` → `Shivani Yadav`).
6. You see the exact subject + body before anything goes out.
7. On confirm, it sends via Gmail API (with your resume attached) and
   logs it (so you can see who you've already emailed).

## Setup

### 1. Install dependencies
```bash
pip install google-auth google-auth-oauthlib google-api-python-client google-genai requests
```

If you see an `externally-managed-environment` error, create a virtual
environment first:
```bash
python3 -m venv venv
source venv/bin/activate      # run this every time you open a new terminal
pip install google-auth google-auth-oauthlib google-api-python-client google-genai requests
```

### 2. Gmail API credentials
1. Go to [Google Cloud Console](https://console.cloud.google.com/) → create a project.
2. Enable the **Gmail API**.
3. Go to "Credentials" → "Create Credentials" → "OAuth client ID" → choose **Desktop app**.
4. Download the JSON file, rename it to `credentials.json`, put it in this folder.
5. First time you run `send`, a browser window will open asking you to log in and
   authorize — this creates `token.json` automatically after that.
6. **Important:** while your OAuth consent screen's "Publishing status" is
   "Testing", tokens expire after 7 days and you'll need to re-authorize
   (see Troubleshooting below). To avoid this, go to "OAuth consent screen" /
   "Google Auth Platform" → click **Publish App** → Confirm. You don't need
   Google's full verification for personal single-user use; you may still see
   an "unverified app" warning on login, which is safe to click through
   ("Advanced" → "Go to [app] (unsafe)") since it's your own app.

### 3. Gemini API key
1. Get a free key at [Google AI Studio](https://aistudio.google.com/app/apikey).
2. Set it as an environment variable:
   ```bash
   export GEMINI_API_KEY="your-key-here"
   ```
   Add this line to your `~/.bashrc` (or `~/.zshrc`) so it's always available.

### 4. One-word shortcut (optional but recommended)
Run once:
```bash
bash add_shortcut.sh
source ~/.bashrc
```
From then on, from anywhere in your terminal, just type:
```bash
coldmail       # same as: cd, activate venv, python3 cold_email.py send
coldmail-log   # same as: cd, activate venv, python3 cold_email.py log
```
No more manually `cd`-ing or activating the venv every time.

## Resume

`RESUME_FILE` at the top of `cold_email.py` points directly at:
```
~/Downloads/Aaditya_Jain_resume.pdf
```
So you don't need to copy your resume into this folder anymore — just keep
your latest resume saved at that exact path/filename in Downloads. If you
save a new resume under a different filename, either rename it to match,
or update the `RESUME_FILE` path in `cold_email.py`.

If the file isn't found at that path, the tool still sends the email
(without an attachment) and tells you so in the preview before you confirm.

## Usage

```bash
python cold_email.py setup-template   # one-time: save your template
python cold_email.py send             # send an email (or just: coldmail)
python cold_email.py log              # view sent history (or: coldmail-log)
```

`send` will prompt for, in order:
1. Recipient email (required)
2. Recipient's name (optional — replaces the name placeholder in your
   template if provided)
3. Company name (optional — just used for logging/labeling)
4. Company website URL (optional — if given, the tool fetches real text
   from it to ground a personalized line)
5. Job description (optional — paste it to let Gemini adapt the email to
   that specific role)

### When saving your template
Paste it with a `SUBJECT:` line first, e.g.:
```
SUBJECT: Internship opportunity — [Your Role] student
Hi [Name of the hr, founder],

I'm [Your Name], a [your background] with experience in [your stack]...
...
END
```
Then it'll ask what role this template was originally written for
(e.g. `AI Engineering`) — this is what Gemini compares every JD against.

## Company personalization — how it actually works

When you give a company website URL, the tool fetches the page's raw
visible text (first ~4000 characters, scripts/styles stripped) and hands
it to Gemini alongside your template. Gemini is explicitly instructed to:
- only add ONE short sentence, not a paragraph
- base it only on what it actually read from the site
- never invent anything about the company
- skip adding anything if the scraped text isn't specific enough to say
  something real

This means: a company with a thin/generic homepage may get no added line
at all — that's intentional, a weak forced mention is worse than none.

Limitations to know about:
- Only fetches one page (whatever URL you give — usually their homepage
  or an About page works best, not just their root domain if it's mostly
  a landing splash).
- Sites that require JavaScript to render content (many modern SPAs) may
  return little to no usable text — the fetch is a plain HTTP request,
  not a real browser.
- No image/PDF parsing — text only.

`sent_log.json` now also records the company name per entry.

## Troubleshooting

**`RefreshError: invalid_grant` / "Token has been expired or revoked"**
Your saved login (`token.json`) has gone stale — common while your app's
OAuth consent screen is still in "Testing" mode (7-day token expiry). Fix:
```bash
rm token.json
python3 cold_email.py send   # or: coldmail
```
This re-triggers the browser login flow and creates a fresh token. To stop
this from recurring, publish your app (see Setup step 2.6 above).

**`ModuleNotFoundError: No module named 'google.auth'`**
Your virtual environment isn't active. Run `source venv/bin/activate`
(you should see `(venv)` appear in your terminal prompt) before running
any `cold_email.py` command — or just use the `coldmail` shortcut which
handles this for you.

**`externally-managed-environment` error on `pip install`**
Use a virtual environment instead of installing system-wide — see Setup
step 1 above.

**Company line never gets added**
The site's text was probably too generic or JS-rendered content didn't
come through in the fetch — check what `get_company_context()` printed
when it ran. This is intentional fail-safe behavior, not a bug.

## Notes / things to adjust
- `sent_log.json` just warns you about duplicate sends — it doesn't block them.
- Gmail's sending limit is ~500/day for regular accounts — fine for this volume.
- Name placeholders recognized for replacement: `[Name of the hr, founder]`,
  `[Name]`, `{name}`.
- Want deeper company research (multiple pages, LinkedIn, news)? That
  would need a proper search API key (e.g. SerpAPI) rather than a single
  page fetch — ask if you want that added.
