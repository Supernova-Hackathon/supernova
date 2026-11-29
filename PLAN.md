# Hands-Free Khata — Build Plan

**Round 2 working-prototype build plan.** A voice-first daily ledger for kirana shops. The shopkeeper
speaks one code-mixed sentence; the app extracts the entry, reads it back, saves it only on a "haan", and
updates the customer's udhaar, the day's cash and the stock in one atomic write.

Deadline: **30 Nov, 23:59 IST** — one submission, no second chance.
Code freeze: **30 Nov, 20:00 IST.** Today is 29 Nov.
Team: three persons (A, B, C). The split is in [docs/work-orders.md](docs/work-orders.md).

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
| A written record the owner can share as proof of dues | **WhatsApp-ready statement link + printable statement** |
| Stack: Amplify, API Gateway + Lambda, DynamoDB, Wispr Flow, Bedrock (Claude), Polly / browser TTS | **kept, with one change** — see §2 |
| Impact: 60% daily retention at 8 weeks, 90% of entries confirmed without correction | Measured by the in-app **correction rate** counter (§11) so the demo can show the metric is real |

---

## 1. The hackathon rules, and what each one forces on the build

These are the same rules the Bolo Seva team works under. Read them as hard constraints.

| Rule | Consequence for this build |
|---|---|
| Public GitHub repo | Public from commit 1. Commit often — history is evidence of own work |
| `docker-compose.yml`, one command | `docker compose up --build` from a fresh clone, nothing else. No `aws` CLI, no `amplify push` |
| One port shows the app | **nginx on `8080`**, serving the React build and proxying `/api` to the backend |
| Must start and work with **no keys** | The whole hero path — type or speak → extract → confirm → save → spoken reply — runs with zero keys and zero AWS credentials (§8) |
| `.env.example` with placeholders, app starts without `.env` | Every var optional, `${VAR:-}` defaults in compose, never `env_file:` |
| ≥300 lines of own code | We will write ~3–4k. Not a concern |
| Video ≤3 min, deck as text | Scripted in §13 |
| Live link optional bonus | **This is where Amplify + Lambda + real DynamoDB live.** Do it only if 30 Nov has spare hours |

**The single most important rule:** *"Your app must start and show its main screen without any secret keys."*
Judges will run it keyless, offline, with no AWS account. So the demo they see must be the **good** demo.

---

## 2. The one change to the stack

The architecture we wrote (Amplify + API Gateway + Lambda + DynamoDB + Wispr Flow + Bedrock + Polly) is
right for production. **Built literally, it fails the gate.** Judges cannot `docker compose up` an Amplify
app, they have no AWS credentials, and Wispr Flow, Bedrock and Polly all need keys.

**The fix — "Lambda-shaped code, run locally; AWS is the deploy target, not the dependency":**

- Every backend function is written as a **plain Lambda handler** (`def handler(event, context)`) in
  `backend/handlers/`. The same file deploys to AWS Lambda unchanged.
- Locally, a thin **FastAPI adapter** (`backend/local/api_gateway.py`) turns each HTTP request into an
  API Gateway proxy event and calls the handler. That is the whole "API Gateway" in docker.
- Storage is **DynamoDB Local** (`amazon/dynamodb-local`) in compose, with the **same single-table design**
  as production. boto3 points at `http://dynamodb:8000` with dummy, non-secret credentials. No AWS account.
- Speech, LLM and TTS go through a **provider router** with a keyless last link: Wispr Flow → browser
  speech; Bedrock → rule parser; Polly → browser `speechSynthesis`.
- Auth (Cognito phone OTP) is **off in local mode**: one demo shop, `shopId = demo`. Cognito is only wired
  in the optional AWS deploy (backlog X1).

We keep the stack story ("built for AWS Lambda + DynamoDB"), we keep it *true* (the same handlers and table
run in both places), and the demo cannot break on a missing key.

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

