# Work Orders — Hands-Free Khata

Written in ASD-STE100 Simplified Technical English.
Read [PLAN.md](../PLAN.md) for the design. This document tells each person what to do.
Each task has its own file in [docs/tasks/](tasks/README.md).

**Revision 2.** FastAPI is the backend. DynamoDB Local is the database. OpenAI does speech-to-text and extraction.
The browser does the keyless speech in, all speech out and the share link.
Lambda, API Gateway, Bedrock, Polly, Wispr Flow, Cognito, Amplify and the WhatsApp API are removed.

**Scope of this document: development of the application only.**
The video, the pitch deck and the documents are not in these work orders.
The hackathon rules still ask for a video and a deck. Somebody must do that work outside this plan.
PLAN.md section 13 keeps the shot list and the deck headings for that person.

**Submission date: 30 November, 23:59 IST. Code freeze: 30 November, 20:00 IST.**

---

## 1 Purpose

This document divides the development work between three persons.
Each person works alone on their own files.
No two persons change the same file.
The contracts in section 5 connect the three parts.

**Load: Person A has 26 tasks. Person B has 27 tasks. Person C has 26 tasks. Each person has 5 work blocks.**

---

## 2 Language rule

Write all internal text in Simplified Technical English.
Internal text includes: commit messages, code comments, task notes and agent instructions.
Use these rules:

1. Write one instruction in one sentence.
2. Use a maximum of 20 words in an instruction sentence.
3. Use the active voice. Write "Person A writes the test". Do not write "The test is written".
4. Use the imperative for instructions. Write "Run the test".
5. Use the simple present tense.
6. Use one word for one meaning. Do not use synonyms.
7. Use "make sure" and not "ensure". Use "about" and not "approximately".
8. Write a maximum of 6 sentences in one paragraph.

User text in the application is different.
The application speaks Gujarati, Hindi and English to the shopkeeper, in script and in romanized form.
The STE rule does not apply to that text.

---

## 3 Roles

The split uses three areas. Each area has one clear border.

| Person | Area | The rule for the border |
|---|---|---|
| **A** | Platform, ledger and providers | A owns all server code that stores data or calls an outside service, including OpenAI. |
| **B** | Understanding engine | B owns all code that decides what a sentence means and what to say next. |
| **C** | Browser application | C owns all code that the shopkeeper sees or hears. |

Person A has the highest risk: Docker, DynamoDB Local, the atomic commit and the OpenAI calls. Person A starts first.
Person B writes the most logic. Person B needs little from the other persons in Block 1.
Person C owns the integration test. Person C runs the fresh-clone test in Blocks 2 and 5.

---

## 4 Rules for all persons

1. Commit your work every 45 minutes. Use a clear message.
2. Push to your own branch. Open a pull request into `main`.
3. Never commit a key. The value `dummy` for the AWS variables in compose is not a key.
4. Never put a real customer name or a real phone number in a fixture. Never commit audio.
5. Put team material in `reference/`. Git ignores this folder.
6. The application must start with no `.env` file, no OpenAI key and no AWS account. Do not break this rule.
7. If a part needs a key, show the text "key not set". Use the keyless provider. Do not stop the application.
8. Run `pytest` before you push. All tests must pass with no key. Mock OpenAI in the unit tests.
9. If you block another person, tell the team at once. Do not wait for the sync point.
10. Do not change a file that another person owns. Ask that person.
11. Do not change a contract in section 5 after 29 November, 19:00.
12. Do not start a backlog task from section 13 before Block 5 is done.

---

## 5 Contracts — freeze these first

Person A writes these models in task A1.1. The team then freezes them.
Person B and Person C write code against these contracts.
This step lets the three persons work at the same time.

### 5.1 Fixture #1 — the hero entry

PLAN.md section 6.2 shows the draft for the Ramesh sentence.
Ramesh Bhai: ₹1,250 − ₹450 + ₹3,700 = ₹4,500. Oil: 20 − 2 = 18 peti.
Person B and Person C use this fixture until the real routes work.
The fixture makes nobody wait.

### 5.2 Value types

Use these types only. Do not add a new type without a team decision.

| Type | Canonical value | Example |
|---|---|---|
| `paise` | integer | `45000` for ₹450 |
| `qty` | integer, in the unit that the line names | `2` with `unit: "peti"` |
| `base_units` | integer: grams, ml or pieces | `15000` ml in one peti of oil |
| `customer_id` | string, `c_` prefix | `"c_ramesh"` |
| `product_id` | string, `p_` prefix | `"p_oil"` |
| `mode` | `cash` or `upi` | `"cash"` |
| `intent` | one of the 8 intents in PLAN.md section 3 | `"mixed"` |
| `language` | `gu-Gujr`, `gu-Latn`, `hi` or `en` | `"gu-Latn"` |
| `parser` | `rules` or `openai` | `"rules"` |
| `stt_provider` | `openai`, `browser` or `typed` | `"openai"` |
| `confidence` | number from 0 to 1, or `null` | `0.91` |
| `timestamp` | ISO 8601 with `+05:30` | `"2026-11-29T18:04:11+05:30"` |

