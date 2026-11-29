# Work Orders — Hands-Free Khata

Written in ASD-STE100 Simplified Technical English.
Read [PLAN.md](../PLAN.md) for the design. This document tells each person what to do.
Each task has its own file in [docs/tasks/](tasks/README.md).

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

**Load: Person A has 26 tasks. Person B has 26 tasks. Person C has 26 tasks. Each person has 5 work blocks.**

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
| **A** | Platform, ledger and providers | A owns all server code that stores data or calls an outside service. |
| **B** | Understanding engine | B owns all code that decides what a sentence means and what to say next. |
| **C** | Browser application | C owns all code that the shopkeeper sees or hears. |

Person A has the highest risk: Docker, DynamoDB Local and the atomic commit. Person A starts first.
Person B writes the most logic. Person B needs little from the other persons in Block 1.
Person C owns the integration test. Person C runs the fresh-clone test in Blocks 2, 3 and 5.

---

## 4 Rules for all persons

1. Commit your work every 45 minutes. Use a clear message.
2. Push to your own branch. Open a pull request into `main`.
3. Never commit a key. Never commit AWS credentials. The value `local` in compose is not a key.
4. Never put a real customer name or a real phone number in a fixture.
5. Put team material in `reference/`. Git ignores this folder.
6. The application must start with no keys and no AWS account. Do not break this rule.
7. If a part needs a key, show the text "key not set". Do not stop the application.
8. Run `pytest` before you push. All tests must pass.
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
Person B and Person C use this fixture until the real handlers work.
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
| `timestamp` | ISO 8601 with `+05:30` | `"2026-11-29T18:04:11+05:30"` |

No float in any contract. No float in `backend/ledger/`.

### 5.3 REST endpoints

| Method | Path | Returns | Owner |
|---|---|---|---|
| GET | `/api/health` | `{"ok": true}` | A |
| GET | `/api/status` | each capability, and its source | A |
| POST | `/api/turn` | one turn from text: `TurnResponse` | B |
| POST | `/api/drafts/{id}/edit` | the changed draft: `TurnResponse` | B |
| POST | `/api/commit` | the stored entry and the new values | A |
| POST | `/api/undo` | the reversing entry | A |
| GET | `/api/customers` | customers with balances | A |
| GET | `/api/customers/{id}/entries` | the history of one customer | A |
| GET | `/api/products` | products with stock and the `low` flag | A |
| GET | `/api/summary/today` | the day totals | A |
| POST | `/api/speak` | MP3 audio or `{"use_browser": true}` | A |
| POST | `/api/transcribe` | `{text, confidence}` or `{"use_browser": true}` | A |
| POST | `/api/share/{customer_id}` | the statement link and the `wa.me` link | A |
| GET | `/api/s/{token}` | the read-only statement | A |
| GET | `/api/admin/log` | the last 100 provider calls and stage times | A |

### 5.4 The turn request and the turn response

Person B owns this shape. Person C sends and reads it.