**Screens (mobile-first, 5 tabs):** **Bolo** (mic + confirm card), **Aaj** (today), **Khata** (customers,
balances, history), **Stock** (quantities, low-stock), **Report** (day summary + share statement).

**Languages:** Gujarati, Hindi, English and any mix, in **both Gujarati/Devanagari script and romanized
Latin**. Browser and Wispr speech in `gu-IN` return Gujarati script; typed input is usually romanized. The
parser must take both. Replies follow the language the shopkeeper used (§6).

**Seed data (from the submitted Prompt):** Ramesh Bhai ₹1,250 baaki, Mohan Bhai ₹600, Suresh Patel ₹0,
Amit Shah ₹2,100. Oil ₹1,850/peti (20), Rice ₹60/kg (100 kg), Atta ₹45/kg (80 kg), Sugar ₹44/kg (50 kg),
Biscuits ₹10/packet (200), Milk ₹30/packet (40). Five past transactions per customer.

### Out of scope (say so in the deck)

No UPI or payment integration — we record that a payment happened, we never move money. No GST invoices.
No bank sync. No supplier ordering. No multi-shop accounts in local mode. No lending or credit-scoring
advice. No WhatsApp *sending* without a key (the share link and printable statement always work).

### Cut line

Blocks 1–3 ship it. Blocks 4–5 are polish. **Freeze features at 20:00 on 30 Nov** and spend the rest on the
fresh-clone test, video and deck.

---

## 4. Architecture

```
Browser (8080, nginx)
  ├─ React + Vite + TS + Tailwind, mobile-first, Noto Sans Gujarati + Devanagari
  ├─ Mic (tap-to-talk, 1.5 s silence stop) ─┐
  └─ Text box (always visible) ─────────────┤
                                            │  HTTP /api/*  (turn, commit, query, ledger, stock, report)
                                            ▼
backend (Python 3.11, FastAPI adapter → Lambda handlers, Pydantic v2, boto3)
  │
  ├─ local/api_gateway.py ... HTTP → API Gateway proxy event → handler → HTTP. Local only
  ├─ handlers/ .............. one file per Lambda, same code on AWS
  │    parse_utterance.py ... text → understanding → validated DRAFT. Never writes the ledger
  │    edit_draft.py ........ applies one correction to one field of a draft
  │    commit_transaction.py  draft id + confirmation → one TransactWriteItems. Idempotent
  │    undo_last.py ......... writes a reversing entry for the last commit (≤ 5 min)
  │    query_ledger.py ...... balance / stock / customer history
  │    daily_summary.py ..... day totals + spoken summary text
  │    share_statement.py ... signed read-only statement link + printable HTML
  │    speak.py ............. text → audio via TTS chain (Polly or "use browser")
  │    status.py, health.py
  ├─ understand/ ............ B owns. Decides what the sentence MEANS and what to say next
  │    normalize.py ......... script detect, Gujarati/Devanagari digits, romanization variants
  │    numbers/{gu,hi,en}.py  "saadi chaar so" → 450, "દોઢ સો" → 150, "dhai hazaar" → 2500
  │    lexicon.py ........... products + units + aliases in 3 scripts (tel/તેલ/तेल → oil; peti/box/dabba)
  │    match.py ............. customer + product fuzzy match, with ambiguity, never a silent pick
  │    rules_parser.py ...... keyless extraction → ExtractionResult
  │    llm_parser.py ........ Bedrock (Claude) tool-use → the SAME ExtractionResult schema
  │    draft_builder.py ..... ExtractionResult + prices → Draft (amounts computed in code)
  │    dialog.py ............ DETERMINISTIC: decides clarify / confirm / answer. The LLM never does
  │    replies.py ........... reply strings gu / hi / en, picked by session language
  ├─ ledger/ ................ A owns. Money math and storage. No language code here
  │    repo.py .............. single-table DynamoDB access (local or AWS, same code)
  │    commit.py ............ balance + stock + day totals + entry in one transaction
  │    totals.py ............ day summary from entries
  │    seed.py .............. seeds the demo shop on first start (idempotent)
  └─ providers/router.py .... ordered chains per capability, key-aware, health, fallback, call log
       stt/{wispr,browser}   llm/{bedrock,rules}   tts/{polly,browser}   share/{whatsapp,link}
DynamoDB Local (8000, internal only)
```

