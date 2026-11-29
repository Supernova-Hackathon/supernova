# Hands-Free Khata

**A voice-first daily ledger for kirana shops.** The shopkeeper says one sentence, in Gujarati, Hindi,
English or any mix. The app transcribes it, finds the customer, the cash and the goods, reads the entry
back, and saves it only on a "haan". The customer's udhaar, the day's cash and the stock update together.

Stack: React + Vite + TypeScript + Tailwind · FastAPI (Python 3.11, Pydantic v2) · DynamoDB Local ·
OpenAI transcription and structured outputs (optional) · browser speech in / out · nginx on port 8080.

> 🚧 **Status: in development** (hackathon Round 2, submission 30 Nov 2026). The build plan is in
> [PLAN.md](PLAN.md) — read that first. Teammates: [docs/team-setup.md](docs/team-setup.md) and
> your work order in [docs/work-orders.md](docs/work-orders.md), one file per task in [docs/tasks/](docs/tasks/README.md).

---

## Run it

Needs only Docker. No API keys, no `.env` file, no AWS account, no seed step.

```powershell
docker compose up --build
```

Then open **http://localhost:8080**

| Works with zero keys | Better with `OPENAI_API_KEY` |
|---|---|
| The whole ledger flow, by typing or by voice in Chrome (browser speech) | OpenAI speech-to-text for Gujarati, Hindi and code-mixed speech |
| Rule-based understanding of code-mixed sentences (labelled "Demo parser (no AI key)") | OpenAI structured extraction (same schema, checked again in code) |
| Spoken replies through the browser's own voice | — (speech out is always the browser) |
| Balances, stock, day summary, undo | — (money math is always our code) |
| Statement link, printable statement, WhatsApp link you send yourself | — |
| DynamoDB Local storage on a Docker volume — survives restarts | — |

Anything that needs a key says **"key not set"** in the Setup status panel and the app carries on.

To use OpenAI, copy `.env.example` to `.env`, set `OPENAI_API_KEY`, and run `docker compose up --build`
again. The key is used only by the backend.

---

## Try these

- "Ramesh bhai ne 450 rupiya cash aapya ane 2 peti tel udhaar lidhu." → baaki ₹1,250 becomes ₹4,500, oil 20 → 18
- "Mohan ne 2 box biscuit credit par aapya."
- "Amit bhai e 1000 jama karavya."
- "Ramesh bhai nu ketlu baaki chhe?"
- "Aaj no total hisaab bataavo."

## What it deliberately does not do

No payments, no UPI collection, no bank sync, no GST invoices, no credit advice, no AI-computed totals.
It records what happened, only after the shopkeeper confirms it, and it never deletes an entry.
