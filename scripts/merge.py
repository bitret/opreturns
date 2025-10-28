# scripts/merge.py
import json

# Load old and new
old = json.load(open("opreturn_data_0_289999.json", "r", encoding="utf-8"))
new = json.load(open("opreturn_data_290000_349999.json", "r", encoding="utf-8"))

# Deduplicate by txid
seen = {item["txid"] for item in old}
merged = old + [item for item in new if item["txid"] not in seen]

# Save combined
json.dump(merged, open("opreturn_data_0_349999.json", "w", encoding="utf-8"), separators=(',', ':'))

print(f"✅ Merged: {len(old)} + {len(new)} → {len(merged)} entries")