```json
// POST /api/turn
{"text": "Ramesh bhai ne 450 rupiya cash aapya ane 2 peti tel udhaar lidhu",
 "language_hint": "gu-IN", "source": "voice", "stt_confidence": 0.86, "draft_id": null}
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

### 5.5 The commit call — the border between B and A

Person B calls one function. Person A writes it.

```python
# backend/ledger/commit.py — owned by A
def commit(draft: Draft, confirm_text: str, source: str) -> Entry: ...
# raises MissingFieldsError, NotConfirmedError, DuplicateError, ConflictError
```

Person B does not write to the table. Person B calls `commit` and the query functions in `ledger/repo.py`.
Person A does not read the dialog. Person A checks the draft and writes it, or refuses with a code.

### 5.6 The LLM call — the second border between B and A

```python
# backend/providers/llm/bedrock.py — owned by A
def call_tool(system: str, messages: list[dict], tool_schema: dict) -> dict: ...
```

Person B writes the prompt and the tool schema. Person A writes the call and the fallback.

### 5.7 Environment variables — all optional

```
# Speech in (browser speech is the keyless default)
WISPR_API_KEY=
WISPR_API_URL=
# Understanding (rule parser is the keyless default)
AWS_REGION=
BEDROCK_MODEL_ID=
# Speech out (browser speechSynthesis is the keyless default)
POLLY_VOICE_HI=
POLLY_VOICE_EN=
# Chains (the router skips a provider with no key)
STT_CHAIN=wispr,browser
LLM_CHAIN=bedrock,rules
TTS_CHAIN=polly,browser
SHARE_CHAIN=whatsapp,link
PROVIDER_TIMEOUT_MS=4000
# Sharing
SHARE_SECRET=
WHATSAPP_TOKEN=
WHATSAPP_PHONE_NUMBER_ID=
# Storage (compose sets these for DynamoDB Local; no AWS account needed)
DYNAMODB_ENDPOINT=
TABLE_NAME=khata
SHOP_TIMEZONE=Asia/Kolkata
PORT=8080
```

Bedrock and Polly need real AWS credentials in `.env`. Never commit them. The judges' run uses none.

---

## 6 Work order — Platform, ledger and providers — 26 tasks

Your part decides if the data is correct and if the application starts. Start now. A1.1 is first.

### Block 1 — 29 Nov, 15:00–19:00 IST (6 tasks)

| ID | Task | Depends on | Done test |
|---|---|---|---|
| [A1.1](tasks/A1.1.md) | Write the contracts as Pydantic models. | — | `pytest` imports each model. Fixture #1 from PLAN.md section 6.2 validates with no error. |
| [A1.2](tasks/A1.2.md) | Write docker-compose.yml, the Dockerfiles and nginx.conf. | — | A fresh clone starts with `docker compose up --build`. `http://localhost:8080` shows the application. |
| [A1.3](tasks/A1.3.md) | Write the local API Gateway adapter and the health and status handlers. | [A1.1](tasks/A1.1.md) | The browser shows JSON at `/api/health` and at `/api/status`. |
| [A1.4](tasks/A1.4.md) | Write the table setup and the seed step. | [A1.1](tasks/A1.1.md), [A1.2](tasks/A1.2.md) | After the first start, `list_customers()` returns 4 customers. A second start does not add duplicates. |
| [A1.5](tasks/A1.5.md) | Write .env.example, .gitignore and the secret scan config. | — | The application starts with no `.env` file. `gitleaks protect --staged` gives no finding. |
| [A1.6](tasks/A1.6.md) | Tell the team that the contracts are ready. | [A1.1](tasks/A1.1.md), [A1.3](tasks/A1.3.md), [A1.4](tasks/A1.4.md) | Person B and Person C confirm that they can import or read the contracts. |

### Block 2 — 29 Nov, 20:00–24:00 IST (6 tasks)

| ID | Task | Depends on | Done test |
|---|---|---|---|
| [A2.1](tasks/A2.1.md) | Write the atomic commit. | [A1.4](tasks/A1.4.md) | Fixture #1 commits. Ramesh Bhai shows 450000 paise. Oil shows 18 peti. |
| [A2.2](tasks/A2.2.md) | Add the 60-second duplicate block. | [A2.1](tasks/A2.1.md) | The same draft committed two times within 60 seconds fails on the second time with `DuplicateError`. |
| [A2.3](tasks/A2.3.md) | Write the commit_transaction handler. | [A2.1](tasks/A2.1.md), [A2.2](tasks/A2.2.md) | A draft with a `missing` field gives HTTP 409 and the reason `missing_fields`. |
| [A2.4](tasks/A2.4.md) | Add draft storage with expiry. | [A1.4](tasks/A1.4.md) | A draft older than 15 minutes is not found. |
| [A2.5](tasks/A2.5.md) | Write the query_ledger handler. | [A1.4](tasks/A1.4.md) | `GET /api/customers/c_ramesh/entries` returns 5 seed entries in date order. |
| [A2.6](tasks/A2.6.md) | Test that the data stays after a restart. | [A2.1](tasks/A2.1.md) | The balance is still 450000 paise after the restart. |

