#!/usr/bin/env python3
"""
Cold Email Automation Tool
---------------------------
Stores your default cold-email template. For each send, you give it a
recipient email, optional recipient name, optional company name/website,
and an optional job description (JD). Gemini can:
  - adapt the email to the JD's role if it differs from your template's
    default role
  - add a short, grounded line about how you could specifically help that
    company, based on real text fetched from their website

You always see a preview and must confirm before it sends via Gmail API,
with your resume auto-attached.

Setup (one-time):
    1. pip install google-auth google-auth-oauthlib google-api-python-client google-genai requests
    2. Enable Gmail API in Google Cloud Console, download OAuth client
       credentials as `credentials.json` in this folder.
    3. Get a Gemini API key: https://aistudio.google.com/app/apikey
       export GEMINI_API_KEY="your-key-here"
    4. Run: python cold_email.py setup-template
    5. Run: python cold_email.py send

Files created in this folder:
    template.json   - your stored default template
    sent_log.json   - log of every email sent (prevents duplicate sends)
    credentials.json - your Gmail OAuth client (you provide this)
    token.json      - auto-created after first Gmail login

Resume: points directly at RESUME_FILE below (defaults to your Downloads
file) - no need to copy it into this folder anymore.
"""

import os
import sys
import json
import base64
import mimetypes
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
from datetime import datetime

TEMPLATE_FILE = "template.json"
LOG_FILE = "sent_log.json"

# Points straight at your Downloads resume - update this path whenever you
# save a new resume under a different filename.
RESUME_FILE = os.path.expanduser("~/Downloads/Aaditya_Jain_resume.pdf")

SCOPES = ["https://www.googleapis.com/auth/gmail.send"]


# ---------- Storage helpers ----------

def load_json(path, default):
    if os.path.exists(path):
        with open(path, "r") as f:
            return json.load(f)
    return default


def save_json(path, data):
    with open(path, "w") as f:
        json.dump(data, f, indent=2)


# ---------- Template setup ----------

def setup_template():
    print("Paste your default cold email template below.")
    print("Include a line starting with 'SUBJECT:' for the subject line.")
    print("End input with a single line containing only: END")
    print("-" * 50)
    lines = []
    while True:
        line = input()
        if line.strip() == "END":
            break
        lines.append(line)

    subject = ""
    body_lines = []
    for line in lines:
        if line.strip().upper().startswith("SUBJECT:"):
            subject = line.split(":", 1)[1].strip()
        else:
            body_lines.append(line)
    body = "\n".join(body_lines).strip()

    default_role = input(
        "\nWhat role is this template originally written for? "
        "(e.g. 'AI Engineering'): "
    ).strip()

    save_json(TEMPLATE_FILE, {
        "subject": subject,
        "body": body,
        "default_role": default_role,
    })
    print(f"\nSaved template.json (default role: {default_role})")


# ---------- Company research ----------

def fetch_company_text(url):
    """Fetch and lightly clean visible text from a company website."""
    import requests
    from html.parser import HTMLParser

    class TextExtractor(HTMLParser):
        def __init__(self):
            super().__init__()
            self.skip = False
            self.chunks = []

        def handle_starttag(self, tag, attrs):
            if tag in ("script", "style"):
                self.skip = True

        def handle_endtag(self, tag):
            if tag in ("script", "style"):
                self.skip = False

        def handle_data(self, data):
            if not self.skip:
                text = data.strip()
                if text:
                    self.chunks.append(text)

    try:
        resp = requests.get(url, timeout=10, headers={"User-Agent": "Mozilla/5.0"})
        resp.raise_for_status()
    except Exception as e:
        print(f"  Could not fetch {url}: {e}")
        return ""

    extractor = TextExtractor()
    extractor.feed(resp.text)
    full_text = " ".join(extractor.chunks)
    return full_text[:4000]  # keep it short, this just needs flavor not everything