`confidence` is the only float in a contract. No float for money or quantity. No float in `backend/app/ledger/`.

### 5.3 REST endpoints

All routes are FastAPI routes under `/api`. nginx proxies `/api` from port 8080 to the backend.

| Method | Path | Returns | Owner |
|---|---|---|---|
| GET | `/api/health` | `{"ok": true}` | A |
| GET | `/api/status` | each capability, its active provider and "key set" or "key not set" | A |
| POST | `/api/transcribe` | `TranscribeResponse` (section 5.4). Body: `multipart/form-data` with `audio` and `language_hint` | A |
| POST | `/api/turn` | one turn from text: `TurnResponse` | B |
| POST | `/api/drafts/{id}/edit` | the changed draft: `TurnResponse` | B |
| POST | `/api/commit` | the stored entry and the new values | A |
| POST | `/api/undo` | the reversing entry | A |
| GET | `/api/customers` | customers with balances | A |
| GET | `/api/customers/{id}/entries` | the history of one customer | A |
| GET | `/api/products` | products with stock and the `low` flag | A |
| GET | `/api/summary/today` | the day totals and the entries of the day | A |
| POST | `/api/share/{customer_id}` | the statement link, the statement text and the `wa.me` link | A |
| GET | `/api/s/{token}` | the read-only statement | A |
| GET | `/api/admin/log` | the last 100 provider calls and stage times | A |

There is no `/api/speak`. The browser speaks each reply with `speechSynthesis`.

### 5.4 The transcribe response

Person A owns this shape. Person C sends the audio and reads the response.

```json
// POST /api/transcribe — with a key
{"text": "રમેશભાઈ ને 450 રૂપિયા cash આપ્યા અને 2 પેટી તેલ ઉધાર લીધું",
 "language": "gu", "confidence": 0.91, "low_confidence_tokens": ["450"],
 "provider": "openai", "use_browser": false, "reason": null}
```
```json
// POST /api/transcribe — with no key, or after an OpenAI error
{"text": null, "language": null, "confidence": null, "low_confidence_tokens": [],
 "provider": "browser", "use_browser": true, "reason": "key_not_set"}
```

`reason` is one of: `key_not_set`, `timeout`, `provider_error`, `audio_too_large`.
The text keeps the script that the model wrote. The backend does not translate it.

### 5.5 The turn request and the turn response

Person B owns this shape. Person C sends and reads it.

```json
// POST /api/turn
{"text": "Ramesh bhai ne 450 rupiya cash aapya ane 2 peti tel udhaar lidhu",
 "language_hint": "gu-IN", "source": "voice", "stt_provider": "openai",
 "stt_confidence": 0.91, "low_confidence_tokens": [], "draft_id": null}
```
```json
// response
{
  "action": "confirm",
  "language": "gu-Latn",
  "say": "Ramesh bhai, ₹450 cash jama, 2 peti tel udhaar, ₹3,700. Baaki ₹4,500 thase. Sahi chhe?",
  "draft": { "...": "the Draft of PLAN.md section 6.2" },
  "ask_field": null,
  "candidates": [],
  "answer": null,
  "entry": null,
  "error": null
}
```

`action` is one of: `repeat`, `ask`, `choose`, `new_customer`, `confirm`, `saved`, `answer`,
`open_field_for_typing`, `cancelled`, `undone`.

### 5.6 The commit call — the border between B and A

Person B calls one function. Person A writes it.

```python
# backend/app/ledger/commit.py — owned by A
def commit(draft: Draft, confirm_text: str, source: str) -> Entry: ...
# raises MissingFieldsError, NotConfirmedError, DuplicateError, ConflictError
```

Person B does not write to the table. Person B calls `commit` and the query functions in `ledger/repo.py` and `ledger/totals.py`.
Person A does not read the dialog. Person A checks the draft and writes it, or refuses with a code.

### 5.7 The LLM call — the second border between B and A

```python
# backend/app/providers/llm/openai.py — owned by A
def extract_structured(system: str, user: str, schema: type[BaseModel]) -> BaseModel: ...
# strict structured outputs; raises ProviderError on a timeout, a refusal, an API error or invalid output
```

