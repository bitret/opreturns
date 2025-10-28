import json
import time
import requests
import signal
import sys
import re  # For pattern matching

# Disable SSL warnings
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Helper: Detect control characters (invisible, non-printable)
def has_control_chars(text):
    """
    Returns True if text contains any control characters.
    Allows only \t, \n, \r.
    """
    for c in text:
        if c in '\t\n\r':  # Allow basic whitespace
            continue
        if ord(c) < 32:           # ASCII 0–31 (control chars)
            return True
        if ord(c) == 127:         # DEL
            return True
        if 128 <= ord(c) < 160:  # Unicode C1 controls (e.g. NBSP, SHY)
            return True
    return False

# Import config
try:
    from config import RPC_USER, RPC_PASSWORD, RPC_URL
except ImportError:
    print("❌ Error: config.py not found. Create it with RPC credentials.")
    exit(1)

# Headers for JSON-RPC
headers = {
    "content-type": "text/plain",
}

# Session
session = requests.Session()
session.verify = False
session.auth = (RPC_USER, RPC_PASSWORD)

# CONFIGURE YOUR BLOCKS HERE
BLOCKS = list(range(290000 , 350000))  # Example: 100 blocks

# Automatically generate output filename from block range
if BLOCKS:
    start_block = min(BLOCKS)
    end_block = max(BLOCKS)
    OUTPUT_FILE = f"opreturn_data_{start_block}_{end_block}.json"
else:
    OUTPUT_FILE = "opreturn_data.json"

# Track collected data
opreturns = []

# SIGNAL HANDLER: Save on Ctrl+C
def signal_handler(sig, frame):
    print(f"\n🛑 Ctrl+C detected. Saving {len(opreturns)} entries to {OUTPUT_FILE}...")
    try:
        with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
            json.dump(opreturns, f, separators=(',', ':'), ensure_ascii=False)
        print(f"✅ Saved {len(opreturns)} entries.")
    except Exception as e:
        print(f"❌ Save failed: {e}")
    print("👋 Exiting safely.")
    sys.exit(0)

signal.signal(signal.SIGINT, signal_handler)

def rpc_call(method, params=None):
    payload = {
        "jsonrpc": "1.0",
        "id": "1",
        "method": method,
        "params": params or []
    }
    try:
        response = session.post(RPC_URL, headers=headers, json=payload)
        return response.json()
    except Exception as e:
        print(f"RPC request failed: {e}")
        return None

print(f"Scanning {len(BLOCKS)} blocks for human-readable OP_RETURNs...")

# Timing
start_time = time.time()
last_log_time = start_time
blocks_processed = 0

# 🔍 Curation: Define patterns to reject
def is_machine_text(text):
    # Ignore case
    t = text.upper()

    # List of known machine prefixes
    machine_prefixes = [
        "BRC20", "OUT:", "NID:", "=:E:", "TRX:", "0X", "PFP:", "METAPROTOCOL",
        "RGB:", "OMNI:", "TETHER:", "STAMP:", "HASH:", "SIG:", "PK:", "ADDR:"
    ]
    if any(t.startswith(prefix) for prefix in machine_prefixes):
        return True

    # Reject hex-looking strings (long sequences of hex chars)
    if re.match(r"^[0-9A-F]{32,}$", text.replace(" ", ""), re.IGNORECASE):
        return True

    # Reject base58-like or hash-like patterns
    if re.match(r"^[13][a-km-zA-HJ-NP-Z1-9]{25,}$", text):  # Bitcoin addresses
        return True
    if re.match(r"^[a-fA-F0-9]{64}$", text):  # Hashes (e.g., TXID)
        return True

    # Reject if it looks like encoded data (e.g., "e:0x..." or "sig:...")
    if re.search(r"(e:0x|sig:|pk:|hash:|txid:)", text, re.IGNORECASE):
        return True

    # Base64-like patterns (but not real words)
    if re.match(r"^[A-Za-z0-9+/]{20,}={0,2}$", text):  # Base64-ish
        return True

    # Long alphanumeric strings without spaces
    if re.match(r"^[A-Za-z0-9]{20,}$", text) and len(text) > 20:
        return True

    # Remove if it's just a single long word
    if len(text.split()) == 1 and len(text) > 20:
        return True

    # Block exact or near-exact spam
    if text.strip() == "Bitzlato":
        return True

    # Or if it's just a single digit or letter
    if len(text.strip()) <= 1:
        return True

    # Or if it's just "test", "ok", "1", "0", etc.
    if text.strip().lower() in ["test", "ok", "yes", "no", "true", "false", "start", "begin"]:
        return True

    # Reject HTML/JS-like content
    if "<script" in text.lower() or "javascript" in text.lower() or "alert(" in text:
        return True

    # Reject token spam
    if re.search(r'declare\s+[A-Za-z]+', text, re.IGNORECASE):  # "I declare DogeCoin!"
        return True
    if "ticker:" in text.lower() or "issued:" in text.lower() or "total:" in text.lower():
        return True
    if re.search(r'"name"\s*:|"desc"\s*:', text):  # JSON token metadata
        return True

    # Reject test spam
    if "test" in text.lower() or "testdata" in text.lower():
        return True
    if text.strip().lower() in ["aatest", "testwallet", "aaa", "aaaaaa"]:
        return True

    # Reject broken or truncated
    if text.startswith("0 {") or text.startswith("1 {") or '": "' in text:
        return True
    if len(text) < 3 and text.isalnum():  # "a", "1", "0"
        return True

    # Reject known spam messages
    spam_phrases = {
        "bitzlato",
        "hello from bsv",
        "this is a test",
        "test message",
        "sv test",
        "1",
        "0",
        "ok",
        "start",
        "begin",
        "init",
        "ping",
        "hello",
        "hi",
        "test",
        "testing"
    }

    if text.strip().lower() in spam_phrases:
        return True

    return False