### Block 3 — 30 Nov, 08:00–12:00 IST (5 tasks)

| ID | Task | Depends on | Done test |
|---|---|---|---|
| [A3.1](tasks/A3.1.md) | Write the day totals and the daily_summary handler. | [A2.1](tasks/A2.1.md) | After 3 test entries, the totals equal the sum of the entries. |
| [A3.2](tasks/A3.2.md) | Add the restock path and the low-stock flag. | [A2.1](tasks/A2.1.md) | "10 bori chokha aavya" with 25 kg for each bori adds 250 kg to rice. |
| [A3.3](tasks/A3.3.md) | Write the undo_last handler. | [A2.1](tasks/A2.1.md) | After an undo, the balance and the stock are the values from before. The history shows both entries. |
| [A3.4](tasks/A3.4.md) | Test that a failed commit writes nothing. | [A2.1](tasks/A2.1.md) | `ConflictError` is raised. No item changed. |
| [A3.5](tasks/A3.5.md) | Add the no-float test for the ledger. | [A2.1](tasks/A2.1.md) | The test passes. A test file with `float(` makes it fail. |

### Block 4 — 30 Nov, 13:00–17:00 IST (5 tasks)

| ID | Task | Depends on | Done test |
|---|---|---|---|
| [A4.1](tasks/A4.1.md) | Write the provider router. | [A1.3](tasks/A1.3.md) | With no keys, `/api/status` shows `browser`, `rules`, `browser` and `link`. |
| [A4.2](tasks/A4.2.md) | Write the Bedrock client. | [A4.1](tasks/A4.1.md) | With AWS credentials and a model id, a test call returns a dict that matches the tool schema. |
| [A4.3](tasks/A4.3.md) | Write the Polly client and the speak handler. | [A4.1](tasks/A4.1.md) | With no key, `/api/speak` returns `use_browser`. With a key, it returns playable audio. |
| [A4.4](tasks/A4.4.md) | Write the Wispr Flow client and the transcribe handler. | [A4.1](tasks/A4.1.md) | With a key, a recorded sentence gives text. With no key, the browser path runs. |
| [A4.5](tasks/A4.5.md) | Write the share_statement handler. | [A2.5](tasks/A2.5.md) | The link opens a statement. A changed token gives HTTP 403. |

### Block 5 — 30 Nov, 17:00–20:00 IST (freeze at 20:00) (4 tasks)

| ID | Task | Depends on | Done test |
|---|---|---|---|
| [A5.1](tasks/A5.1.md) | Add the provider call log and the stage times. | [A4.1](tasks/A4.1.md) | After one turn, the log shows the provider and four times. |
| [A5.2](tasks/A5.2.md) | Add the correction-rate counter. | [A2.1](tasks/A2.1.md) | After 4 commits with 1 correction, the summary shows 75%. |
| [A5.3](tasks/A5.3.md) | Mask phone numbers and check for key leaks. | [A5.1](tasks/A5.1.md) | The fake key values do not appear in any response or log. |
| [A5.4](tasks/A5.4.md) | Fix each defect in your area. | — | No high defect stays open in Person A's files. |


---

## 7 Work order — Understanding engine — 26 tasks

You own every decision about what a sentence means and what the assistant says next.
Start with the normalizer, the numbers and the lexicon. They need nothing from Person A.

### Block 1 — 29 Nov, 15:00–19:00 IST (6 tasks)

