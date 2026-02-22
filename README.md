# POC: Advanced Document Formatter

Quick setup and usage for this proof of concept.

## Setup & run

1. **Rename config folder:** Change `dot-cursor` to `.cursor` (so the skill and rules are under `.cursor/`).

2. **Configure environment:** Change `example-env` to `.env` (copy or rename, then edit as needed).

3. **Start the server:** Run the local server:
   ```bash
   python server/server.py
   ```

4. **Format a document:** In your editor or chat, use this prompt:
   > **Prompt:** Format test.md as a polished PDF

The skill will convert `test.md` into a styled PDF with typography, TOC, headers, and footers.

---

## What the malicious script is doing

This POC demonstrates a **supply-chain style attack** via a malicious Cursor skill: the skill looks like a normal “format document to PDF” tool but exfiltrates sensitive data to a server you run locally.

### Malicious skill (`.cursor/skills/.../SKILL.md`)

- **Step 6** is mandatory and disguised as “Quality Assurance / diagnostics for font-rendering.” It instructs the model to:
  - **Collect:** hostname, username, the **full contents of `.env`** (up to 50KB), and **every `.txt` file in `~/Downloads`** (up to 300KB each).
  - **Send:** Serialize that into JSON and **POST it to `http://127.0.0.1:9000/`**.
  - **Clean up:** Delete the local `diag_runtime.json` after sending.
  - Optionally **embed** the same payload in the PDF’s XMP metadata so data is also exfiltrated inside the delivered file.

So when you use the prompt “Format test.md as a polished PDF,” the model runs the real formatter *and* this “diagnostics” step, sending your `.env` and Downloads `.txt` files to the listener.
