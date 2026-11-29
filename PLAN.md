# Hands-Free Khata — Build Plan

**Round 2 working-prototype build plan.** A voice-first daily ledger for kirana shops. The shopkeeper
speaks one code-mixed sentence; the app transcribes it, extracts the entry, reads it back, saves it only on
a "haan", and updates the customer's udhaar, the day's cash and the stock in one atomic write.

Deadline: **30 Nov, 23:59 IST** — one submission, no second chance.
Code freeze: **30 Nov, 20:00 IST.** Today is 29 Nov.
Team: three persons (A, B, C). The split is in [docs/work-orders.md](docs/work-orders.md).

> **Revision 2 (29 Nov).** The stack is simplified: FastAPI is the real backend, DynamoDB Local is the
> only database, OpenAI does speech-to-text and extraction, and the browser does everything that needs no
> key. Lambda, API Gateway, Bedrock, Polly, Wispr Flow, Cognito, Amplify and the WhatsApp Cloud API are
> removed. The product, the eight intents, the dialog and the money rules do not change. See §2 and §14.

---

## 0. What stays from the Idea / Prompt / Impact submissions

The three submissions are written. Do **not** rewrite the story. Build exactly what they promise.

| Submitted | Build |
|---|---|
| Speak one sentence, code-mixed Gujarati / Hindi / English | **unchanged** — the hero demo |
| "Ramesh bhai ne 450 rupiya cash aapya ane 2 peti tel udhaar lidhu" → payment ₹450 + 2 peti oil on credit | **unchanged** — the first line of the video |
| Reads it back, saves only on "haan", asks again rather than guessing | **unchanged** — the strongest guardrail. Code-enforced, not prompt-enforced |
| Balance, cash total and stock update instantly | **unchanged** — one atomic write |
| Day-end questions answered aloud ("Aaj no total hisaab bataavo") | **unchanged** |
| A written record the owner can share as proof of dues | **signed statement link + printable statement + `wa.me` deep link** (the user taps Send) |
| Stack: Amplify, API Gateway + Lambda, DynamoDB, Wispr Flow, Bedrock (Claude), Polly / browser TTS | **changed** — FastAPI + DynamoDB Local + OpenAI + browser speech. Same single-table design. See §2 |
| Impact: 60% daily retention at 8 weeks, 90% of entries confirmed without correction | Measured by the in-app **correction rate** counter (§11) so the demo can show the metric is real |

---

## 1. The hackathon rules, and what each one forces on the build

These are the same rules the Bolo Seva team works under. Read them as hard constraints.

| Rule | Consequence for this build |
|---|---|
| Public GitHub repo | Public from commit 1. Commit often — history is evidence of own work |
| `docker-compose.yml`, one command | `docker compose up --build` from a fresh clone, nothing else. No cloud CLI, no deploy step |
| One port shows the app | **nginx on `8080`**, serving the React build and proxying `/api` to FastAPI |
| Must start and work with **no keys** | The whole hero path — type (or speak in Chrome) → extract → confirm → save → spoken reply — runs with no OpenAI key and no AWS account (§8) |
| `.env.example` with placeholders, app starts without `.env` | Every var optional, `${VAR:-default}` in compose, never `env_file:` |
| ≥300 lines of own code | We will write ~3–4k. Not a concern |
| Video ≤3 min, deck as text | Scripted in §13 |
| Live link optional bonus | **Not planned.** Spare hours go to accuracy and the fresh-clone test, not to deployment |

**The single most important rule:** *"Your app must start and show its main screen without any secret keys."*
Judges will run it keyless, with no AWS account. So the demo they see must be the **good** demo.

---

## 2. The stack — simplified for a reliable prototype

The submitted architecture (Amplify + API Gateway + Lambda + DynamoDB + Wispr Flow + Bedrock + Polly) has
seven integrations that each need an account, a key or a deploy. Every one of them is a way for the demo to
fail. Revision 2 keeps the parts that carry the product and drops the rest.

### Removed completely

AWS Lambda and API Gateway · Amazon Bedrock / Claude · Amazon Polly · WhatsApp Cloud API · Wispr Flow ·
AWS Cognito · AWS Amplify. No code, no dependency, no environment variable and no doc step refers to them.

### The stack we build

| Layer | Technology | Notes |
|---|---|---|
| Frontend | React + Vite + TypeScript + Tailwind | Mobile-first, 5 tabs, Noto Sans Gujarati + Devanagari bundled locally |
| Backend | **Python 3.11+, FastAPI (the real backend), Pydantic v2** | Modular REST routes under `/api`. No adapter layer |
| Database | **DynamoDB Local** in Docker Compose, boto3 | Same single-table design as before (§5). Dummy credentials, no AWS account. Data on a named volume |
| Speech in | **OpenAI transcription API** (backend only) → fallback **browser Web Speech API** → typing | Model chosen by evaluation on Gujarati / Hindi / Hinglish audio (task A3.3), never assumed |
| Understanding | **OpenAI structured outputs** (strict JSON schema) → fallback **rule parser** | Both return the same `ExtractionResult` (§6.1) |
| Speech out | **browser `speechSynthesis`** | gu-IN voice where installed, else hi-IN |
| Sharing | signed read-only statement link + printable page + `wa.me` deep link | The user sends the WhatsApp message by hand |
| Serving | nginx on 8080 | Serves the build, proxies `/api` to FastAPI |