def get_company_context(company_name, company_url):
    """Return a short block of real text about the company, for Gemini to use."""
    if not company_url:
        return ""
    print(f"\nFetching {company_url} to learn about {company_name or 'the company'}...")
    text = fetch_company_text(company_url)
    if not text:
        print("  No usable text found, skipping company personalization.")
        return ""
    print("  Got it.")
    return text


# ---------- Gemini rewrite ----------

def adapt_email_with_gemini(template, jd_text, company_name, company_context):
    from google import genai

    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        print("ERROR: set GEMINI_API_KEY environment variable first.")
        sys.exit(1)
    client = genai.Client(api_key=api_key)

    jd_block = f"""
JOB DESCRIPTION OF THE ROLE I'M APPLYING TO:
{jd_text}
""" if jd_text else ""

    company_block = f"""
REAL INFORMATION ABOUT THE COMPANY ({company_name or "this company"}), SCRAPED FROM THEIR WEBSITE:
{company_context}
""" if company_context else ""

    prompt = f"""You are helping adapt a cold outreach email.

MY DEFAULT COLD EMAIL TEMPLATE (originally written for a "{template['default_role']}" role):
Subject: {template['subject']}

Body:
{template['body']}
---
{jd_block}
{company_block}
---
TASK:
1. If a JD is given and its role focus differs meaningfully from my template's
   default role ("{template['default_role']}"), rewrite the email so the skills,
   project mentions, and framing match what the JD is actually asking for. Keep
   my original voice, tone, structure, and length as close as possible. If no
   JD is given, or the JD role already matches, leave the role-framing unchanged.
2. If real company information is given above, add ONE short sentence (not a
   paragraph) into the body - ideally right before the closing "Thank you for
   your time" line - that shows I've looked into what they do and connects it
   to something concrete from my background. Base this ONLY on what's in the
   scraped company text above. Do not invent facts about the company. If the
   scraped text is too generic/unhelpful to say anything specific, skip this
   and leave the email as-is rather than writing something vague or wrong.
3. Never invent skills, experience, or claims about ME that aren't already in
   my template.

Return ONLY valid JSON, no markdown fences, no preamble, in this exact format:
{{"subject": "...", "body": "...", "was_changed": true or false, "company_line_added": true or false}}
"""

    response = client.models.generate_content(
        model="gemini-2.0-flash",
        contents=prompt,
    )
    text = response.text.strip()
    text = text.replace("```json", "").replace("```", "").strip()
    try:
        result = json.loads(text)
    except json.JSONDecodeError:
        print("WARNING: Could not parse Gemini's response as JSON. Raw output:")
        print(text)
        sys.exit(1)
    return result


# ---------- Gmail send ----------