Person B writes the prompt and the schema model. Person A writes the call, the timeout and the fallback.
The model returns names, quantities, units, stated amounts and the intent. It never returns a total or a decision.

### 5.8 Environment variables — all optional

`.env.example` has exactly these lines. The application starts with none of them.

```env
# OpenAI
OPENAI_API_KEY=
OPENAI_TRANSCRIPTION_MODEL=
OPENAI_LLM_MODEL=

# AI provider configuration
STT_CHAIN=openai,browser
LLM_CHAIN=openai,rules
TTS_CHAIN=browser

# Storage
DYNAMODB_ENDPOINT=http://dynamodb:8000
TABLE_NAME=khata
AWS_REGION=ap-south-1
AWS_ACCESS_KEY_ID=dummy
AWS_SECRET_ACCESS_KEY=dummy

# Application
SHOP_TIMEZONE=Asia/Kolkata
PORT=8080
```

An empty model variable means "use the default in `config.py`". Tasks A3.3 and A3.4 set these defaults from an evaluation.
The AWS values are dummy values for DynamoDB Local. They are not secrets. No AWS account is needed.
The provider timeouts and the share secret are not environment variables. `config.py` and the `PROFILE` item keep them.

---

## 6 Work order — Platform, ledger and providers — 26 tasks

Your part decides if the data is correct and if the application starts. Start now. A1.1 is first.
You also own each call to OpenAI. The key stays in the backend.

### Block 1 — 29 Nov, 15:00–19:00 IST (7 tasks)

| ID | Task | Depends on | Done test |
|---|---|---|---|
| [A1.1](tasks/A1.1.md) | Write the contracts as Pydantic models. | — | `pytest` imports each model. Fixture #1 from PLAN.md section 6.2 validates with no error. |
| [A1.2](tasks/A1.2.md) | Write docker-compose.yml, the Dockerfiles and nginx.conf. | — | A fresh clone starts with `docker compose up --build`. `http://localhost:8080` shows the application. |
| [A1.3](tasks/A1.3.md) | Write the FastAPI application, the configuration and the status routes. | [A1.1](tasks/A1.1.md) | The browser shows JSON at `/api/health` and at `/api/status`. With no `.env`, the status shows `browser`, `rules` and `browser`. |
| [A1.4](tasks/A1.4.md) | Write the table setup and the seed step. | [A1.1](tasks/A1.1.md), [A1.2](tasks/A1.2.md) | After the first start, `list_customers()` returns 4 customers. A second start does not add duplicates. |
| [A1.5](tasks/A1.5.md) | Write .env.example, .gitignore and the secret scan config. | — | The application starts with no `.env` file. `gitleaks protect --staged` gives no finding. |
| [A1.6](tasks/A1.6.md) | Write the customer and product routes. | [A1.4](tasks/A1.4.md) | `GET /api/customers/c_ramesh/entries` returns 5 seed entries in date order. |
| [A1.7](tasks/A1.7.md) | Tell the team that the contracts are ready. | [A1.1](tasks/A1.1.md), [A1.3](tasks/A1.3.md), [A1.4](tasks/A1.4.md) | Person B and Person C confirm that they can import or read the contracts. |

### Block 2 — 29 Nov, 20:00–24:00 IST (7 tasks)

| ID | Task | Depends on | Done test |
|---|---|---|---|
| [A2.1](tasks/A2.1.md) | Write the atomic commit. | [A1.4](tasks/A1.4.md) | Fixture #1 commits. Ramesh Bhai shows 450000 paise. Oil shows 18 peti. |
| [A2.2](tasks/A2.2.md) | Add the 60-second duplicate block. | [A2.1](tasks/A2.1.md) | The same draft committed two times within 60 seconds fails on the second time with `DuplicateError`. |
| [A2.3](tasks/A2.3.md) | Write the commit route. | [A2.1](tasks/A2.1.md), [A2.2](tasks/A2.2.md), [A2.4](tasks/A2.4.md) | A draft with a `missing` field gives HTTP 409 and the reason `missing_fields`. |
| [A2.4](tasks/A2.4.md) | Add draft storage with expiry. | [A1.4](tasks/A1.4.md) | A draft older than 15 minutes is not found. |
| [A2.5](tasks/A2.5.md) | Add the restock path and the low-stock flag. | [A2.1](tasks/A2.1.md) | "10 bori chokha aavya" with 25 kg for each bori adds 250 kg to rice. |
| [A2.6](tasks/A2.6.md) | Test that a failed commit writes nothing. | [A2.1](tasks/A2.1.md) | `ConflictError` is raised. No item changed. |
| [A2.7](tasks/A2.7.md) | Test that the data stays after a restart. | [A2.3](tasks/A2.3.md) | The balance is still 450000 paise after the restart and after `down` and `up`. |