| ID | Task | Depends on | Done test |
|---|---|---|---|
| [B1.1](tasks/B1.1.md) | Write the text normalizer. | — | `"રમેશભાઈએ ૪૫૦ આપ્યા"` gives the tokens of `"ramesh bhai e 450 aapya"` and script `gu`. |
| [B1.2](tasks/B1.2.md) | Write the number parsers for gu, hi and en. | [B1.1](tasks/B1.1.md) | `saadi chaar so` gives 450. `dodh hazaar` gives 1500. `ढाई सौ` gives 250. |
| [B1.3](tasks/B1.3.md) | Write the number parser tests. | [B1.2](tasks/B1.2.md) | `pytest backend/tests/test_numbers.py` passes. |
| [B1.4](tasks/B1.4.md) | Write the product, unit and direction lexicon. | — | `lookup("તેલ")` and `lookup("tel")` both give `p_oil`. |
| [B1.5](tasks/B1.5.md) | Write the customer and product matcher. | [B1.1](tasks/B1.1.md) | `Ramesh` with two Ramesh customers gives `ambiguous` and two candidates. |
| [B1.6](tasks/B1.6.md) | Write the 40-sentence test set. | — | The file validates against the `ExtractionResult` schema from A1.1. |

### Block 2 — 29 Nov, 20:00–24:00 IST (6 tasks)

| ID | Task | Depends on | Done test |
|---|---|---|---|
| [B2.1](tasks/B2.1.md) | Write the rule parser. | [B1.2](tasks/B1.2.md), [B1.4](tasks/B1.4.md), [B1.5](tasks/B1.5.md) | The Ramesh sentence gives the `ExtractionResult` of PLAN.md section 6.1. |
| [B2.2](tasks/B2.2.md) | Write the draft builder. | [B2.1](tasks/B2.1.md), [A1.4](tasks/A1.4.md) | Fixture #1 gives `balance_after_paise = 450000` and oil 20 to 18. |
| [B2.3](tasks/B2.3.md) | Write the dialog order. | [B2.2](tasks/B2.2.md) | "Ramesh ne udhaar aapyu" gives `ask(items)`. |
| [B2.4](tasks/B2.4.md) | Write the reply strings. | — | `confirm` for fixture #1 gives "Ramesh bhai, ₹450 cash jama, 2 peti tel udhaar, ₹3,700. Baaki ₹4,500 thase. Sahi chhe?" |
| [B2.5](tasks/B2.5.md) | Write the parse_utterance handler. | [B2.3](tasks/B2.3.md), [B2.4](tasks/B2.4.md), [A2.4](tasks/A2.4.md) | `POST /api/turn` with the Ramesh sentence returns a `confirm` action and the draft. |
| [B2.6](tasks/B2.6.md) | Test the typed hero path end to end. | [B2.5](tasks/B2.5.md), [A2.3](tasks/A2.3.md) | The balance is 450000 paise and the oil stock is 18. |

### Block 3 — 30 Nov, 08:00–12:00 IST (6 tasks)

| ID | Task | Depends on | Done test |
|---|---|---|---|
| [B3.1](tasks/B3.1.md) | Add the empty and noise check. | [B2.3](tasks/B2.3.md) | An empty transcript gives "Maaf karjo, awaaj barabar sambhlayo nathi. Farithi bolo." and no draft. |
| [B3.2](tasks/B3.2.md) | Add the global intents. | [B2.3](tasks/B2.3.md) | "હા", "हाँ" and "yes" all commit the open draft. |
| [B3.3](tasks/B3.3.md) | Write the edit_draft handler. | [B3.2](tasks/B3.2.md) | "na, 850 hata" changes only the amount and asks for a new confirmation. |
| [B3.4](tasks/B3.4.md) | Add the clarification flows. | [B2.3](tasks/B2.3.md) | Each flow has a test that reaches `confirm` after one answer. |
| [B3.5](tasks/B3.5.md) | Add the query intents and the spoken answers. | [A2.5](tasks/A2.5.md), [A3.1](tasks/A3.1.md) | "Ramesh bhai nu ketlu baaki chhe?" gives "Ramesh bhai nu baaki ₹4,500 chhe." |
| [B3.6](tasks/B3.6.md) | Add the language policy. | [B1.1](tasks/B1.1.md) | A Hindi sentence gives a Hindi reply. A following "450" keeps Hindi. |