Five rules that keep it demo-proof:

1. **Nothing is written to the ledger without a confirmed draft.** `parse_utterance` cannot write.
   `commit_transaction` refuses a draft that has `missing` or `uncertain` fields, or no confirmation.
2. **The money math is code.** The LLM returns quantities, names and stated amounts. `draft_builder.py`
   multiplies qty × rate from the price list. The model never produces a total or a balance.
3. **The dialog is code.** The LLM classifies and extracts. `dialog.py` decides whether to ask, confirm or
   answer. Same input → same question → reproducible demo.
4. **Every capability has a chain ending in a keyless implementation.** No key, no network, still works.
5. **Money is integer paise; quantities are integer base units** (grams, ml, pieces). Display formatting
   (₹4,500, "2 peti") is a separate step. No floats anywhere in `ledger/`.

---

## 5. Data — single-table DynamoDB

Same table in DynamoDB Local and in AWS. Table name `khata`. On-demand capacity in AWS.

| PK | SK | Item | Key attributes |
|---|---|---|---|
| `SHOP#demo` | `PROFILE` | shop | name, language, `lowStockDefault` |
| `SHOP#demo` | `CUST#<id>` | customer | name, `aliases[]`, phone, `balancePaise`, `version` |
| `SHOP#demo` | `PROD#<id>` | product | name, `aliases[]` (3 scripts), unit, `packUnits{peti: 15000ml}`, `pricePaise`, `stockBase`, `lowStockAt`, `version` |
| `SHOP#demo` | `TXN#<isoTs>#<id>` | entry | type, customerId, `items[]`, `cashPaise`, `creditPaise`, mode, `rawText`, `language`, `confirmText`, `source` (voice/typed), `hash`, `reversesId?` |
| `SHOP#demo` | `DAY#<yyyy-mm-dd>` | day totals | `cashPaise`, `upiPaise`, `creditGivenPaise`, `creditCollectedPaise`, `txnCount`, `corrections` |
| `SHOP#demo` | `DRAFT#<id>` | draft | the Draft JSON, `ttl` = now + 15 min |
| `SHOP#demo` | `DEDUP#<hash>` | idempotency | `ttl` = now + 60 s |

GSI1: `GSI1PK = CUST#<id>`, `GSI1SK = TXN#<isoTs>` → a customer's history in one query.

**Commit = one `TransactWriteItems`:** put entry, update customer balance (condition: `version` unchanged),
update each product stock (condition: `version` unchanged), update day totals, put dedup item (condition:
not exists). Any condition fails → nothing is written → the app says "Farithi try karo" and keeps the draft.

`hash` = sha256(shopId + customerId + items + amounts + minute). Same sentence twice inside 60 s is refused
with "Aa entry hamna j save thai chhe" — the double-tap and the echo-from-speaker protection.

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

`parser` is `rules` or `bedrock` and is **shown on the confirm card**. Rules mode is labelled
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

Order of checks after each utterance — **this order is code and never changes:**

1. **Empty or noise.** Transcript blank, < 2 meaningful tokens, or STT confidence < 0.5 →
   "Maaf karjo, awaaj barabar sambhlayo nathi. Farithi bolo." Never parse it.
2. **Global intent** (confirm / reject / correct / repeat / cancel / undo) → handle and stop.
3. **Extract** (Bedrock if keyed, else rules).
4. **Missing fields** → ask for the first one only. One question per turn.
   "Ramesh ne udhaar aapyu" → "Ramesh bhai ne kai item ane ketli quantity aapi?"