### Block 3 — 30 Nov, 08:00–12:00 IST (5 tasks)

| ID | Task | Depends on | Done test |
|---|---|---|---|
| [A3.1](tasks/A3.1.md) | Write the provider router. | [A1.3](tasks/A1.3.md) | With no key, `/api/status` shows `browser`, `rules` and `browser`. With a fake key and no network, a turn falls back to `rules`. |
| [A3.2](tasks/A3.2.md) | Write the OpenAI transcription client and the transcribe route. | [A3.1](tasks/A3.1.md) | With a key, a recorded Ramesh sentence gives text. With no key, the route returns `use_browser` and HTTP 200. |
| [A3.3](tasks/A3.3.md) | Evaluate the transcription models for Gujarati, Hindi and Hinglish. | [A3.2](tasks/A3.2.md), [B2.1](tasks/B2.1.md) | `docs/stt-eval.md` has one row for each model and each setting. `config.py` names one default model and links to the table. |
| [A3.4](tasks/A3.4.md) | Write the OpenAI structured-output client. | [A3.1](tasks/A3.1.md) | With a key, a test call returns a model that validates. With no key, the router uses `rules`. |
| [A3.5](tasks/A3.5.md) | Mask phone numbers and check for key leaks. | [A3.1](tasks/A3.1.md) | The fake key value does not appear in any response, log line or frontend file. |

### Block 4 — 30 Nov, 13:00–17:00 IST (4 tasks)

| ID | Task | Depends on | Done test |
|---|---|---|---|
| [A4.1](tasks/A4.1.md) | Write the day totals and the summary route. | [A2.1](tasks/A2.1.md) | After 3 test entries, the totals equal the sum of the entries. |
| [A4.2](tasks/A4.2.md) | Write the undo route. | [A2.1](tasks/A2.1.md) | After an undo, the balance and the stock are the values from before. The history shows both entries. |
| [A4.3](tasks/A4.3.md) | Write the statement share route. | [A1.6](tasks/A1.6.md) | The link opens a statement. A changed token gives HTTP 403. |
| [A4.4](tasks/A4.4.md) | Add the correction-rate counter. | [A2.1](tasks/A2.1.md) | After 4 commits with 1 correction, the summary shows 75%. |

### Block 5 — 30 Nov, 17:00–20:00 IST (freeze at 20:00) (3 tasks)

| ID | Task | Depends on | Done test |
|---|---|---|---|
| [A5.1](tasks/A5.1.md) | Add the provider call log and the stage times. | [A3.1](tasks/A3.1.md) | After one turn, the log shows the provider and three times. |
| [A5.2](tasks/A5.2.md) | Add the no-float test for the ledger. | [A2.1](tasks/A2.1.md) | The test passes. A test file with `float(` makes it fail. |
| [A5.3](tasks/A5.3.md) | Fix each defect in your area. | — | No high defect stays open in Person A's files. |

---

## 7 Work order — Understanding engine — 27 tasks

You own every decision about what a sentence means and what the assistant says next.
Start with the normalizer, the numbers and the lexicon. They need nothing from Person A.

### Block 1 — 29 Nov, 15:00–19:00 IST (6 tasks)

| ID | Task | Depends on | Done test |
|---|---|---|---|
| [B1.1](tasks/B1.1.md) | Write the text normalizer. | — | `"રમેશભાઈએ ૪૫૦ આપ્યા"` gives the tokens of `"ramesh bhai e 450 aapya"` and script `gu`. |
| [B1.2](tasks/B1.2.md) | Write the number parsers for gu, hi and en. | [B1.1](tasks/B1.1.md) | `saadi chaar so` gives 450. `dodh hazaar` gives 1500. `ढाई सौ` gives 250. |
| [B1.3](tasks/B1.3.md) | Write the number parser tests. | [B1.2](tasks/B1.2.md) | `pytest backend/app/tests/test_numbers.py` passes. |
| [B1.4](tasks/B1.4.md) | Write the product, unit and direction lexicon. | — | `lookup("તેલ")` and `lookup("tel")` both give `p_oil`. |
| [B1.5](tasks/B1.5.md) | Write the customer and product matcher. | [B1.1](tasks/B1.1.md) | `Ramesh` with two Ramesh customers gives `ambiguous` and two candidates. |
| [B1.6](tasks/B1.6.md) | Write the 40-sentence test set. | — | The file validates against the `ExtractionResult` schema from A1.1. |

### Block 2 — 29 Nov, 20:00–24:00 IST (7 tasks)

