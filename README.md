# Cold Email Automation Tool

A CLI tool that stores your default cold-email template, adapts it to a
job description (JD) when needed using Gemini, shows you a preview, and
sends it via your Gmail account — only after you confirm.

## How it works

1. **One-time:** save your default cold email template.
2. **Each send:** give the tool a recipient email, optionally their name,
   and paste the JD (optional).
3. If the JD's role differs from your template's default role, Gemini
   rewrites the email to fit (e.g. Full Stack → AI Engineering, or vice
   versa) while keeping your voice and structure. If it already matches,
   nothing changes.
4. If you entered a name, it replaces the name placeholder in the subject
   and body (e.g. `[Name of the hr, founder]` → `Shivani Yadav`).
5. You see the exact subject + body before anything goes out.
6. On confirm, it sends via Gmail API (with your resume attached, if
   present) and logs it (so you can see who you've already emailed).

## Setup

### 1. Install dependencies
```bash
pip install google-auth google-auth-oauthlib google-api-python-client google-genai
```

If you see an `externally-managed-environment` error, create a virtual
environment first:
```bash
python3 -m venv venv
source venv/bin/activate      # run this every time you open a new terminal
pip install google-auth google-auth-oauthlib google-api-python-client google-genai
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
   (Add this line to your `~/.bashrc` or `~/.zshrc` so you don't have to redo it every session.)

## Usage

```bash
# One-time: save your cold email template
python cold_email.py setup-template

# For every outreach:
python cold_email.py send

# See everyone you've emailed so far:
python cold_email.py log
```

`send` will prompt for:
- Recipient email (required)
- Recipient's name (optional — replaces the name placeholder in your
  template if provided; leave blank to keep the placeholder as-is)
- Job description (optional — paste it to let Gemini adapt the email to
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

## Resume attachment

Put your resume PDF in this folder, named exactly `resume.pdf`. It is
attached automatically to every email you send — no setup needed. If
`resume.pdf` isn't found, the tool still sends the email (just without
an attachment) and tells you so in the preview before you confirm.

`resume.pdf`, `credentials.json`, `token.json`, `template.json`, and
`sent_log.json` are all gitignored — they're personal to whoever runs
this, so each user provides their own.

## Troubleshooting

**`RefreshError: invalid_grant` / "Token has been expired or revoked"**
Your saved login (`token.json`) has gone stale — common while your app's
OAuth consent screen is still in "Testing" mode (7-day token expiry). Fix:
```bash
rm token.json
python3 cold_email.py send
```
This re-triggers the browser login flow and creates a fresh token. To stop
this from recurring, publish your app (see Setup step 2.6 above).

**`ModuleNotFoundError: No module named 'google.auth'`**
Your virtual environment isn't active. Run `source venv/bin/activate`
(you should see `(venv)` appear in your terminal prompt) before running
any `cold_email.py` command.

**`externally-managed-environment` error on `pip install`**
Use a virtual environment instead of installing system-wide — see Setup
step 1 above.

## Notes / things to adjust
- The Gemini prompt is written to **never invent new skills/claims** —
  it only reframes what's already in your template. Edit the prompt in
  `adapt_email_with_gemini()` if you want it to be more/less aggressive.
- `sent_log.json` just warns you about duplicate sends — it doesn't block them.
- This sends from your own Gmail, so it's subject to Gmail's sending limits
  (500/day for regular accounts). Fine for cold outreach volumes.
- Name placeholders recognized for replacement: `[Name of the hr, founder]`,
  `[Name]`, `{name}`. Use one of these in your template if you want
  per-recipient personalization.