5. **Ambiguous customer** (two "Ramesh") → "Ramesh Patel ke Ramesh Shah?" Never pick silently.
6. **Unknown customer** → "Navo customer 'Kiran bhai' banavu?" A new customer needs its own yes.
7. **Uncertain amount** (number-word parse disagreement, STT confidence < 0.8 on the number token, or the
   amount differs from qty × rate by > 10%) → highlight the field + "Tame ₹450 kidhu ke ₹850?"
8. **Stock would go below zero** → warn, allow: "Stock ma 1 j peti chhe. Chhata save karu?"
9. **All clear** → CONFIRM with the full read-back and the balance after.

Max 2 clarification retries per field; then the card opens that field for typing.

### 6.4 Numbers, units and words — the part that wins or loses the demo

- Digits: ASCII, Gujarati (૦–૯), Devanagari (०–९).
- Number words in gu/hi/en and romanized: `so/सौ/સો`, `hazaar/hajar/હજાર/हज़ार`, `lakh/લાખ/लाख`,
  `saadi` (+½ multiplier start: saadi chaar so = 450), `savaa` (+¼), `paune` (−¼), `dodh/દોઢ` (1.5),
  `adhi/dhai/અઢી/ढाई` (2.5), "four fifty" = 450.
- Units and packs: `peti/box/khokho/carton`, `bori/bag/thelo`, `kilo/kg/kilo`, `gram`, `litre`, `packet`,
  `dabba`, `nang/piece`. Pack size per product lives in the product item (`packUnits`), not in the parser.
  Unknown pack size → ask once, store it ("1 bori chokha ketla kilo?" → 25 → saved).
- Payment mode: `cash/rokda/રોકડા/नकद` → cash; `GPay/PhonePe/Paytm/UPI/online` → upi.
- Direction words: `jama/aapya/aavya/malya/payment` → payment in; `udhaar/credit/baaki ma/khate` → credit.
- **Known ambiguity, keep it visible:** "Ramesh bhai **ne** 450 cash aapya" literally means "gave Ramesh
  ₹450". The submitted Prompt reads it as *Ramesh paid ₹450*. Rules parser follows the Prompt. The confirm
  card states the direction in words ("Ramesh bhai pase thi ₹450 malya") so the shopkeeper catches a
  wrong reading with one "na". This is a good 10 seconds in the video, not a bug to hide.

### 6.5 Language policy

- Detect per utterance: script (Gujarati / Devanagari / Latin) + a small word list for romanized Gujarati
  vs Hindi ("chhe, nu, ne, aapya" → gu; "hai, ka, ko, diya" → hi).
- Reply in the language of the last **full sentence**. A short answer ("haan", "450", a name) does not
  change the language.
- Romanized input gets a romanized reply; script input gets a script reply. TTS uses the matching voice.

---

## 7. What makes a save trustworthy (code-enforced checklist)

`commit_transaction` refuses unless every item passes. Each refusal has a spoken reason.

