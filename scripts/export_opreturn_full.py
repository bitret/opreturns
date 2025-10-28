import json
import time
import requests
import signal
import sys

# Disable SSL warnings
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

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

# Output file
OUTPUT_FILE = "opreturn_data.json"

# CONFIGURE YOUR BLOCKS HERE
BLOCKS = [693879] # BLOCKS = list(range(920600, 920650))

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

print(f"Scanning {len(BLOCKS)} blocks for OP_RETURN data...")

# Timing
start_time = time.time()
last_log_time = start_time
blocks_processed = 0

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
                            data_utf8 = bytes.fromhex(data_hex).decode("utf-8", errors="replace")
                            data_utf8 = data_utf8.strip() or None
                        except:
                            data_utf8 = None

                        size = len(data_hex) // 2 if data_hex else 0

                        # ✅ Include full vout (you can use this on txid page)
                        opreturns.append({
                            "txid": txid,
                            "block_height": height,
                            "block_time": block["time"],
                            "data_hex": data_hex,
                            "data_utf8": data_utf8,
                            "size": size,
                            "vout": vout  # ✅ Full vout data (includes value, scriptPubKey, etc.)
                        })

    except Exception as e:
        print(f"Error at block {height}: {e}")
        continue

    # Increment counter
    blocks_processed += 1

    # Log every 25 blocks processed in the list
    if blocks_processed % 25 == 0:
        current_time = time.time()
        batch_time = current_time - last_log_time
        avg_time = batch_time / 25
        print(f"Processed {blocks_processed} blocks... Previous batch in {batch_time:.1f}s ({avg_time:.2f}s/block)")
        last_log_time = current_time

    # Save every 1000 blocks processed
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
    print(f"\n✅ Success! Found {len(opreturns)} OP_RETURN entries in {total_time/3600:.1f} hours.")
    print(f"📄 Saved to '{OUTPUT_FILE}' (compact format)")
except Exception as e:
    print(f"❌ Failed to save file: {e}")
    exit(1)