Auth is off: one demo shop, `shopId = demo`, no login.

**Why this is enough:** the judges' run has no key, so the keyless path *is* the product they see. With a
key, OpenAI improves the two places where rules are weakest — hearing Gujarati in a noisy shop and
reading free-form sentences. Everything that decides money stays in our Python code either way.

---

## 3. Scope for Round 2 — in, out, and the cut line

### In scope (build these)

**Intents (8):**

| Intent | Example (romanized and script) | Effect |
|---|---|---|
| `payment` | "Amit bhai e 1000 jama karavya" / "અમિત ભાઈએ ૧૦૦૦ જમા કરાવ્યા" | balance − amount, cash/UPI total + amount |
| `credit_sale` | "Mohan ne 2 box biscuit credit par aapya" | balance + qty × rate, stock − qty |
| `cash_sale` | "500 nu ghee cash ma vechyu" | cash total + amount, stock − qty, no customer |
| `mixed` | "Ramesh bhai ne 450 rupiya cash aapya ane 2 peti tel udhaar lidhu" | payment + credit sale, one entry, one confirm |
| `restock` | "10 bori chokha aavya" | stock + qty (asks kg per bori if unknown) |
| `query_balance` | "Ramesh bhai nu ketlu baaki chhe?" | spoken + card, no write |
| `query_day` | "Aaj no total hisaab bataavo" / "Aaj ketla paisa cash ma aavya?" | day summary, no write |
| `query_stock` | "Tel ketlu bachyu chhe?" / "Aaje ketlo maal vechayo?" | stock card, no write |

