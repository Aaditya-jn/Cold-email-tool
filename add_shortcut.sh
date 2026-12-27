#!/bin/bash
# Run this ONCE to add a 'coldmail' shortcut to your terminal.
# Usage: bash add_shortcut.sh

SHORTCUT='
# --- Cold Email Tool shortcut ---
coldmail() {
    (cd ~/Desktop/cold_email_tool && source venv/bin/activate && python3 cold_email.py send)
}
coldmail-log() {
    (cd ~/Desktop/cold_email_tool && source venv/bin/activate && python3 cold_email.py log)
}
# --- end Cold Email Tool shortcut ---
'

if grep -q "Cold Email Tool shortcut" ~/.bashrc 2>/dev/null; then
    echo "Shortcut already exists in ~/.bashrc, skipping."
else
    echo "$SHORTCUT" >> ~/.bashrc
    echo "Added 'coldmail' and 'coldmail-log' commands to ~/.bashrc"
fi

echo "Run: source ~/.bashrc"
echo "Then from ANYWHERE in your terminal, just type: coldmail"