def get_gmail_service():
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build

    creds = None
    if os.path.exists("token.json"):
        creds = Credentials.from_authorized_user_file("token.json", SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except Exception:
                print("Saved login expired/revoked - re-authorizing in browser...")
                creds = None
        if not creds:
            if not os.path.exists("credentials.json"):
                print("ERROR: credentials.json not found. See setup instructions at top of this file.")
                sys.exit(1)
            flow = InstalledAppFlow.from_client_secrets_file("credentials.json", SCOPES)
            creds = flow.run_local_server(port=0)
        save_json("token.json", json.loads(creds.to_json()))
    return build("gmail", "v1", credentials=creds)


def send_email(to_email, subject, body, attachment_path=None):
    service = get_gmail_service()

    if attachment_path and os.path.exists(attachment_path):
        message = MIMEMultipart()
        message["to"] = to_email
        message["subject"] = subject
        message.attach(MIMEText(body))

        ctype, encoding = mimetypes.guess_type(attachment_path)
        if ctype is None or encoding is not None:
            ctype = "application/octet-stream"
        maintype, subtype = ctype.split("/", 1)

        with open(attachment_path, "rb") as f:
            part = MIMEBase(maintype, subtype)
            part.set_payload(f.read())
        encoders.encode_base64(part)
        filename = os.path.basename(attachment_path)
        part.add_header("Content-Disposition", f"attachment; filename={filename}")
        message.attach(part)
    else:
        message = MIMEText(body)
        message["to"] = to_email
        message["subject"] = subject

    raw = base64.urlsafe_b64encode(message.as_bytes()).decode()
    service.users().messages().send(userId="me", body={"raw": raw}).execute()


# ---------- Main send flow ----------

def send_flow():
    template = load_json(TEMPLATE_FILE, None)
    if not template:
        print("No template found. Run: python cold_email.py setup-template")
        sys.exit(1)

    to_email = input("Recipient email: ").strip()
    recipient_name = input(
        "Recipient's name (e.g. 'Shivani Yadav'), or leave blank to keep the placeholder: "
    ).strip()
    company_name = input(
        "Company name (optional, for personalization): "
    ).strip()
    company_url = input(
        "Company website URL (optional, e.g. https://company.com): "
    ).strip()

    print("Paste the job description (optional). Leave blank + Enter to skip.")
    print("If pasting multi-line, end with a single line: END")
    first_line = input()
    if first_line.strip() == "":
        jd_text = ""
    else:
        jd_lines = [first_line]
        if first_line.strip() != "END":
            while True:
                line = input()
                if line.strip() == "END":
                    break
                jd_lines.append(line)
        jd_text = "\n".join(jd_lines).strip()

    company_context = get_company_context(company_name, company_url)

    if jd_text or company_context:
        print("\nAdapting email with Gemini...")
        result = adapt_email_with_gemini(template, jd_text, company_name, company_context)
        subject, body = result["subject"], result["body"]
        if result.get("was_changed"):
            print("-> Email was adapted to match this JD.")
        if result.get("company_line_added"):
            print("-> Added a line referencing the company's real info.")
        if not result.get("was_changed") and not result.get("company_line_added"):
            print("-> Template used as-is (nothing specific enough to add).")
    else:
        subject, body = template["subject"], template["body"]

    if recipient_name:
        for placeholder in ["[Name of the hr, founder]", "[Name]", "{name}"]:
            subject = subject.replace(placeholder, recipient_name)
            body = body.replace(placeholder, recipient_name)

    has_resume = os.path.exists(RESUME_FILE)

    print("\n" + "=" * 60)
    print(f"TO: {to_email}")
    print(f"SUBJECT: {subject}")
    print("-" * 60)
    print(body)
    print("=" * 60)
    print(f"ATTACHMENT: {RESUME_FILE} ({'found' if has_resume else 'NOT FOUND — will send without it'})")

    log = load_json(LOG_FILE, [])
    already_sent = any(e["to"] == to_email for e in log)
    if already_sent:
        print(f"\nNOTE: You've already emailed {to_email} before (see sent_log.json).")

    confirm = input("\nSend this email? (y/n): ").strip().lower()
    if confirm != "y":
        print("Cancelled. Nothing sent.")
        return

    send_email(to_email, subject, body, attachment_path=RESUME_FILE if has_resume else None)
    log.append({
        "to": to_email,
        "company": company_name,
        "subject": subject,
        "jd_provided": bool(jd_text),
        "resume_attached": has_resume,
        "timestamp": datetime.now().isoformat(),
    })
    save_json(LOG_FILE, log)
    print(f"\nSent to {to_email} and logged.")


# ---------- Entry point ----------

def main():
    if len(sys.argv) < 2:
        print("Usage:")
        print("  python cold_email.py setup-template   # one-time: save your template")
        print("  python cold_email.py send             # send an email")
        print("  python cold_email.py log              # view sent history")
        sys.exit(0)

    cmd = sys.argv[1]
    if cmd == "setup-template":
        setup_template()
    elif cmd == "send":
        send_flow()
    elif cmd == "log":
        log = load_json(LOG_FILE, [])
        if not log:
            print("No emails sent yet.")
        for entry in log:
            company = f" @ {entry['company']}" if entry.get("company") else ""
            print(f"{entry['timestamp']}  ->  {entry['to']}{company}  ({entry['subject']})")
    else:
        print(f"Unknown command: {cmd}")


if __name__ == "__main__":
    main()