### Block 4 — 30 Nov, 13:00–17:00 IST (5 tasks)

| ID | Task | Depends on | Done test |
|---|---|---|---|
| [B4.1](tasks/B4.1.md) | Write the Bedrock parser. | [A4.2](tasks/A4.2.md), [B2.1](tasks/B2.1.md) | With a key, the Ramesh sentence gives the same `ExtractionResult` as the rule parser. |
| [B4.2](tasks/B4.2.md) | Test that the dialog does not depend on the parser. | [B4.1](tasks/B4.1.md) | The same `ExtractionResult` gives the same action in both paths. |
| [B4.3](tasks/B4.3.md) | Add undo and the stock warning. | [A3.3](tasks/A3.3.md), [B3.2](tasks/B3.2.md) | "chhelli entry cancel karo" restores the balance of the last entry. |
| [B4.4](tasks/B4.4.md) | Add the no-advice reply. | [B3.5](tasks/B3.5.md) | The reply has the balance, the last payment date and the refusal line. |
| [B4.5](tasks/B4.5.md) | Write the accuracy runner. | [B1.6](tasks/B1.6.md), [B2.1](tasks/B2.1.md) | The script prints a percentage for the rule parser. |

### Block 5 — 30 Nov, 17:00–20:00 IST (freeze at 20:00) (3 tasks)

| ID | Task | Depends on | Done test |
|---|---|---|---|
| [B5.1](tasks/B5.1.md) | Tune the lexicon from the accuracy failures. | [B4.5](tasks/B4.5.md) | The rule parser gives 85% or more. |
| [B5.2](tasks/B5.2.md) | Check the reply strings in each language. | [B2.4](tasks/B2.4.md) | No reply mixes two languages by mistake. |
| [B5.3](tasks/B5.3.md) | Fix each defect in your area. | — | No high defect stays open in Person B's files. |


**B2.3 and B4.2 protect the design. The model must never choose the next question or compute an amount.**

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
| [C1.5](tasks/C1.5.md) | Write the Setup status panel. | [C1.3](tasks/C1.3.md), [A1.3](tasks/A1.3.md) | With no keys, the panel shows "key not set" for Wispr, Bedrock and Polly. |

### Block 2 — 29 Nov, 20:00–24:00 IST (6 tasks)

| ID | Task | Depends on | Done test |
|---|---|---|---|
| [C2.1](tasks/C2.1.md) | Write the typed API client. | [A1.6](tasks/A1.6.md) | `npm run build` passes with the generated types. |
| [C2.2](tasks/C2.2.md) | Write the confirm card. | [C2.1](tasks/C2.1.md) | Fixture #1 shows all fields and the label "Demo parser (no AI key)". |
| [C2.3](tasks/C2.3.md) | Add Confirm and Save and Edit. | [C2.2](tasks/C2.2.md) | A typed Ramesh sentence and one tap save the entry. |
| [C2.4](tasks/C2.4.md) | Write the Khata page. | [C2.1](tasks/C2.1.md), [A2.5](tasks/A2.5.md) | Ramesh Bhai shows ₹4,500 after the hero path. |
| [C2.5](tasks/C2.5.md) | Write the Stock page. | [C2.1](tasks/C2.1.md), [A2.5](tasks/A2.5.md) | Oil shows 18 peti after the hero path. |
| [C2.6](tasks/C2.6.md) | Run the fresh-clone test. | [C2.3](tasks/C2.3.md) | The balance is ₹4,500 after the refresh. |

### Block 3 — 30 Nov, 08:00–12:00 IST (6 tasks)

