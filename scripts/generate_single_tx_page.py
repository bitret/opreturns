#!/usr/bin/env python
# scripts/generate_single_tx_page.py

import os
import gzip
import json
import re
from datetime import datetime, timezone

# === CONFIG ===
TARGET_TXID = "2f476c661587b3b1625287a215858e95c12bc7e3d7b3c7ae4f20e9be98f9a49e"
DATA_FILE = "data/opreturn_data.json.gz"
TEMPLATE_FILE = "templates/page_template.html"
OUTPUT_PARTIAL = "templates/partials/opreturn_output.html"
SCRIPT_FILE = "templates/page_script.js"
OUTPUT_DIR = "public/tx"

# Create output directory
os.makedirs(OUTPUT_DIR, exist_ok=True)

# === READ TEMPLATES ===
print("Reading templates...")

try:
    with open(TEMPLATE_FILE, "r", encoding="utf-8") as f:
        template = f.read()
except Exception as e:
    print(f"❌ Failed to read template: {e}")
    exit(1)

try:
    with open(OUTPUT_PARTIAL, "r", encoding="utf-8") as f:
        output_partial = f.read()
except Exception as e:
    print(f"❌ Failed to read output partial: {e}")
    exit(1)

try:
    with open(SCRIPT_FILE, "r", encoding="utf-8") as f:
        client_script = f.read()
except Exception as e:
    print(f"❌ Failed to read client script: {e}")
    exit(1)

# === READ PARTIALS ===
def read_partial(name):
    with open(f"templates/partials/{name}.html", "r", encoding="utf-8") as f:
        return f.read()

try:
    header_content = read_partial("header")
    footer_content = read_partial("footer")
except Exception as e:
    print(f"❌ Failed to read partial: {e}")
    exit(1)

# === DYNAMIC TIMESTAMP ===
build_time = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
footer_content = footer_content.replace(
    '<span id="update-time">unknown</span>',
    f'<span id="update-time">{build_time}</span>'
)

# === READ DATA AND GROUP BY TXID ===
print(f"Searching for txid: {TARGET_TXID}")
entries = []

try:
    with gzip.open(DATA_FILE, "rt", encoding="utf-8") as f:
        data = json.load(f)
except Exception as e:
    print(f"❌ Failed to read data file: {e}")
    exit(1)

for item in data:
    if item["txid"] == TARGET_TXID:
        entries.append(item)

if not entries:
    print(f"❌ TXID {TARGET_TXID} not found in data.")
    exit(1)

# Sort by vout.n
entries.sort(key=lambda x: x["vout"]["n"])
print(f"✅ Found {len(entries)} OP_RETURN outputs.")

# === SEO METADATA (Move txid here — before outputs_html) ===
txid = entries[0]["txid"]  # ✅ Define txid EARLY
txid_short = txid[:10]
block_height = entries[0]["block_height"]
output_count = len(entries)
plural = "s" if output_count != 1 else ""

# === HELPERS ===

def truncate_hex(hex_str, length=57, show_end=6):
    """
    Truncate hex to max length, showing start + end.
    Example: "a3f4b2...f1a2"
    """
    if len(hex_str) <= length:
        return hex_str

    # Total visible chars: start_part + "..." + end_part
    ellipsis = "…"
    start_len = (length - len(ellipsis)) // 2 + (length - len(ellipsis)) % 2
    end_len = (length - len(ellipsis)) // 2

    start_part = hex_str[:start_len]
    end_part = hex_str[-end_len:] if end_len > 0 else ""

    return f"{start_part}{ellipsis}{end_part}"

def make_links(text):
    """
    Find URLs in text and wrap them with <a> tags.
    Opens in new tab, secure.
    """
    if not text:
        return text

    # Regex to match URLs
    url_pattern = re.compile(
        r'''
        (?i)
        (?:
            https?://
            |www[0-9]?[.]
            |[a-z0-9]([-a-z0-9]*[a-z0-9])?[.][a-z]+
        )
        [^\s<>"{}|\\^`$$$$]*
        ''',
        re.VERBOSE
    )

    def wrap_url(match):
        url = match.group(0)
        href = url
        if not url.startswith(('http://', 'https://')):
            href = 'https://' + url  # default to https
        return f'<a href="{href}" target="_blank" rel="noopener noreferrer" class="message-link">{url}</a>'

    return url_pattern.sub(wrap_url, text)

def render_utf8_display(utf8):
    if not utf8 or not utf8.strip():
        return '<span class="no-text">(no text)</span>'
    
    # Escape HTML
    escaped = utf8.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    
    # Make URLs clickable
    linked = make_links(escaped)
    
    # Wrap in <pre> to preserve formatting
    return f'<pre>{linked}</pre>'

def render_protocol_tag(data_hex):
    if data_hex.startswith("aa21a9ed"):
        return '<span class="tag">BRC-20</span>'
    if "ord" in data_hex.lower():
        return '<span class="tag">Ordinals</span>'
    if "spice" in data_hex.lower():
        return '<span class="tag">SPICE</span>'
    return ""

