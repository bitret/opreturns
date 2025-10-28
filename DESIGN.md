# 🏗 DESIGN.md  
## Technical Architecture of opreturns.org

This document captures the **design decisions**, **patterns**, and **conventions** used in the project.

It ensures consistency as the system grows.

---

## 🔗 1. URL Structure

### ✅ Base: `/tx/{txid}`
- **Purpose**: Permanent, canonical URL for any transaction with an `OP_RETURN`
- **Example**: `/tx/a1b2c3d4e5f67890`
- **Why**:
  - `txid` is globally unique and immutable
  - Matches Bitcoin explorer standards (mempool, blockstream)
  - Enables trustless linking

### ✅ Deep Link: `/tx/{txid}#vout={n}`
- **Purpose**: Link to a specific `OP_RETURN` output within a transaction
- **Example**: `/tx/a1b2c3d4e5f67890#vout=1`
- **Why**:
  - Some transactions have multiple `OP_RETURN`s
  - `vout` index (output position) is stable and on-chain
  - Allows linking to a specific message without new URLs

> ⚠️ No `/opreturn/hello-world` slugs (yet) — they require indexing and mapping.  
> Keep it simple. Build on truth first.

---

## 🧱 2. Data Model

Each `OP_RETURN` is stored with:

| Field | Type | Purpose |
|------|------|--------|
| `txid` | string | Transaction ID (unique) |
| `block_height` | int | Block it was confirmed in |
| `block_time` | int | Unix timestamp |
| `data_hex` | string | Raw hex of the `OP_RETURN` push |
| `data_utf8` | string or null | Decoded UTF-8, if valid |
| `size` | int | Size in bytes |
| `vout` | int | Output index (added in page gen) |

> ✅ Note: `vout` is not saved in `opreturn_data.json` but **added during page generation** when rendering multiple outputs.

---

## 🖼 3. Page Generation

### Process
1. Load `opreturn_data.json.gz`
2. Group by `txid` (some txs have multiple `OP_RETURN`s)
3. For each `txid`:
   - Create one HTML page
   - List all `OP_RETURN` outputs in order
   - Anchor each with `id="vout-{n}"`

### HTML Output Example
```html
<article id="vout-1">
  <h3>OP_RETURN #1 (vout=1)</h3>
  <pre>Hello</pre>
</article>

<article id="vout-2">
  <h3>OP_RETURN #2 (vout=2)</h3>
  <pre>World</pre>
</article>

### 🗂 9. Project Structure

The project is organized to separate:
- **Source of truth** (`data/`, `scripts/`)
- **Design** (`templates/`)
- **Output** (`public/`)

This ensures:
- Clean, minimal deployment
- Full rebuild capability
- Security (no config or data exposed)

Deployment target: `public/` only.