| ID | Task | Depends on | Done test |
|---|---|---|---|
| [B2.1](tasks/B2.1.md) | Write the rule parser. | [B1.2](tasks/B1.2.md), [B1.4](tasks/B1.4.md), [B1.5](tasks/B1.5.md) | The Ramesh sentence gives the `ExtractionResult` of PLAN.md section 6.1. |
| [B2.2](tasks/B2.2.md) | Write the draft builder. | [B2.1](tasks/B2.1.md), [A1.4](tasks/A1.4.md) | Fixture #1 gives `balance_after_paise = 450000` and oil 20 to 18. |
| [B2.3](tasks/B2.3.md) | Write the dialog order. | [B2.2](tasks/B2.2.md) | "Ramesh ne udhaar aapyu" gives `ask(items)`. An empty transcript gives `repeat` and no draft. |
| [B2.4](tasks/B2.4.md) | Write the reply strings. | — | `confirm` for fixture #1 gives "Ramesh bhai, ₹450 cash jama, 2 peti tel udhaar, ₹3,700. Baaki ₹4,500 thase. Sahi chhe?" |
| [B2.5](tasks/B2.5.md) | Write the turn route. | [B2.3](tasks/B2.3.md), [B2.4](tasks/B2.4.md), [A2.4](tasks/A2.4.md) | `POST /api/turn` with the Ramesh sentence returns a `confirm` action and the draft. |
| [B2.6](tasks/B2.6.md) | Add the global intents. | [B2.3](tasks/B2.3.md), [A2.1](tasks/A2.1.md) | "હા", "हाँ" and "yes" all commit the open draft. |
| [B2.7](tasks/B2.7.md) | Test the typed hero path end to end. | [B2.5](tasks/B2.5.md), [B2.6](tasks/B2.6.md), [A2.3](tasks/A2.3.md) | The balance is 450000 paise and the oil stock is 18. The entry has `parser: rules` and the original text. |

### Block 3 — 30 Nov, 08:00–12:00 IST (6 tasks)

| ID | Task | Depends on | Done test |
|---|---|---|---|
| [B3.1](tasks/B3.1.md) | Add the clarification flows. | [B2.3](tasks/B2.3.md), [A2.5](tasks/A2.5.md) | Each flow has a test that reaches `confirm` after one answer. |
| [B3.2](tasks/B3.2.md) | Write the edit route. | [B2.6](tasks/B2.6.md) | "na, 850 hata" changes only the amount and asks for a new confirmation. |
| [B3.3](tasks/B3.3.md) | Write the OpenAI parser. | [A3.4](tasks/A3.4.md), [B2.1](tasks/B2.1.md) | With a key, the Ramesh sentence gives the same `ExtractionResult` as the rule parser. With a broken response, the turn uses `rules`. |
| [B3.4](tasks/B3.4.md) | Test that the dialog does not depend on the parser. | [B3.3](tasks/B3.3.md) | The same `ExtractionResult` gives the same action in both paths. |
| [B3.5](tasks/B3.5.md) | Normalize the OpenAI transcripts. | [A3.3](tasks/A3.3.md), [B1.1](tasks/B1.1.md), [B1.2](tasks/B1.2.md) | Each transcript with correct numbers and names gives the expected draft with the rule parser. |
| [B3.6](tasks/B3.6.md) | Write the accuracy runner. | [B1.6](tasks/B1.6.md), [B2.1](tasks/B2.1.md), [B3.3](tasks/B3.3.md) | The script prints a percentage for each parser and each language form. |

### Block 4 — 30 Nov, 13:00–17:00 IST (4 tasks)

| ID | Task | Depends on | Done test |
|---|---|---|---|
| [B4.1](tasks/B4.1.md) | Add the query intents and the spoken answers. | [A1.6](tasks/A1.6.md), [A4.1](tasks/A4.1.md) | "Ramesh bhai nu ketlu baaki chhe?" gives "Ramesh bhai nu baaki ₹4,500 chhe." |
| [B4.2](tasks/B4.2.md) | Add the language policy. | [B1.1](tasks/B1.1.md), [B2.4](tasks/B2.4.md) | A Hindi sentence gives a Hindi reply. A following "450" keeps Hindi. |
| [B4.3](tasks/B4.3.md) | Add undo and the stock warning. | [A4.2](tasks/A4.2.md), [B2.6](tasks/B2.6.md) | "chhelli entry cancel karo" restores the balance of the last entry. |
| [B4.4](tasks/B4.4.md) | Add the no-advice reply. | [B4.1](tasks/B4.1.md) | The reply has the balance, the last payment date and the refusal line. |

### Block 5 — 30 Nov, 17:00–20:00 IST (freeze at 20:00) (4 tasks)

