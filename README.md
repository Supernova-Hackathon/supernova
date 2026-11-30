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

On the server (https://supernova-khata.duckdns.org, ports 80 and 443, Let's Encrypt certificate in
`./certbot/conf`):

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
```

The local run loads `docker-compose.override.yml` (port 8080, `nginx/nginx.conf`, no certificate). The server
run names its files with `-f`, so it skips that file and uses `docker-compose.prod.yml` and `nginx/nginx.prod.conf`.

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
- "Mohan ko 2 packet biscuit udhaar diya." → no language to pick: the app hears Hindi and answers in Hindi

## No language picker

Speak Gujarati, Hindi, English or a mix. The server works out the language of every sentence and
answers in it. With an OpenAI key, speech-to-text detects the language on its own. Without a key, the
browser's speech engine must be told a language before it listens, so it follows the language of your
last sentence (Gujarati at first). The server reads the language from the words, not the script, so Hindi
that a Gujarati recognizer writes in Gujarati script is still answered in Hindi and the mic switches to
Hindi. If it mishears, a small "badlo" link under the mic switches it. It is never required.

## Fix any mistake

Every saved record can be corrected:

- **Entries** (on Aaj and in a customer's Khata): tap **Badlo**, tap the wrong value on the card, then
  save. The old entry is cancelled and a corrected copy is saved in one write. The balance, stock and day
  totals move together. The old entry stays in the history, struck through as "Badlayu".
- **Customers**: change the name or phone. The old name still works by voice.
- **Stock**: set the real count after counting. The difference is saved as a "Stock sudharo" entry.
- **Prices**: each item shows its price for one unit. Tap ✎ to change the price or the count; each has its
  own Save, so one never changes the other. **Navi vastu umero** adds an item with its price and opening stock.

## What it deliberately does not do

No payments, no UPI collection, no bank sync, no GST invoices, no credit advice, no AI-computed totals.
It records what happened, only after the shopkeeper confirms it, and it never deletes an entry.