# Process each block
for height in BLOCKS:
    try:
        # Get block hash
        result_hash = rpc_call("getblockhash", [height])
        if not result_hash or "result" not in result_hash:
            print(f"⚠️ Failed to get hash for block {height}")
            continue
        block_hash = result_hash["result"]

        # Get block
        result_block = rpc_call("getblock", [block_hash, 2])
        if not result_block or "result" not in result_block:
            print(f"⚠️ Failed to get block {height}")
            continue
        block = result_block["result"]

        # Process each transaction
        for tx in block["tx"]:
            txid = tx["txid"]
            for vout in tx["vout"]:
                if "scriptPubKey" in vout:
                    script = vout["scriptPubKey"]
                    if "asm" in script and script["asm"].startswith("OP_RETURN"):
                        asm_parts = script["asm"].split(" ")
                        data_hex = asm_parts[1] if len(asm_parts) > 1 else ""

                        try:
                            # Decode strictly — fail on invalid UTF-8
                            data_utf8 = bytes.fromhex(data_hex).decode("utf-8")
                            data_utf8 = data_utf8.strip()
                        except (ValueError, UnicodeDecodeError, TypeError):
                            continue  # Skip if not valid UTF-8

                        # Skip if empty
                        if not data_utf8:
                            continue

                        # Reject if it contains replacement char (�)
                        if "\ufffd" in data_utf8:
                            continue

                        # Reject if it contains control characters
                        if has_control_chars(data_utf8):
                            continue

                        # Curation: Skip machine-generated text
                        if is_machine_text(data_utf8):
                            continue

                        # ✅ Passed all filters — keep it
                        size = len(data_hex) // 2 if data_hex else 0
                        opreturns.append({
                            "txid": txid,
                            "block_height": height,
                            "block_time": block["time"],
                            "data_hex": data_hex,
                            "data_utf8": data_utf8,
                            "size": size,
                            "vout": vout
                        })

    except Exception as e:
        print(f"Error at block {height}: {e}")
        continue

    # Increment counter
    blocks_processed += 1

    # Log every 25 blocks
    if blocks_processed % 25 == 0:
        current_time = time.time()
        batch_time = current_time - last_log_time
        avg_time = batch_time / 25
        print(f"Processed {blocks_processed} blocks... Previous batch in {batch_time:.1f}s ({avg_time:.2f}s/block)")
        last_log_time = current_time

    # Save every 1000 blocks
    if blocks_processed % 1000 == 0:
        print(f"💾 Saving progress after {blocks_processed} blocks...")
        try:
            with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
                json.dump(opreturns, f, separators=(',', ':'), ensure_ascii=False)
            print(f"✅ Saved {len(opreturns)} OP_RETURN entries so far")
        except Exception as e:
            print(f"❌ Failed to save: {e}")

# Final save
try:
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(opreturns, f, separators=(',', ':'), ensure_ascii=False)
    total_time = time.time() - start_time
    print(f"\n✅ Success! Found {len(opreturns)} curated human-readable OP_RETURNs in {total_time:.1f}s")
    print(f"📄 Saved to '{OUTPUT_FILE}' (compact format)")
except Exception as e:
    print(f"❌ Failed to save file: {e}")
    exit(1)