| ID | Task | Depends on | Done test |
|---|---|---|---|
| [B5.1](tasks/B5.1.md) | Tune the lexicon from the accuracy failures. | [B3.6](tasks/B3.6.md) | The rule parser gives 85% or more. |
| [B5.2](tasks/B5.2.md) | Check the reply strings in each language. | [B2.4](tasks/B2.4.md) | No reply mixes two languages by mistake. |
| [B5.3](tasks/B5.3.md) | Test the unclear numbers and the noise transcripts. | [B2.3](tasks/B2.3.md), [B3.1](tasks/B3.1.md) | The test passes with the rule parser and with a fake OpenAI output. |
| [B5.4](tasks/B5.4.md) | Fix each defect in your area. | — | No high defect stays open in Person B's files. |

**B2.3 and B3.4 protect the design. The model must never choose the next question, compute an amount or decide to save.**

---

## 8 Work order — Browser application — 26 tasks

You own everything that the shopkeeper sees and hears. You also own the integration test.
Use fixture #1 from PLAN.md section 6.2 until the real endpoints work.

### Block 1 — 29 Nov, 15:00–19:00 IST (5 tasks)

| ID | Task | Depends on | Done test |
|---|---|---|---|
| [C1.1](tasks/C1.1.md) | Make the React application. | — | `npm run build` gives no error. |
| [C1.2](tasks/C1.2.md) | Add the Gujarati and Devanagari fonts. | [C1.1](tasks/C1.1.md) | "રમેશભાઈ", "रमेश" and "Ramesh" show correctly with no network. |
| [C1.3](tasks/C1.3.md) | Write the tab bar and the five page shells. | [C1.1](tasks/C1.1.md) | The pages look correct at 360 px wide. |
| [C1.4](tasks/C1.4.md) | Write the Bolo page. | [C1.3](tasks/C1.3.md) | The page shows the mic, the greeting, the text box and the chips at 360 px. |
| [C1.5](tasks/C1.5.md) | Write the Setup status panel. | [C1.3](tasks/C1.3.md), [A1.3](tasks/A1.3.md) | With no key, the panel shows "key not set" for OpenAI and the browser and rules sources as active. |

### Block 2 — 29 Nov, 20:00–24:00 IST (6 tasks)

| ID | Task | Depends on | Done test |
|---|---|---|---|
| [C2.1](tasks/C2.1.md) | Write the typed API client. | [A1.7](tasks/A1.7.md) | `npm run build` passes with the generated types. |
| [C2.2](tasks/C2.2.md) | Write the confirm card. | [C2.1](tasks/C2.1.md) | Fixture #1 shows all fields, the balance line, the stock line and the label "Demo parser (no AI key)". |
| [C2.3](tasks/C2.3.md) | Add Confirm and Save and Edit. | [C2.2](tasks/C2.2.md) | A typed Ramesh sentence and one tap save the entry. |
| [C2.4](tasks/C2.4.md) | Write the Khata page. | [C2.1](tasks/C2.1.md), [A1.6](tasks/A1.6.md) | Ramesh Bhai shows ₹4,500 after the hero path. |
| [C2.5](tasks/C2.5.md) | Write the Stock page. | [C2.1](tasks/C2.1.md), [A1.6](tasks/A1.6.md) | Oil shows 18 peti after the hero path. |
| [C2.6](tasks/C2.6.md) | Run the fresh-clone test. | [C2.3](tasks/C2.3.md) | The balance is ₹4,500 after the refresh. |

### Block 3 — 30 Nov, 08:00–12:00 IST (4 tasks)

| ID | Task | Depends on | Done test |
|---|---|---|---|
| [C3.1](tasks/C3.1.md) | Record audio and send it to the transcribe route. | [C1.4](tasks/C1.4.md), [C2.1](tasks/C2.1.md), [A3.2](tasks/A3.2.md) | With a key, the spoken Ramesh sentence gives a transcript and a confirm card. With no key, the text box gets the focus and no error shows. |
| [C3.2](tasks/C3.2.md) | Add the silence stop and the mic errors. | [C3.1](tasks/C3.1.md) | With the mic blocked, the page shows the message and the text box works. |
| [C3.3](tasks/C3.3.md) | Add tap-to-edit on the confirm card. | [C2.2](tasks/C2.2.md), [B3.2](tasks/B3.2.md) | A tap on ₹450, typing 850 and Send shows a card with ₹850 and asks again. |
| [C3.4](tasks/C3.4.md) | Show the speech source and the transcription errors. | [C3.1](tasks/C3.1.md), [C2.2](tasks/C2.2.md) | A fake transcribe error shows the message, and the mic works on the next tap. A changed transcript gives a new card. |