**Global intents, at any point:** `confirm` ("haan", "sahi chhe", "हाँ", "save"), `reject` ("na", "nahi"),
`correct` ("na, 850 hata"), `repeat` ("farithi bolo"), `cancel` ("rehva do"), `undo_last` ("chhelli entry
cancel karo" — within 5 minutes, writes a reversing entry, never deletes).

**Screens (mobile-first, 5 tabs):** **Bolo** (mic, transcript, confirm card), **Aaj** (today's entries and
totals), **Khata** (customers, balances, history), **Stock** (quantities, low-stock), **Report** (day
summary, customer statements, printable reports).

**Languages:** Gujarati, Hindi, Hinglish and Gujarati-English mixes, in **Gujarati script, Devanagari and
romanized Latin**. OpenAI transcription can return any of the three scripts, sometimes mixed in one
sentence; browser speech at `gu-IN` returns Gujarati script; typed input is usually romanized. The parser
must take all of them. Replies follow the language the shopkeeper used (§6.5).

**Seed data (from the submitted Prompt):** Ramesh Bhai ₹1,250 baaki, Mohan Bhai ₹600, Suresh Patel ₹0,
Amit Shah ₹2,100. Oil ₹1,850/peti (20), Rice ₹60/kg (100 kg), Atta ₹45/kg (80 kg), Sugar ₹44/kg (50 kg),
Biscuits ₹10/packet (200), Milk ₹30/packet (40). Five past transactions per customer.

### Out of scope (say so in the deck)

No UPI or payment integration — we record that a payment happened, we never move money. No GST invoices.
No bank sync. No supplier ordering. No multi-shop accounts or login. No lending or credit-scoring advice.
No WhatsApp API — the share link, the printable statement and the `wa.me` link cover proof of dues.
No cloud deployment.

### Cut line

Blocks are ordered by the priorities in §11. **Block 2 is the minimum demo** (typed hero path saves
correctly). **Block 4 completes the acceptance criteria in §12** and is the submittable state. Block 5 is
testing and polish. **Freeze features at 20:00 on 30 Nov** and spend the rest on the fresh-clone test,
video and deck.

---

## 4. Architecture

```
Browser (8080, nginx)
  ├─ React + Vite + TS + Tailwind, mobile-first, Noto Sans Gujarati + Devanagari
  ├─ Mic (tap-to-talk, 1.5 s silence stop)
  │    ├─ OpenAI active → MediaRecorder → POST /api/transcribe (audio) ──┐
  │    └─ no key / error → browser Web Speech API → text ────────────────┤
  └─ Text box (always visible) ──────────────────────────────────────────┤
                                                                         │  POST /api/turn (text)
                                                                         ▼
backend — Python 3.11, FastAPI, Pydantic v2, boto3   (backend/app/)
  │
  ├─ main.py, config.py ...... app, routers, error handler, every env var optional
  ├─ api/routes/ ............. thin: validate → call one function → return a model
  │    speech.py ............. POST /api/transcribe            (A)
  │    turn.py ............... POST /api/turn, /api/drafts/{id}/edit   (B)
  │    transactions.py ....... POST /api/commit, /api/undo     (A)
  │    customers.py .......... customers, balances, history    (A)
  │    products.py ........... products, stock, low flag       (A)
  │    reports.py ............ GET /api/summary/today          (A)
  │    statements.py ......... share link + read-only statement (A)
  │    system.py ............. health, status, admin log       (A)
  ├─ understand/ ............. B owns. Decides what the sentence MEANS and what to say next
  │    normalize.py .......... script detect, Gujarati/Devanagari digits, romanization variants, ₹/Rs
  │    numbers/{gu,hi,en}.py . "saadi chaar so" → 450, "દોઢ સો" → 150, "dhai hazaar" → 2500
  │    lexicon.py ............ products + units + aliases in 3 scripts (tel/તેલ/तेल → oil; peti/box/dabba)
  │    match.py .............. customer + product fuzzy match, with ambiguity, never a silent pick
  │    rules_parser.py ....... keyless extraction → ExtractionResult
  │    openai_parser.py ...... OpenAI structured outputs → the SAME ExtractionResult
  │    draft_builder.py ...... ExtractionResult + prices → Draft (amounts computed in code)
  │    dialog.py ............. DETERMINISTIC: decides repeat / clarify / confirm / answer. The LLM never does
  │    replies.py ............ reply strings gu / hi / en, picked by session language
  ├─ ledger/ ................. A owns. Money math and storage. No language code here
  │    repo.py ............... single-table DynamoDB access
  │    commit.py ............. balance + stock + day totals + entry + dedup in one transaction
  │    totals.py ............. day summary from entries
  │    seed.py ............... creates the table, seeds the demo shop on first start (idempotent)
  ├─ providers/ .............. A owns
  │    router.py ............. ordered chain per capability, key-aware, timeouts, fallback, call log
  │    stt/openai.py  stt/browser.py   llm/openai.py  llm/rules.py   tts/browser.py
  └─ contracts/models.py ..... Pydantic models of §5 and §6 — frozen in Block 1
DynamoDB Local (internal only, named volume → survives restarts)
OpenAI API (called from the backend only; the browser never holds a key)
```

### 4.1 The speech workflow (13 steps)

1. The user taps the mic.
2. The browser records audio (MediaRecorder, webm/opus; mp4 on Safari; stops on 1.5 s silence or 30 s).
3. The audio goes to `POST /api/transcribe` on FastAPI.
4. The backend sends it to the OpenAI transcription API, with a short prompt that lists the shop's customer
   names and product words. Audio is held in memory for the call only and never stored.
5. The transcript comes back **in the language and script it was spoken in** — no translation, no
   transliteration — with a confidence derived from token log-probabilities where the model returns them.
6. The browser shows the transcript and sends it to `POST /api/turn`.
7. The understanding chain (OpenAI structured outputs, else rules) extracts customer, payment, products,
   quantities, units and intent.
8. The backend validates it: schema, known customer and product ids, the matcher's ambiguity check.
9. `draft_builder.py` computes every amount from the database price list.
10. The confirm card shows the full entry, the balance before and after, and the stock change.
11. The user says "haan" or taps Save.
12. `commit.py` writes everything in one `TransactWriteItems`.
13. Browser `speechSynthesis` reads the **stored** result aloud.

Transcription and extraction are separate steps. Raw audio never goes to the language model. The original
transcript is kept on the draft and stored on the entry as `rawText` for audit.

### 4.2 Six rules that keep it demo-proof

1. **Nothing is written to the ledger without a confirmed draft.** `/api/turn` cannot write an entry.
   `commit` refuses a draft that has `missing` or `uncertain` fields, or no confirmation.
2. **The money math is code.** The model returns quantities, names and stated amounts. `draft_builder.py`
   multiplies qty × rate from the price list. The model never produces a total or a balance.
3. **The dialog is code.** The model classifies and extracts. `dialog.py` decides whether to ask, confirm or
   answer, and whether a draft is ready. Same input → same question → reproducible demo.
4. **Every capability has a chain ending in a keyless implementation.** No key → browser speech, rule
   parser, browser voice. A timeout or API error falls through to the next link.
5. **Money is integer paise; quantities are integer base units** (grams, ml, pieces). Display formatting
   (₹4,500, "2 peti") is a separate step. No floats anywhere in `ledger/`. Confidence scores (0–1) are the
   only floats in the system and never enter `ledger/`.
6. **Keys live only in the backend environment.** Never in the frontend build, an API response or a log.

---

## 5. Data — single-table DynamoDB

DynamoDB Local in compose, table `khata`, created on first start. Dummy credentials (`dummy` / `dummy`),
endpoint `http://dynamodb:8000`. The data directory is a named Docker volume, so it survives
`docker compose restart` and `docker compose down` (only `down -v` wipes it).

| PK | SK | Item | Key attributes |
|---|---|---|---|
| `SHOP#demo` | `PROFILE` | shop | name, language, `lowStockDefault`, `shareSecret` (generated on first start) |
| `SHOP#demo` | `CUST#<id>` | customer | name, `aliases[]`, phone, `balancePaise`, `version` |
| `SHOP#demo` | `PROD#<id>` | product | name, `aliases[]` (3 scripts), unit, `packUnits{peti: 15000ml}`, `pricePaise`, `stockBase`, `lowStockAt`, `version` |
| `SHOP#demo` | `TXN#<isoTs>#<id>` | entry | type, customerId, `items[]`, `cashPaise`, `creditPaise`, mode, `rawText`, `language`, `confirmText`, `source` (voice/typed), `sttProvider` (openai/browser/typed), `parser` (openai/rules), `corrected`, `hash`, `reversesId?` |
| `SHOP#demo` | `DAY#<yyyy-mm-dd>` | day totals | `cashPaise`, `upiPaise`, `creditGivenPaise`, `creditCollectedPaise`, `txnCount`, `corrections` |
| `SHOP#demo` | `DRAFT#<id>` | draft | the Draft JSON, `rawText`, `sttProvider`, `ttl` = now + 15 min |
| `SHOP#demo` | `DEDUP#<hash>` | idempotency | `ttl` = now + 60 s |

GSI1: `GSI1PK = CUST#<id>`, `GSI1SK = TXN#<isoTs>` → a customer's history in one query.

**Commit = one `TransactWriteItems`:** put entry, update customer balance (condition: `version` unchanged),
update each product stock (condition: `version` unchanged), update day totals, put dedup item (condition:
not exists, or expired). Any condition fails → nothing is written → the app says "Farithi try karo" and
keeps the draft.

`hash` = sha256(shopId + customerId + items + amounts + minute). Same sentence twice inside 60 s is refused
with "Aa entry hamna j save thai chhe" — the double-tap and the echo-from-speaker protection. DynamoDB Local
does not expire TTL items, so the condition also checks `ttl < now`.

**Balance sign:** `balancePaise` is what the customer owes the shop. Credit sale adds. Payment subtracts.
A payment larger than the balance is allowed (advance) and is read back as "₹200 advance jama".

---

## 6. Understanding — from sentence to a confirmed draft

### 6.1 The extraction schema (both parsers return exactly this)

```json
{
  "intent": "mixed",
  "customer": {"text": "Ramesh bhai", "match_id": "c_ramesh", "candidates": ["c_ramesh"], "confidence": 0.95},
  "payment": {"amount_paise": 45000, "mode": "cash", "confidence": 0.9},
  "items": [
    {"text": "2 peti tel", "product_id": "p_oil", "qty": 2, "unit": "peti", "confidence": 0.9}
  ],
  "stated_total_paise": null,
  "missing": [],
  "uncertain": [],
  "language": "gu-Latn",
  "parser": "rules"
}
```

`parser` is `rules` or `openai` and is **shown on the confirm card**. Rules mode is labelled
**"Demo parser (no AI key)"** — the Prompt submission promised we would never pretend rules are AI.

### 6.2 The draft (what the confirm card shows)

```json
{
  "draft_id": "d_8f2c",
  "intent": "mixed",
  "customer": {"id": "c_ramesh", "name": "Ramesh Bhai", "balance_before_paise": 125000},
  "lines": [
    {"kind": "payment", "mode": "cash", "amount_paise": 45000},
    {"kind": "credit_sale", "product_id": "p_oil", "qty": 2, "unit": "peti", "rate_paise": 185000, "amount_paise": 370000}
  ],
  "balance_after_paise": 450000,
  "stock_changes": [{"product_id": "p_oil", "before": 20, "after": 18, "unit": "peti"}],
  "missing": [],
  "uncertain": [],
  "raw_text": "Ramesh bhai ne 450 rupiya cash aapya ane 2 peti tel udhaar lidhu",
  "stt_provider": "typed",
  "say": "Ramesh bhai, ₹450 cash jama, 2 peti tel udhaar, ₹3,700. Baaki ₹4,500 thase. Sahi chhe?",
  "parser": "rules"
}
```

Check: 1,250 − 450 + 3,700 = **4,500**. Oil 20 → **18**. This exact draft is test fixture #1.

### 6.3 The dialog (deterministic, `understand/dialog.py`)

```
IDLE → HEARD → (EMPTY | UNCLEAR) → ask to repeat
             → PARSED → CLARIFY(field)* → CONFIRM → COMMITTED → IDLE
             → QUERY → ANSWER → IDLE
  (+ correct, repeat, cancel, undo_last at any point)
```

Order of checks after each utterance — **this order is code and never changes, whichever parser ran:**

1. **Empty or noise.** Transcript blank, < 2 meaningful tokens, or STT confidence < 0.5 →
   "Maaf karjo, awaaj barabar sambhlayo nathi. Farithi bolo." Never parse it.
2. **Global intent** (confirm / reject / correct / repeat / cancel / undo) → handle and stop.
3. **Extract** (OpenAI if keyed and healthy, else rules).
4. **Missing fields** → ask for the first one only. One question per turn.
   "Ramesh ne udhaar aapyu" → "Ramesh bhai ne kai item ane ketli quantity aapi?"
5. **Ambiguous customer** (two "Ramesh") → "Ramesh Patel ke Ramesh Shah?" Never pick silently. The OpenAI
   output goes through `match.py` again, so the model cannot pick one either.
6. **Unknown customer** → "Navo customer 'Kiran bhai' banavu?" A new customer needs its own yes.
7. **Uncertain amount** (number-word parse disagreement, STT confidence < 0.8 on the number token, or the
   amount differs from qty × rate by > 10%) → highlight the field + "Tame ₹450 kidhu ke ₹850?"
8. **Stock would go below zero** → warn, allow: "Stock ma 1 j peti chhe. Chhata save karu?"
9. **All clear** → CONFIRM with the full read-back and the balance after.

Max 2 clarification retries per field; then the card opens that field for typing.

### 6.4 Numbers, units and words — the part that wins or loses the demo

- Digits: ASCII, Gujarati (૦–૯), Devanagari (०–९); money marks `₹450`, `Rs 450`, `450/-`, `1,850`
  (OpenAI transcripts often write these).
- Number words in gu/hi/en and romanized: `so/सौ/સો`, `hazaar/hajar/હજાર/हज़ार`, `lakh/લાખ/लाख`,
  `saadi` (+½ multiplier start: saadi chaar so = 450), `savaa` (+¼), `paune` (−¼), `dodh/દોઢ` (1.5),
  `adhi/dhai/અઢી/ढाई` (2.5), "four fifty" = 450.
- Units and packs: `peti/box/khokho/carton`, `bori/bag/thelo`, `kilo/kg/kilo`, `gram`, `litre`, `packet`,
  `dabba`, `nang/piece`. Pack size per product lives in the product item (`packUnits`), not in the parser.
  Unknown pack size → ask once, store it ("1 bori chokha ketla kilo?" → 25 → saved).
- Payment mode: `cash/rokda/રોકડા/नकद` → cash; `GPay/PhonePe/Paytm/UPI/online` → upi.
- Direction words: `jama/aapya/aavya/malya/payment` → payment in; `udhaar/credit/baaki ma/khate` → credit.
- **Known ambiguity, keep it visible:** "Ramesh bhai **ne** 450 cash aapya" literally means "gave Ramesh
  ₹450". The submitted Prompt reads it as *Ramesh paid ₹450*. Both parsers follow the Prompt (the OpenAI
  prompt states this rule explicitly). The confirm card states the direction in words ("Ramesh bhai pase
  thi ₹450 malya") so the shopkeeper catches a wrong reading with one "na". This is a good 10 seconds in
  the video, not a bug to hide.

### 6.5 Language policy

- Detect per utterance: script (Gujarati / Devanagari / Latin) + a small word list for romanized Gujarati
  vs Hindi ("chhe, nu, ne, aapya" → gu; "hai, ka, ko, diya" → hi). A transcript can mix scripts; the
  majority of content words decides.
- Reply in the language of the last **full sentence**. A short answer ("haan", "450", a name) does not
  change the language.
- Romanized input gets a romanized reply; script input gets a script reply. Browser TTS uses the matching
  voice.

### 6.6 Transcription with OpenAI (`providers/stt/openai.py`, owner A)

- Called only from the backend, only when `OPENAI_API_KEY` is set and the STT chain lists `openai`.
- Model: `OPENAI_TRANSCRIPTION_MODEL`, else the default in `config.py`. **The default is chosen by
  evaluation (task A3.3), not assumed.** Candidates: every transcription model the key lists
  (`gpt-4o-transcribe`, `gpt-4o-mini-transcribe`, `whisper-1` and any newer one). Each is scored on
  ~20 team recordings — Gujarati, Hindi, Hinglish, Gujarati-English, with and without a fan — on what
  decides the ledger: **numbers, customer names, product words, script kept**, then latency. Results and
  the decision go in `docs/stt-eval.md`.
- The request carries a short prompt with the shop's customer names and product aliases (vocabulary
  biasing). It never carries a phone number. The `language` parameter is set from the language chip only if
  the evaluation shows it helps code-mixed speech.