- [ ] draft exists, not expired (15 min), belongs to this shop
- [ ] `missing` is empty and `uncertain` is empty
- [ ] a confirmation exists: spoken/typed "haan"-class word or the Save tap, **after** the last draft change
- [ ] every line amount = qty × rate, recomputed server-side (the browser's numbers are never trusted)
- [ ] the dedup hash is new (60 s window)
- [ ] versions of the customer and products are unchanged since the draft (no lost update)
- [ ] the entry stores `rawText`, `confirmText`, language, source and parser — the audit trail

After the write, the reply reads from **the stored result**, not from the draft:
"Save thai gayu. Ramesh bhai nu baaki ₹4,500."

---

## 8. Keyless mode = the full demo (the rule that decides the winner)

| Capability | With keys | **With zero keys (what judges see)** |
|---|---|---|
| Speech in | Wispr Flow API | **browser `webkitSpeechRecognition`** at `gu-IN` / `hi-IN` / `en-IN` (language chip) — Chrome, no key |
| Understanding | Bedrock (Claude) tool-use → same schema | **rule parser** — strong here, because the vocabulary is small: 6 products, ~40 unit/direction words, the shop's own customer list |
| Money math | identical | **identical — code** |
| Storage | AWS DynamoDB | **DynamoDB Local in compose — same table, same code** |
| Speech out | Amazon Polly | **browser `speechSynthesis`** (hi-IN voice reads romanized Gujarati acceptably; gu-IN where installed) |
| Share statement | WhatsApp Cloud API send | **share link + printable page + `wa.me` deep link** with the text pre-filled — the user taps send |
| Auth | Cognito phone OTP | **single demo shop, no login** |

A **Setup status** panel (Report tab footer + `/api/status`) lists each capability and its active source:
`Key set` / `Offline` / `key not set`. Keys never appear in the response.

> **The whole hero path — speak or type a code-mixed sentence → extract → clarify → confirm → atomic save →
> spoken result → day summary — has zero key dependencies.** Keys only make the voice and parsing better.
> Say that sentence in the video and the deck.

**Verify on day 1, not later:** Wispr Flow's API access, its auth, and whether it accepts Gujarati.
If it is not available to us by 30 Nov 12:00, ship browser speech as the only STT and say so. Model IDs
(Bedrock Claude, Polly voices) come from the AWS console when Block 4 starts — **never guessed in code**.

---

## 9. Safety and trust guardrails

1. **No money movement.** We record payments. We never initiate, request or collect a payment.
2. **Never guess financial information.** Uncertain → ask. Ambiguous → ask. Missing → ask.
3. **Nothing is saved without confirmation**, stored with timestamp, language, raw transcript and the
   confirmation words.
4. **Never delete an entry.** Undo writes a reversing entry linked by `reversesId`. The history stays
   provable — that is the whole point of replacing the notebook.
5. **Customer phone numbers** are masked in logs (`98XXXXXX10`) and never sent to the LLM. The LLM sees
   names and products only.
6. **The share link is read-only**, signed, expires in 7 days, shows one customer's statement only.
7. **No credit advice.** "Ramesh ne udhaar aapu ke nahi?" → "Aa nirnay tamaro chhe. Ramesh bhai nu baaki
   ₹4,500 chhe, chhelli payment 3 divas pehla." Facts, no recommendation.
8. `.env` in `.gitignore` from commit 1; gitleaks pre-commit hook; keys never in `/api/status` or logs.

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
  docs/aws-deploy.md            # optional: SAM template + Amplify hosting steps (live link)
  backend/
    requirements.txt            # all versions pinned
    Dockerfile
    local/api_gateway.py        # FastAPI → Lambda event adapter (local only)
    handlers/*.py               # one Lambda per file (§4)
    understand/**               # B
    ledger/**                   # A
    providers/**                # A
    contracts/models.py         # Pydantic models of §5 and §6 — frozen in Block 1
    fixtures/                   # seed.json, utterances.json (the 40-sentence test set)
    tests/
  infra/template.yaml           # SAM: the same handlers + the same table (optional deploy)
  frontend/
    src/pages/{Bolo,Aaj,Khata,Stock,Report,Statement}.tsx
    src/components/{MicButton,ConfirmCard,FieldChip,Transcript,TabBar,SetupStatus,LowStockBadge}.tsx
    src/voice/{browserStt,browserTts,player,silence}.ts
    src/i18n/{gu,hi,en}.json
  nginx/nginx.conf              # :8080, serve build, proxy /api
```

---

## 11. Milestones → blocks (29 Nov afternoon → 30 Nov 23:59 IST)

Hard rule: **`docker compose up --build` from a fresh clone in a clean folder must pass at the end of every
block.** Not at the end — at the end of *each one*.

| Block | Time (IST) | End state |
|---|---|---|
| **1** 🔴 | 29 Nov 15:00–19:00 | App starts on 8080. DynamoDB Local seeded. Contracts frozen. Number parser + lexicon pass tests. Tabs render. |
| **2** 🔴 | 29 Nov 20:00–24:00 | **Typed hero sentence → confirm card → save → balance 4,500, oil 18.** Persists after refresh and after `docker compose restart`. |
| **3** 🔴 | 30 Nov 08:00–12:00 | Browser voice in and out. Clarify (missing / uncertain / ambiguous). Queries + day summary. All 10 Prompt scenarios pass. **Cut line — submittable.** |
| **4** 🟠 | 30 Nov 13:00–17:00 | Provider router + Bedrock / Polly / Wispr behind it. Undo. Share statement. Correction-rate counter. |
| **5** 🟡 | 30 Nov 17:00–20:00 | Polish at 360 px, noise tests, 40-sentence accuracy run, fresh clone on another machine. **Freeze 20:00.** |
| **6** 🔴 | 30 Nov 20:00–23:00 | Submission: video, deck PDF, README screenshots, submit by **23:00**. Not in the work orders (see team-setup). |

**The money shot for the video:** the shopkeeper says the Ramesh sentence with a fan running; the confirm
card appears with each field as a chip; "haan"; the Khata tab shows ₹1,250 → ₹4,500 and the Stock tab shows
oil 20 → 18. Build that view in Block 2 — everything else is plumbing around it.

---

## 12. Acceptance criteria (test these, don't assume them)

**Gate (the judges' exact path):** fresh clone, no `.env`, no AWS credentials, `docker compose up --build`,
`http://localhost:8080` → Bolo tab → type the Ramesh sentence → confirm card → Save → balance ₹4,500, oil 18
→ refresh → still there → Setup status shows "key not set" for Wispr / Bedrock / Polly and nothing crashes.

**The 10 Prompt scenarios (each is an automated test against the handlers, and a manual check in the UI):**

1. Cash payment: "Amit bhai e 1000 jama karavya" → Amit ₹2,100 → ₹1,100
2. Credit sale: "Mohan ne 2 box biscuit credit par aapya" → asks pack size once if unknown, then saves
3. Mixed: the Ramesh sentence → ₹4,500, oil 18
4. Balance query: "Ramesh bhai nu ketlu baaki chhe?" → "₹4,500" spoken + card, no write
5. Partial payment: "Ramesh e 500 aapya" → ₹4,000, read back as "₹500 jama, baaki ₹4,000"
6. Day totals: "Aaj no total hisaab bataavo" → cash, UPI, credit given, credit collected, count — match the
   entries exactly
7. Inventory: any sale reduces stock; restock "10 bori chokha aavya" increases it; low-stock badge at threshold
8. Unclear speech: blank / noise transcript → repeat prompt, **no draft created**
9. Code-mixed: the 40-sentence set in `fixtures/utterances.json` (gu-Latn, gu script, hi, en, mixed) —
   rules parser ≥ 85% exact-draft match, Bedrock ≥ 95%
10. Recover before save: "na, 850 hata" on the confirm card changes only the amount and re-confirms

**Plus:**
- the same sentence committed twice within 60 s → second is refused
- two "Ramesh" customers → the app asks which one, never picks
- undo within 5 min → reversing entry, history shows both, balance restored
- no float in `ledger/` (a test greps for it)
- `pytest` green: numbers, lexicon, match, rules parser, draft builder, dialog order, commit atomicity

---

## 13. The two documents the judges actually read

### `docs/demo-video-script.md` (≤3:00)

| time | shot | spoken (English VO over Gujarati UI) |
|---|---|---|
| 0:00–0:20 | a worn khata notebook, a smudged total, then the counter rush | "Every night, a kirana owner spends 45 minutes making this add up. One smudge, and ₹2,000 of udhaar can't be proved." |
| 0:20–0:30 | `docker compose up` → `localhost:8080` | "One command, no API keys, no AWS account. This is what you'll run." |
| 0:30–1:05 | the Ramesh sentence, spoken with background noise → confirm card | "One sentence, Gujarati and Hindi mixed. It finds the customer, the cash, and the two cartons of oil — and works out ₹3,700 itself." |
| 1:05–1:25 | "haan" → Khata ₹1,250 → ₹4,500, Stock 20 → 18 | "Nothing is saved until he says yes. Then the balance, the cash and the stock update together." |
| 1:25–1:50 | "Ramesh ne udhaar aapyu" → "kai item ane ketli quantity?" ; "Tame ₹450 kidhu ke ₹850?" | "If anything is missing or unclear, it asks. It never guesses a number." |
| 1:50–2:10 | "na, 850 hata" → only the amount changes | "A wrong word is fixed by voice, one field at a time." |
| 2:10–2:35 | "Aaj no total hisaab bataavo" → spoken summary + Report tab | "At closing time, the day adds itself up — out loud." |
| 2:35–2:50 | share statement → WhatsApp preview | "And Ramesh gets a statement on WhatsApp. Proof of dues, without the argument." |
| 2:50–3:00 | Setup status: Bedrock / Polly / Wispr "key not set" | "Every AI part has an offline fallback. The ledger itself never depends on one." |

### `docs/pitch-deck.md` → export to PDF, text-first, the judges' four headings

1. **Problem & solution** — reuse the submitted Idea text. The notebook has no totals, no search, no backup;
   typing mid-rush is unrealistic; speaking one sentence is not.
2. **Who it's for & how many** — the Impact numbers (12–13 million kirana stores, "to verify").
3. **What it depends on, and what if it breaks** — the strongest slide, and true here: speech = Wispr ↔
   **browser speech**; understanding = Bedrock ↔ **rule parser** (small vocabulary makes it sufficient);
   storage = AWS DynamoDB ↔ **DynamoDB Local, same code**; speech out = Polly ↔ **browser TTS**; money math
   = **code, no dependency**. Then the real risks, named: code-mixed ASR in a noisy shop is unproven on our
   data; similar names; local unit words; trust takes weeks to earn.
4. **Launch plan** — the Impact pilot: 100 kirana shops in Gujarat for 3 months; FMCG distributors and
   wholesalers as the channel (their retailers' udhaar is their risk too); the correction-rate counter as
   the accuracy signal from day 1.

---

## 14. What we change from our own earlier architecture, in one list

1. **Keep Lambda + DynamoDB, run them locally.** Lambda-shaped handlers behind a local API Gateway adapter,
   DynamoDB Local in compose. AWS becomes the deploy target, not a dependency. (§2 — the big one.)
2. **Parse both scripts.** Speech gives Gujarati script; typing gives romanized. One normalizer, both paths.
3. **Money math out of the model.** The LLM returns qty and names; code computes ₹3,700.
4. **The dialog order is code** (§6.3). Missing → ambiguous → uncertain → confirm, always in that order.
5. **Integer paise, integer base units.** No floats in the ledger.
6. **Never delete; reverse.** Undo is a new entry. The history is the product.
7. **Dedup at 60 s in the table, not in the browser.** Double taps and speaker echo both happen.
8. **Show the parser.** "Demo parser (no AI key)" on the card when rules ran — honesty the Prompt promised.
9. **Build the typed hero path before voice.** If voice fails on demo day, typing still shows the product.
10. **Reserve 20:00–23:00 on 30 Nov for submission.** Feature freeze. The most common way good builds fail.

---

## 15. What the team needs before Block 1

**Essential**
1. Create the public GitHub repo `hands-free-khata` and add the three persons.
2. Docker Desktop on each machine. Pull `amazon/dynamodb-local` once now (it is large).
3. Confirm the three roles in [docs/work-orders.md](docs/work-orders.md) §3.

**Helpful**
4. 10 real sentences each, spoken the way a shopkeeper says them, in your own accent — typed into
   `reference/utterances-raw.txt`. This becomes the 40-sentence test set (task B1.6).
5. A real shop's 10 most common products with their unit words. Better aliases beat a better model.
6. Wispr Flow API access (a key and the docs URL), Bedrock model access in one AWS region, Polly in the same
   region — **only** for the video. Never commit them; the judges' run uses none.
7. Whether you want the optional live link (changes how much of 30 Nov afternoon goes to AWS).