### Block 4 — 30 Nov, 13:00–17:00 IST (5 tasks)

| ID | Task | Depends on | Done test |
|---|---|---|---|
| [C4.1](tasks/C4.1.md) | Write the browser speech input fallback. | [C3.1](tasks/C3.1.md), [C3.2](tasks/C3.2.md) | With no key, Gujarati speech in Chrome gives text and a confirm card. |
| [C4.2](tasks/C4.2.md) | Write the browser speech output. | [C3.1](tasks/C3.1.md) | The confirm text is spoken. A mic tap stops it at once. |
| [C4.3](tasks/C4.3.md) | Write the Aaj and Report pages. | [A4.1](tasks/A4.1.md), [C4.2](tasks/C4.2.md) | The tiles equal the sum of the entries of the day. The print preview shows the summary on one page. |
| [C4.4](tasks/C4.4.md) | Write the statement page and the share buttons. | [A4.3](tasks/A4.3.md) | The link opens a printable statement with no login. "Copy link" puts the link on the clipboard. |
| [C4.5](tasks/C4.5.md) | Add the Undo button. | [A4.2](tasks/A4.2.md) | A tap on Undo restores the balance on the Khata page. |

### Block 5 — 30 Nov, 17:00–20:00 IST (freeze at 20:00) (6 tasks)

| ID | Task | Depends on | Done test |
|---|---|---|---|
| [C5.1](tasks/C5.1.md) | Check each page at 360 px. | — | No page needs a sideways scroll at 360 px. |
| [C5.2](tasks/C5.2.md) | Run the noise test. | [C3.1](tasks/C3.1.md), [C4.1](tasks/C4.1.md) | The log has 13 results. No result saves an entry without a confirmation. |
| [C5.3](tasks/C5.3.md) | Run the fresh-clone test on a different computer. | — | The main screen opens with one command and the hero path works. |
| [C5.4](tasks/C5.4.md) | Add the admin view. | [A5.1](tasks/A5.1.md), [A4.4](tasks/A4.4.md) | The view lists each call and its provider. |
| [C5.5](tasks/C5.5.md) | Run the 10 scenarios and the language set by hand. | [C3.3](tasks/C3.3.md), [C4.1](tasks/C4.1.md), [C4.3](tasks/C4.3.md) | All 10 scenarios pass by text with no key. The log has the voice result of each scenario and each form. |
| [C5.6](tasks/C5.6.md) | Walk the full demo two times and fix your defects. | [C5.3](tasks/C5.3.md), [C5.5](tasks/C5.5.md) | The full path works two times with no help. |

---

## 9 File ownership

One person owns each path. Do not change a path that another person owns.

| Path | Owner |
|---|---|
| `docker-compose.yml`, `backend/Dockerfile`, `backend/requirements.txt`, `nginx/**`, `.env.example`, `.gitignore`, `.gitleaks.toml` | A |
| `backend/app/main.py`, `backend/app/config.py` | A |
| `backend/app/contracts/**` | A (frozen after A1.7) |
| `backend/app/ledger/**`, `backend/app/fixtures/seed.json` | A |
| `backend/app/providers/**` | A |
| `backend/app/api/routes/` — all except `turn.py` | A |
| `backend/app/api/routes/turn.py` | B |
| `backend/app/understand/**` | B |
| `backend/app/fixtures/utterances.json`, `backend/app/fixtures/transcripts.json`, `backend/scripts/accuracy.py` | B |
| `backend/scripts/stt_eval.py`, `docs/stt-eval.md` | A |
| `frontend/**` | C |
| `scripts/fresh_clone_test.sh`, `docs/test-log.md` | C |
| `scripts/check_persistence.sh` | A |
| `backend/app/tests/**` | the person who writes the code |
| `PLAN.md` | nobody changes it after 29 November, 19:00 |

Four borders need care:

1. **B and A meet at `commit`** in section 5.6. B calls it. A writes it. Neither reads the other side.
2. **B and A meet at `extract_structured`** in section 5.7. B gives the prompt and the schema. A makes the call.
3. **C and B meet at `TurnResponse`** in section 5.5. B sends. C reads. The field names do not change.
4. **C and A meet at `TranscribeResponse`** in section 5.4. C sends audio. A returns text or `use_browser`.

---

## 10 Schedule and sync points

The blocks follow the build priorities of PLAN.md section 11.

