# Hands-Free Khata

**A voice-first daily ledger for kirana shops.** The shopkeeper says one sentence, in Gujarati, Hindi,
English or any mix. The app finds the customer, the cash and the goods, reads the entry back, and saves it
only on a "haan". The customer's udhaar, the day's cash and the stock update together.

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

| Works with zero keys | Needs a key |
|---|---|
| The whole ledger flow, by typing or by voice in Chrome | Wispr Flow speech-to-text |
| Rule-based understanding of code-mixed sentences (labelled "Demo parser") | Bedrock (Claude) understanding |
| Spoken replies through the browser's own voice | Amazon Polly voice |
| Balances, stock, day summary, undo, shareable statement link | Sending the statement through the WhatsApp API |
| DynamoDB Local storage, same table design as AWS | Deploying to AWS (optional live link) |

Anything that needs a key says **"key not set"** in the Setup status panel and the app carries on.

---

## Try these

- "Ramesh bhai ne 450 rupiya cash aapya ane 2 peti tel udhaar lidhu." → baaki ₹1,250 becomes ₹4,500, oil 20 → 18
- "Mohan ne 2 box biscuit credit par aapya."
- "Amit bhai e 1000 jama karavya."
- "Ramesh bhai nu ketlu baaki chhe?"
- "Aaj no total hisaab bataavo."

## What it deliberately does not do

No payments, no UPI collection, no bank sync, no GST invoices, no credit advice. It records what happened,
only after the shopkeeper confirms it, and it never deletes an entry.