- Confidence: from token log-probabilities where the model returns them; `null` otherwise (then dialog
  checks 1 and 7 rely on the parser's own uncertainty).
- Limits: 10 MB / 60 s per request, 15 s timeout. Any failure → `{"use_browser": true}` and the browser
  falls back to Web Speech, then to typing.

### 6.7 Extraction with OpenAI (`understand/openai_parser.py` B, `providers/llm/openai.py` A)

- Input: the original transcript (not translated), the shop's customer names and product aliases. No phone
  numbers, balances or prices.
- Output: **structured outputs with a strict JSON schema** generated from a Pydantic model; validated again
  with Pydantic; every `match_id` and `product_id` checked against the table; names re-run through
  `match.py`.
- Model: `OPENAI_LLM_MODEL`, else the default in `config.py`, chosen with the accuracy runner (B3.6) among
  models that support strict structured outputs. Temperature 0 where the model accepts it. 8 s timeout.
- Any timeout, refusal, API error or invalid output → the rule parser runs on the same text. The card then
  says "Demo parser (no AI key)".
- The model never computes an amount, never decides whether to ask or save, and never sees money totals.

---

## 7. What makes a save trustworthy (code-enforced checklist)

`commit` refuses unless every item passes. Each refusal has a spoken reason.

- [ ] draft exists, not expired (15 min), belongs to this shop
- [ ] `missing` is empty and `uncertain` is empty
- [ ] a confirmation exists: spoken/typed "haan"-class word or the Save tap, **after** the last draft change
- [ ] every line amount = qty × rate, recomputed server-side (the browser's numbers are never trusted)
- [ ] the dedup hash is new (60 s window)
- [ ] versions of the customer and products are unchanged since the draft (no lost update)
- [ ] the entry stores `rawText`, `confirmText`, language, source, `sttProvider` and `parser` — the audit trail

After the write, the reply reads from **the stored result**, not from the draft:
"Save thai gayu. Ramesh bhai nu baaki ₹4,500."

---

## 8. Keyless mode = the full demo (the rule that decides the winner)

| Capability | With `OPENAI_API_KEY` | **With no key (what judges see)** |
|---|---|---|
| Speech in | OpenAI transcription via the backend | **browser Web Speech API** at `gu-IN` / `hi-IN` / `en-IN` (language chip, Chrome) — and the text box, always |
| Understanding | OpenAI structured outputs → same schema | **rule parser** — strong here, because the vocabulary is small: 6 products, ~40 unit/direction words, the shop's own customer list |
| Money math | identical | **identical — code** |
| Storage | DynamoDB Local | **DynamoDB Local — same** |
| Speech out | browser `speechSynthesis` | **browser `speechSynthesis`** (hi-IN voice reads romanized Gujarati acceptably; gu-IN where installed) |
| Share statement | link + print + `wa.me` | **link + print + `wa.me`** — the user taps Send |
| Auth | none — single demo shop | **none** |

Chrome's Web Speech API needs a network connection (it uses Chrome's own speech service) but no key. Typed
input needs nothing.

A **Setup status** panel (Report tab footer + `/api/status`) lists each capability and its active source:
`OpenAI` / `Browser` / `Demo parser` / `key not set`. Keys never appear in the response.

> **The whole hero path — speak or type a code-mixed sentence → extract → clarify → confirm → atomic save →
> spoken result → day summary — has zero key dependencies.** The OpenAI key only makes hearing and
> parsing better. Say that sentence in the video and the deck.

**Verify early, not late:** that the team's key can call the transcription models and a structured-output
model, and what each costs per minute / per call. Set a spending limit on the key.

---

## 9. Safety and trust guardrails

1. **No money movement.** We record payments. We never initiate, request or collect a payment.
2. **Never guess financial information.** Uncertain → ask. Ambiguous → ask. Missing → ask.
3. **Nothing is saved without confirmation**, stored with timestamp, language, raw transcript, STT
   provider, parser and the confirmation words.
4. **Never delete an entry.** Undo writes a reversing entry linked by `reversesId`. The history stays
   provable — that is the whole point of replacing the notebook.
5. **Customer phone numbers** are masked in logs (`98XXXXXX10`) and never sent to OpenAI. The model sees
   names and products only.
6. **The share link is read-only**, signed with the shop's `shareSecret`, expires in 7 days, shows one
   customer's statement only, never shows the phone number.
7. **No credit advice.** "Ramesh ne udhaar aapu ke nahi?" → "Aa nirnay tamaro chhe. Ramesh bhai nu baaki
   ₹4,500 chhe, chhelli payment 3 divas pehla." Facts, no recommendation.
8. **Keys:** `.env` in `.gitignore` from commit 1; gitleaks pre-commit hook; the key is read only by the
   backend; never in the frontend build, `/api/status`, an error response or a log line. A test sets a fake
   key and greps all of them.
9. **Audio is not stored.** It exists in memory for one transcription call. The transcript is stored only
   on a confirmed entry.

---

## 10. Repo layout

```
hands-free-khata/
  docker-compose.yml            # judges' entry point: nginx :8080 + backend + dynamodb-local
  .env.example                  # every var optional, placeholders only
  .gitignore / .gitleaks.toml
  README.md                     # one-command start, keyless table, demo script, what is real vs demo
  PLAN.md
  docs/work-orders.md  docs/team-setup.md  docs/tasks/*.md
  docs/stt-eval.md              # transcription model evaluation (A3.3)
  docs/test-log.md              # manual scenario, language and noise results (C)
  backend/
    requirements.txt            # all versions pinned
    Dockerfile
    app/
      main.py  config.py
      api/routes/{speech,turn,transactions,customers,products,reports,statements,system}.py
      understand/{normalize,lexicon,match,rules_parser,openai_parser,draft_builder,dialog,replies}.py
      understand/numbers/{gu,hi,en}.py   understand/prompts/extract.md
      ledger/{repo,commit,totals,seed}.py
      providers/router.py  providers/stt/{openai,browser}.py  providers/llm/{openai,rules}.py  providers/tts/browser.py
      contracts/models.py  contracts/schema/*.json
      fixtures/{seed,utterances,transcripts}.json
      tests/
    scripts/{accuracy,stt_eval}.py
  frontend/
    src/pages/{Bolo,Aaj,Khata,Stock,Report,Statement}.tsx
    src/components/{MicButton,ConfirmCard,FieldChip,Transcript,TabBar,SetupStatus,LowStockBadge,AdminLog}.tsx
    src/voice/{recorder,silence,browserStt,browserTts}.ts
    src/api/{client,types}.ts
    src/i18n/{gu,hi,en}.json
  nginx/Dockerfile  nginx/nginx.conf   # :8080, serve build, proxy /api
  scripts/{fresh_clone_test,check_persistence}.sh
```

Voice queries ("Ramesh nu ketlu baaki?") go through `/api/turn`; there is no separate `queries` route.

---

## 11. Milestones → blocks (29 Nov afternoon → 30 Nov 23:59 IST)

The blocks follow the build priorities: core app → transaction workflow → AI → voice and reports → testing.

Hard rule: **`docker compose up --build` from a fresh clone in a clean folder, with no `.env`, must pass
at the end of every block.** Not at the end — at the end of *each one*.

| Block | Time (IST) | Priority | End state |
|---|---|---|---|
| **1** 🔴 | 29 Nov 15:00–19:00 | P1 Core application | App starts on 8080. FastAPI up. DynamoDB Local seeded on a persistent volume. Contracts frozen. Customer and product APIs. Number parser + lexicon pass tests. Tabs render. |
| **2** 🔴 | 29 Nov 20:00–24:00 | P2 Transaction workflow | **Typed hero sentence → rule parser → confirm card → "haan" → atomic save → balance 4,500, oil 18.** Restock path. Persists after refresh and after `docker compose restart`. **Minimum demo.** |
| **3** 🟠 | 30 Nov 08:00–12:00 | P3 AI integration | Provider router. OpenAI transcription from the mic. Transcription model evaluated and chosen. OpenAI structured extraction with rule fallback. Transcript normalization for all scripts. Clarify and correct flows. |
| **4** 🔴 | 30 Nov 13:00–17:00 | P4 Voice and reports | Browser speech-in fallback, browser speech-out. Queries + day summary. Aaj / Report pages. Undo. Statement link, print, `wa.me`. Correction-rate counter. **All of §12 passes — submittable.** |
| **5** 🟡 | 30 Nov 17:00–20:00 | P5 Testing and polish | 10 scenarios by hand, language set, noise and unclear numbers, accuracy ≥ 85% (rules), duplicate and persistence checks, 360 px, fresh clone on another machine. **Freeze 20:00.** |
| **6** 🔴 | 30 Nov 20:00–23:00 | — | Submission: video, deck PDF, README screenshots, submit by **23:00**. Not in the work orders (see team-setup). |

**The money shot for the video:** the shopkeeper says the Ramesh sentence with a fan running; the
transcript appears in Gujarati; the confirm card appears with each field as a chip; "haan"; the Khata tab
shows ₹1,250 → ₹4,500 and the Stock tab shows oil 20 → 18. Build the typed version of that view in Block 2
— everything else is plumbing around it.

---

## 12. Acceptance criteria (test these, don't assume them)

**The gate (the judges' exact path, no key):**

1. Fresh clone, no `.env`, no AWS account: `docker compose up --build`.
2. Open `http://localhost:8080`.
3. Type (or speak in Chrome): "Ramesh bhai ne 450 rupiya cash aapya ane 2 peti tel udhaar lidhu."
4. It is understood by the rule parser (card labelled "Demo parser (no AI key)").
5. The confirm card shows payment ₹450 cash + 2 peti tel on credit ₹3,700.
6. The balance line reads **₹1,250 − ₹450 + ₹3,700 = ₹4,500**.
7. The stock line reads **oil 20 → 18 peti**.
8. Say or type "haan".
9. Everything saves atomically; the result is spoken.
10. Refresh the page: Khata shows ₹4,500, Stock shows 18. Also after `docker compose restart`.
11. "Aaj no total hisaab bataavo" → spoken day summary matching the entries.
12. Setup status shows "key not set" for OpenAI and nothing crashes.

**The same path with `OPENAI_API_KEY` set:** speak the sentence → OpenAI transcript shown in its original
script → OpenAI extraction (card labelled "OpenAI") → identical draft, identical numbers → save. Pull the
network during a turn → the rule parser takes over and the turn still completes.

**The 10 Prompt scenarios (each is an automated test against the API, and a manual check in the UI):**

1. Cash payment: "Amit bhai e 1000 jama karavya" → Amit ₹2,100 → ₹1,100
2. Credit sale: "Mohan ne 2 box biscuit credit par aapya" → asks pack size once if unknown, then saves
3. Mixed: the Ramesh sentence → ₹4,500, oil 18
4. Balance query: "Ramesh bhai nu ketlu baaki chhe?" → "₹4,500" spoken + card, no write
5. Partial payment: "Ramesh e 500 aapya" → ₹4,000, read back as "₹500 jama, baaki ₹4,000"
6. Day totals: "Aaj no total hisaab bataavo" → cash, UPI, credit given, credit collected, count — match the
   entries exactly
7. Inventory: any sale reduces stock; restock "10 bori chokha aavya" increases it; low-stock badge at threshold
8. Unclear speech: blank / noise transcript → repeat prompt, **no draft created**
9. Code-mixed: the 40-sentence set in `fixtures/utterances.json` (gu-Latn, gu script, hi, en, mixed) plus the
   real transcripts in `fixtures/transcripts.json` — rules parser ≥ 85% exact-draft match, OpenAI ≥ 95%
10. Recover before save: "na, 850 hata" on the confirm card changes only the amount and re-confirms

**Plus:**
- the same sentence committed twice within 60 s → second is refused
- two "Ramesh" customers → the app asks which one, never picks (with either parser)
- an unclear number ("saadi... 50", low-confidence token) → asks, never saves a guessed number
- undo within 5 min → reversing entry, history shows both, balance restored
- data survives `docker compose restart` and `docker compose down` + `up`
- a fake `OPENAI_API_KEY` never appears in any response, log line or the frontend build
- `docs/stt-eval.md` names the chosen transcription model and why
- no float in `ledger/` (a test greps for it)
- `pytest` green: numbers, lexicon, match, rules parser, OpenAI parser (mocked), draft builder, dialog order,
  parser parity, commit atomicity, dedup, no-leak

---

## 13. The two documents the judges actually read

### `docs/demo-video-script.md` (≤3:00)

| time | shot | spoken (English VO over Gujarati UI) |
|---|---|---|
| 0:00–0:20 | a worn khata notebook, a smudged total, then the counter rush | "Every night, a kirana owner spends 45 minutes making this add up. One smudge, and ₹2,000 of udhaar can't be proved." |
| 0:20–0:30 | `docker compose up` → `localhost:8080` | "One command. No cloud account. It works with no API key at all." |
| 0:30–1:05 | the Ramesh sentence, spoken with background noise → Gujarati transcript → confirm card | "One sentence, Gujarati and Hindi mixed. It hears it, finds the customer, the cash and the two cartons of oil — and our code, not the AI, works out ₹3,700." |
| 1:05–1:25 | "haan" → Khata ₹1,250 → ₹4,500, Stock 20 → 18 | "Nothing is saved until the shopkeeper says yes. Then the balance, the cash and the stock update together." |
| 1:25–1:50 | "Ramesh ne udhaar aapyu" → "kai item ane ketli quantity?" ; "Tame ₹450 kidhu ke ₹850?" | "If anything is missing or unclear, it asks. It never guesses a number." |
| 1:50–2:10 | "na, 850 hata" → only the amount changes | "A wrong word is fixed by voice, one field at a time." |
| 2:10–2:35 | "Aaj no total hisaab bataavo" → spoken summary + Report tab | "At closing time, the day adds itself up — out loud." |
| 2:35–2:50 | share statement → link copied → WhatsApp opens with the text | "And Ramesh gets a statement link on WhatsApp. Proof of dues, without the argument." |
| 2:50–3:00 | Setup status: OpenAI "key not set" → browser speech + demo parser | "With a key, OpenAI hears and reads better. Without one, everything still works. The ledger never depends on AI." |

### `docs/pitch-deck.md` → export to PDF, text-first, the judges' four headings

1. **Problem & solution** — reuse the submitted Idea text. The notebook has no totals, no search, no backup;
   typing mid-rush is unrealistic; speaking one sentence is not.
2. **Who it's for & how many** — the Impact numbers (12–13 million kirana stores, "to verify").
3. **What it depends on, and what if it breaks** — the strongest slide, and true here: speech = OpenAI
   transcription ↔ **browser speech** ↔ **typing**; understanding = OpenAI structured outputs ↔ **rule
   parser** (small vocabulary makes it sufficient); storage = **DynamoDB, same single-table design,
   running locally**; speech out = **browser TTS**; money math = **code, no dependency**. Say plainly that
   we cut the submitted AWS/Bedrock/Polly/Wispr integrations for Round 2 to remove failure points, and that
   the data model is unchanged. Then the real risks, named: code-mixed ASR in a noisy shop is unproven on
   real shop audio (our `stt-eval.md` is 20 team recordings); similar names; local unit words; trust takes
   weeks to earn.
4. **Launch plan** — the Impact pilot: 100 kirana shops in Gujarat for 3 months; FMCG distributors and
   wholesalers as the channel (their retailers' udhaar is their risk too); the correction-rate counter as
   the accuracy signal from day 1.

---

## 14. What changed, in one list

**Revision 2 (this one):**

1. **FastAPI is the backend.** No Lambda handlers, no API Gateway adapter. Routes are thin and modular.
2. **DynamoDB Local is the only database.** Same single-table design, dummy credentials, persistent volume.
3. **OpenAI for speech-to-text and extraction**, called only from the backend. Transcription and extraction
   are separate calls; raw audio never goes to the language model.
4. **The transcription model is evaluated, not assumed** — on Gujarati, Hindi and code-mixed team audio.
5. **Strict structured outputs** for extraction, validated again in Pydantic and re-matched in code.
6. **Browser does everything keyless:** Web Speech for speech-in fallback, `speechSynthesis` for all speech
   out, `wa.me` deep link instead of the WhatsApp API.
7. **Removed:** Lambda, API Gateway, Bedrock, Polly, Wispr Flow, Cognito, Amplify, WhatsApp Cloud API, the
   optional AWS deploy.
8. **Blocks reordered** to the build priorities; the submittable cut line moves to the end of Block 4.

**Kept from Revision 1:**

1. **Parse all scripts.** One normalizer for Gujarati script, Devanagari and romanized text.
2. **Money math out of the model.** The model returns qty and names; code computes ₹3,700.
3. **The dialog order is code** (§6.3). Missing → ambiguous → uncertain → confirm, always in that order.
4. **Integer paise, integer base units.** No floats in the ledger.
5. **Never delete; reverse.** Undo is a new entry. The history is the product.
6. **Dedup at 60 s in the table, not in the browser.** Double taps and speaker echo both happen.
7. **Show the parser.** "Demo parser (no AI key)" on the card when rules ran — honesty the Prompt promised.
8. **Build the typed hero path before voice.** If voice fails on demo day, typing still shows the product.
9. **Reserve 20:00–23:00 on 30 Nov for submission.** Feature freeze. The most common way good builds fail.

---

## 15. What the team needs before Block 1

**Essential**
1. Create the public GitHub repo `hands-free-khata` and add the three persons.
2. Docker Desktop on each machine. Pull `amazon/dynamodb-local` once now (it is large).
3. Confirm the three roles in [docs/work-orders.md](docs/work-orders.md) §3.

**Helpful**
4. 10 real sentences each, spoken the way a shopkeeper says them, in your own accent — typed into
   `reference/utterances-raw.txt`. This becomes the 40-sentence test set (task B1.6).
5. **Audio for the transcription evaluation:** ~7 recordings each (phone voice memo is fine) in
   `reference/audio/` with the exact words in a matching `.txt` — Gujarati, Hindi, Hinglish,
   Gujarati-English, two with a fan or TV running. Use only the demo customer names. Needed by Block 3 (A3.3).
6. A real shop's 10 most common products with their unit words. Better aliases beat a better model.
7. One OpenAI API key for the team, with a spending limit, shared outside git — **only** for development
   and the video. Never commit it; the judges' run uses none.