| Block | Time (IST) | Priority | End state |
|---|---|---|---|
| 1 | 29 Nov, 15:00–19:00 | P1 Core application | The application starts on 8080. FastAPI runs. The table is seeded on a volume. The contracts are frozen. The customer and product routes work. |
| 2 | 29 Nov, 20:00–24:00 | P2 Transaction workflow | The typed hero path saves with the rule parser. Ramesh shows ₹4,500. Oil shows 18. The data stays after a restart. |
| 3 | 30 Nov, 08:00–12:00 | P3 AI integration | OpenAI transcription and OpenAI extraction work with a key. The fallback works with no key. The transcription model is chosen. |
| 4 | 30 Nov, 13:00–17:00 | P4 Voice and reports | Browser speech in and out, queries, day summary, undo and share work. All of PLAN.md section 12 passes. |
| 5 | 30 Nov, 17:00–20:00 | P5 Testing and polish | The 10 scenarios, the language set, the noise test, accuracy ≥ 85% and the fresh clone on a different computer pass. **Freeze at 20:00.** |

### Sync point

Hold a sync point at the end of each block. Use 10 minutes. Answer three questions:

1. What works now?
2. What blocks you?
3. Does the fresh clone still start with one command and no `.env` file?

If answer 3 is "no", stop all other work. Fix it first.

### Cut line

The minimum demo is the Block 2 state: the typed hero path.
The submittable state is the Block 4 state: all acceptance criteria of PLAN.md section 12.
Block 5 adds tests and quality.
If time runs out, submit the last state that passed its sync point. Do not submit a broken state.

---

## 11 Subagent lanes

A worker model does mechanical work. A worker does not make a design decision.

| Lane | Work | For person |
|---|---|---|
| 1 | Number parser tests and the number word tables | B |
| 2 | Lexicon alias lists in three scripts, from a written list | B |
| 3 | The 40-sentence fixture, from the team's raw sentences | B |
| 4 | Pydantic models and JSON schema export from section 5 | A |
| 5 | React page shells and components from a written specification | C |
| 6 | Reply string tables for the four language forms | B |
| 7 | The fresh-clone script and the persistence script | A, C |
| 8 | TypeScript types from the JSON schema files | C |
| 9 | The STT evaluation script, from the steps of A3.3 | A |

### Rules for worker use

1. Give a worker one file or one small group of files.
2. Give a worker the contract from section 5 in its instruction.
3. Never give two workers the same file.
4. Do not give a worker `dialog.py`, `commit.py` or the OpenAI prompt in `prompts/extract.md`. A person writes them.
5. Do not give a worker the reply text review in B5.2. A native speaker reads it.
6. Do not give a worker the OpenAI key. Use a mock client.
7. Read the output of a worker before you commit it.

---

## 12 Risks

| Risk | Who sees it first | What to do |
|---|---|---|
| DynamoDB Local does not start on a judge's computer. | A | Test on Windows, macOS and Linux in Block 2. Pin the image tag. Use the volume path of A1.2. |
| The fresh clone needs a second command. | C | Stop all other work. This rule ends the submission. |
| OpenAI transcription writes Gujarati in a different script, or gets a number wrong. | A | A3.3 measures it. B3.5 reads all scripts. A low-confidence number gives a question, not a save. |
| The OpenAI API is slow or down during the demo. | A | The router falls back to browser speech and the rule parser. The text box always works. |
| The OpenAI model returns a field that does not validate. | B | Pydantic validates it. The rule parser runs on the same text. The card shows "Demo parser". |
| The key leaks into a log, a response or the frontend. | A | The key stays in the backend. A3.5 tests each response, each log and the build output. |
| Browser Gujarati speech is poor in a noisy room. | C | Use OpenAI with a key. Else use the text box for the demo. Show the clarify flow as a feature. |
| The rule parser misreads the direction of a payment. | B | The confirm card states the direction in words. One "na" fixes it. |
| Two customers have the same name. | B | The matcher returns `ambiguous` for both parsers. The dialog asks. Never pick one. |
| A double tap saves an entry two times. | A | The 60-second dedup item in the transaction refuses the second one. |
| The model changes an amount. | B | The draft builder computes each amount in code. B3.4 tests the parity. |
| Two persons change one file. | all | Use the table in section 9. Ask the owner first. |
| Block 5 does not finish. | all | The Block 4 state is submittable. Submit that state. |

---

## 13 Backlog — do this work only after Block 5

Do not start this work early. It is not needed for the submission.
Cloud deployment and the WhatsApp API are not in the backlog. They are out of scope.

| ID | Task | Owner |
|---|---|---|
| X1 | Add an offline queue in the browser. Sync the entries when the network returns. | C |
| X2 | Add a weekly udhaar reminder list: customers with no payment in 14 days. | B |
| X3 | Add a fourth language (Marathi) to the lexicon and the replies. | B |
| X4 | Add a supplier ledger for stock bought on credit. | A, B |