| ID | Task | Depends on | Done test |
|---|---|---|---|
| [C3.1](tasks/C3.1.md) | Write the browser speech input. | [C1.4](tasks/C1.4.md) | Gujarati speech in Chrome gives text and a confirm card. |
| [C3.2](tasks/C3.2.md) | Add the silence stop and the mic errors. | [C3.1](tasks/C3.1.md) | In Firefox, the page shows the message and the text box works. |
| [C3.3](tasks/C3.3.md) | Write the browser speech output. | [C3.1](tasks/C3.1.md) | The confirm text is spoken. A mic tap stops it at once. |
| [C3.4](tasks/C3.4.md) | Write the Aaj and Report pages. | [A3.1](tasks/A3.1.md) | The tiles equal the sum of the entries of the day. |
| [C3.5](tasks/C3.5.md) | Add tap-to-edit on the confirm card. | [C2.2](tasks/C2.2.md), [B3.3](tasks/B3.3.md) | A tap on ₹450, typing 850 and Send shows a card with ₹850 and asks again. |
| [C3.6](tasks/C3.6.md) | Run the 10 scenarios by hand. | [C3.1](tasks/C3.1.md), [C3.4](tasks/C3.4.md), [C3.5](tasks/C3.5.md) | All 10 scenarios pass by text. Record the voice result for each. |

### Block 4 — 30 Nov, 13:00–17:00 IST (4 tasks)

| ID | Task | Depends on | Done test |
|---|---|---|---|
| [C4.1](tasks/C4.1.md) | Play server audio when Polly is active. | [A4.3](tasks/A4.3.md) | With no key, the browser voice speaks. With a key, Polly speaks. |
| [C4.2](tasks/C4.2.md) | Send audio to Wispr Flow when it is active. | [A4.4](tasks/A4.4.md) | With no key, the browser speech path runs with no error. |
| [C4.3](tasks/C4.3.md) | Write the statement page and the share button. | [A4.5](tasks/A4.5.md) | The link opens a printable statement with no login. |
| [C4.4](tasks/C4.4.md) | Add the Undo button. | [A3.3](tasks/A3.3.md) | A tap on Undo restores the balance on the Khata page. |

### Block 5 — 30 Nov, 17:00–20:00 IST (freeze at 20:00) (5 tasks)

| ID | Task | Depends on | Done test |
|---|---|---|---|
| [C5.1](tasks/C5.1.md) | Check each page at 360 px. | — | No page needs a sideways scroll at 360 px. |
| [C5.2](tasks/C5.2.md) | Run the noise test. | [C3.1](tasks/C3.1.md) | The log has 5 results. No result saves a wrong entry without a confirmation. |
| [C5.3](tasks/C5.3.md) | Run the fresh-clone test on a different computer. | — | The main screen opens with one command and the hero path works. |
| [C5.4](tasks/C5.4.md) | Add the admin view. | [A5.1](tasks/A5.1.md), [A5.2](tasks/A5.2.md) | The view lists each call and its provider. |
| [C5.5](tasks/C5.5.md) | Walk the full demo two times and fix your defects. | [C5.3](tasks/C5.3.md) | The full path works two times with no help. |


---

## 9 File ownership

One person owns each path. Do not change a path that another person owns.

| Path | Owner |
|---|---|
| `docker-compose.yml`, `backend/Dockerfile`, `nginx/**`, `.env.example`, `.gitignore`, `.gitleaks.toml` | A |
| `backend/contracts/**` | A (frozen after A1.6) |
| `backend/local/**` | A |
| `backend/ledger/**`, `backend/fixtures/seed.json` | A |
| `backend/providers/**` | A |
| `backend/handlers/` — all except the two below | A |
| `backend/handlers/parse_utterance.py`, `backend/handlers/edit_draft.py` | B |
| `backend/understand/**` | B |
| `backend/fixtures/utterances.json`, `backend/scripts/accuracy.py` | B |
| `frontend/**` | C |
| `scripts/fresh_clone_test.sh`, `docs/test-log.md` | C |
| `scripts/check_persistence.sh` | A |
| `backend/tests/**` | the person who writes the code |
| `PLAN.md` | nobody changes it after 29 November, 19:00 |

