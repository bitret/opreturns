#!/usr/bin/env python
# scripts/generate_index.py

import os
from datetime import datetime, timezone

# === PATHS ===
PARTIALS_DIR = "templates/partials"
BODY_FILE = "templates/index_body.html"
SCRIPT_FILE = "templates/index_script.js"
OUTPUT_DIR = "public"
OUTPUT_FILE = os.path.join(OUTPUT_DIR, "index.html")

# Create output directory
os.makedirs(OUTPUT_DIR, exist_ok=True)

# === READ FILES ===
def read(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()

print("Reading templates...")

try:
    head_content = read(os.path.join(PARTIALS_DIR, "head.html"))
    header_content = read(os.path.join(PARTIALS_DIR, "header.html"))
    footer_content = read(os.path.join(PARTIALS_DIR, "footer.html"))
    body_content = read(BODY_FILE)
    script_content = read(SCRIPT_FILE)
except FileNotFoundError as e:
    print(f"❌ Missing file: {e}")
    exit(1)

# === DYNAMIC DATA ===
build_time = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
print(f"Build time: {build_time}")

# Inject timestamp into footer
footer_content = footer_content.replace(
    '<span id="update-time">unknown</span>',
    f'<span id="update-time">{build_time}</span>'
)

# === REPLACE PLACEHOLDERS IN HEAD ===
head_content = head_content.replace("{{TITLE}}", "OPReturns.org — Search Bitcoin OP_RETURN Data")
head_content = head_content.replace("{{DESCRIPTION}}", "Search OP_RETURN data on Bitcoin. Powered by a full node.")
head_content = head_content.replace("{{OG_TITLE}}", "OPReturns.org — Search Bitcoin OP_RETURN Data")
head_content = head_content.replace("{{OG_DESCRIPTION}}", "Explore, search, and discover public data on Bitcoin. BRC-20, messages, art, and more.")
head_content = head_content.replace("{{OG_IMAGE}}", "https://opreturns.org/preview.png")
head_content = head_content.replace("{{PAGE_URL}}", "https://opreturns.org")
head_content = head_content.replace("{{OG_TYPE}}", "website")

# === ASSEMBLE FINAL HTML ===
html = f"""<!DOCTYPE html>
<html lang="en">
{head_content}
<body>
  {header_content}
  {body_content}
  {footer_content}
</body>
<!-- Dependencies -->
<script src="https://cdn.jsdelivr.net/npm/fflate@0.8.2"></script>
<!-- Home Script -->
<script>
{script_content}
</script>
</html>"""

# === WRITE TO PUBLIC ===
print(f"Writing {OUTPUT_FILE}...")
with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
    f.write(html)

print("✅ index.html generated successfully")