# === BUILD OUTPUTS HTML ===
outputs_html = ""
for item in entries:
    vout_n = item["vout"]["n"]
    filled = (
        output_partial
        .replace("{{VOUT_N}}", str(vout_n))
        .replace("{{FULL_HEX}}", item["data_hex"])
        .replace("{{TRUNCATED_HEX}}", truncate_hex(item["data_hex"]))
        .replace("{{DATA_UTF8_DISPLAY}}", render_utf8_display(item.get("data_utf8", "")))
        .replace("{{SIZE}}", str(item["size"]))
        .replace("{{PROTOCOL_TAG}}", render_protocol_tag(item["data_hex"]))
        .replace("{{TXID}}", txid)  # ✅ Now txid is defined
    )
    outputs_html += filled

# === SEO METADATA ===
txid = entries[0]["txid"]
txid_short = txid[:13] + "..."  # 13 chars + "..." = 16 total
block_height = entries[0]["block_height"]
output_count = len(entries)
plural = "s" if output_count != 1 else ""

# Extract first UTF-8 message
first_message = ""
for item in entries:
    utf8 = item.get("data_utf8", "").strip()
    if utf8:
        first_message = utf8
        break

# --- TITLE: "Start of message…" OP_RETURN in abcdef... (≤60 chars) ---
if first_message:
    clean_msg = first_message.strip()
    # Truncate for title (max 28 chars visible)
    if len(clean_msg) > 28:
        start_for_title = clean_msg[:25].strip() + "…"
    else:
        start_for_title = clean_msg
    quoted_start = f"“{start_for_title}”"
else:
    quoted_start = "“data”"

title = f"{quoted_start} OP_RETURN in {txid_short}"

# Final safeguard
if len(title) > 60:
    max_msg_len = 60 - len(" OP_RETURN in ") - len(txid_short) - 2
    if max_msg_len < 10:
        title = f"OP_RETURN in {txid_short}"
    else:
        short_msg = clean_msg[:max_msg_len]
        if len(short_msg) > max_msg_len - 3:
            short_msg = short_msg[:max_msg_len-3] + "…"
        title = f"“{short_msg}” OP_RETURN in {txid_short}"

# --- DESCRIPTION: Full message + block + CTA ---
if first_message:
    clean_msg = first_message.replace("\n", " ").replace("\r", " ").strip()
    # Try full message + block + CTA
    cta = " Read and share full OP_RETURN."
    draft = f"{clean_msg} — Block {block_height}.{cta}"
    
    if len(draft) <= 160:
        description = draft
    else:
        # Truncate message to fit
        max_len = 160 - len(f" — Block {block_height}.{cta}") - 3
        if max_len < 20:
            description = f"OP_RETURN message in block {block_height}.{cta}"
        else:
            truncated = clean_msg[:max_len].rstrip()
            if len(truncated) > max_len - 3:
                truncated = truncated[:max_len-3].rstrip() + "…"
            description = f"{truncated} — Block {block_height}.{cta}"
else:
    description = f"Bitcoin OP_RETURN message in block {block_height}. Read and share full OP_RETURN."

# Final trim
description = description[:160]

# OG Description
og_description = description
page_url = f"https://opreturns.org/tx/{txid}"

# === FILL HEAD ===
head = (
    read_partial("head")
    .replace("{{TITLE}}", title)
    .replace("{{DESCRIPTION}}", description)
    .replace("{{OG_TITLE}}", title)
    .replace("{{OG_DESCRIPTION}}", og_description)
    .replace("{{OG_IMAGE}}", "https://opreturns.org/preview.png")
    .replace("{{PAGE_URL}}", page_url)
    .replace("{{OG_TYPE}}", "article")
)

# === FILL MAIN TEMPLATE ===
page = (
    template
    .replace("{{HEAD}}", head)
    .replace("{{HEADER}}", header_content)
    .replace("{{FOOTER}}", footer_content)
    .replace("{{TXID}}", txid)
    .replace("{{TXID_SHORT}}", txid_short)
    .replace("{{BLOCK_HEIGHT}}", str(block_height))
    .replace("{{OUTPUT_COUNT}}", str(output_count))
    .replace("{{PLURAL}}", plural)
    .replace("{{OUTPUTS}}", outputs_html)
)

# === INJECT CLIENT SCRIPT ===
script_tag = f"<script>\n{client_script}\n</script>"
page = page.replace("</body>", f"{script_tag}</body>")

# === WRITE PAGE ===
output_file = os.path.join(OUTPUT_DIR, f"{txid}.html")
print(f"Writing to {output_file}...")
try:
    with open(output_file, "w", encoding="utf-8") as f:
        f.write(page)
    print(f"✅ Wrote {len(page)} characters to {output_file}")
except Exception as e:
    print(f"❌ Failed to write file: {e}")
    exit(1)

print(f"\n🎉 Success! Generated:\nfile://{os.path.abspath(output_file)}")
print("\n👉 Test deep links like:")
print(f"http://127.0.0.1:5500/tx/{txid}#vout=1")
print(f"http://127.0.0.1:5500/tx/{txid}#vout=2")