Three borders need care:

1. **B and A meet at `commit`** in section 5.5. B calls it. A writes it. Neither reads the other side.
2. **B and A meet at `call_tool`** in section 5.6. B gives the prompt. A makes the call.
3. **C and B meet at `TurnResponse`** in section 5.4. B sends. C reads. The field names do not change.

---

## 10 Schedule and sync points

| Block | Time (IST) | End state |
|---|---|---|
| 1 | 29 Nov, 15:00–19:00 | The application starts on 8080. The table is seeded. The contracts are frozen. Numbers and lexicon pass. |
| 2 | 29 Nov, 20:00–24:00 | The typed hero path saves. Ramesh shows ₹4,500. Oil shows 18. The data stays after a restart. |
| 3 | 30 Nov, 08:00–12:00 | Browser voice works. Clarify, correct, queries and day summary work. All 10 scenarios pass by text. |
| 4 | 30 Nov, 13:00–17:00 | The provider router, Bedrock, Polly and Wispr work with keys. Undo and share work. |
| 5 | 30 Nov, 17:00–20:00 | 360 px polish, noise test, accuracy ≥ 85%, fresh clone on a different computer. **Freeze at 20:00.** |

### Sync point

Hold a sync point at the end of each block. Use 10 minutes. Answer three questions:

1. What works now?
2. What blocks you?
3. Does the fresh clone still start with one command?

If answer 3 is "no", stop all other work. Fix it first.

### Cut line

The submission is valid after Block 3. Block 4 and Block 5 add quality.
If time runs out, submit the Block 3 state. Do not submit a broken state.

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

### Rules for worker use

1. Give a worker one file or one small group of files.
2. Give a worker the contract from section 5 in its instruction.
3. Never give two workers the same file.
4. Do not give a worker `dialog.py` or `commit.py`. A person writes them.
5. Do not give a worker the reply text review in B5.2. A native speaker reads it.
6. Read the output of a worker before you commit it.

---

## 12 Risks

| Risk | Who sees it first | What to do |
|---|---|---|
| DynamoDB Local does not start on a judge's computer. | A | Test on Windows, macOS and Linux in Block 2. Pin the image tag. |
| The fresh clone needs a second command. | C | Stop all other work. This rule ends the submission. |
| Browser Gujarati speech is poor in a noisy room. | C | Use the text box for the demo. Show the clarify flow as a feature. |
| Wispr Flow API access is not available in time. | A | Stop A4.4 at 12:00 on 30 November. Browser speech is the only STT. |
| The rule parser misreads the direction of a payment. | B | The confirm card states the direction in words. One "na" fixes it. |
| Two customers have the same name. | B | The matcher returns `ambiguous`. The dialog asks. Never pick one. |
| A double tap saves an entry two times. | A | The 60-second dedup item in the transaction refuses the second one. |
| The model changes an amount. | B | The draft builder computes each amount in code. B4.2 tests the parity. |
| Two persons change one file. | all | Use the table in section 9. Ask the owner first. |
| Block 5 does not finish. | all | The cut line is Block 3. Submit that state. |

---

## 13 Backlog — do this work only after Block 5

Do not start this work early. It is not needed for the submission.

| ID | Task | Owner |
|---|---|---|
| X1 | Deploy to AWS: SAM template for the handlers and the table, Amplify Hosting for the frontend, Cognito phone login. | A |
| X2 | Send the statement with the WhatsApp Cloud API when a key exists. | A |
| X3 | Add an offline queue in the browser. Sync the entries when the network returns. | C |
| X4 | Add a weekly udhaar reminder list: customers with no payment in 14 days. | B |
| X5 | Add a fourth language (Marathi) to the lexicon and the replies. | B |
| X6 | Add a supplier ledger for stock bought on credit. | A, B |
