# Team setup — Hands-Free Khata

Everything you need to get running and pick up a piece of the build.
Read [PLAN.md](../PLAN.md) first — it's the spec. Your tasks are in [work-orders.md](work-orders.md), one file
per task in [tasks/](tasks/README.md). This file is just logistics.

**Deadline: 30 Nov, 23:59 IST. One submission.** Code freeze 20:00 on the 30th.

---

## 1. Get it running (5 minutes)

You need **Docker Desktop** and **git**. Nothing else — no Python, no Node, no API keys, no AWS account.
The backend is FastAPI, the database is DynamoDB Local, and both run inside compose.

```powershell
git clone https://github.com/<owner>/hands-free-khata.git
```

```powershell
cd hands-free-khata; docker compose up --build
```

Open **http://localhost:8080**

If that doesn't work on a clean machine, that's a **blocking bug** — the judges run exactly these three
steps. Say so in the group immediately, don't work around it.

Pull the DynamoDB Local image once before Block 1, because it is large:

```powershell
docker pull amazon/dynamodb-local
```

### Optional: the OpenAI key for better voice and parsing

Only if you're working on the OpenAI transcription / extraction tasks or recording the demo video.
There is one team key with a spending limit, shared outside git:

```powershell
Copy-Item .env.example .env
```

Set `OPENAI_API_KEY` (leave the model variables empty to use the evaluated defaults), then
`docker compose up --build` again. **Never commit `.env`** — it's gitignored, and `gitleaks` will catch it if
you force it. The key is read only by the backend; it must never appear in frontend code.

---

## 2. Rules for this repo

1. **Never commit a key.** Not in code, not in a test, not in a screenshot, not "temporarily".
   The `dummy` AWS values that compose uses for DynamoDB Local are not secrets. Unit tests mock OpenAI and
   must pass with no key.
2. **Never commit a real shop's data or audio.** No real customer names, phone numbers, balances or voice
   recordings. The `reference/` folder is gitignored for exactly this reason — put team material there
   (including `reference/audio/` for the STT evaluation), not in the repo.
3. **Run the secret scan before you push.** Install [gitleaks](https://github.com/gitleaks/gitleaks/releases), then:

```powershell
gitleaks protect --staged --config .gitleaks.toml --redact
```

4. **Commit often, with real messages.** The git history is our evidence that we wrote this during the
   hackathon. `feat: saadi/savaa/paune number words` — not `update`, not `fix`, not `asdf`.
5. **The app must always start keyless.** If your change makes the app need an OpenAI key, a `.env` file or
   an AWS account to show its main screen, the change is wrong. Everything degrades to "key not set" and
   carries on with browser speech and the rule parser.
6. **Branch per task group**, PR into `main`: `a-commit`, `b-rules-parser`, `c-confirm-card`.
   Small PRs. Don't sit on a branch for six hours.

### Pre-commit hook (recommended, 30 seconds to install)

```powershell
"gitleaks protect --staged --config .gitleaks.toml --redact" | Out-File -Encoding ascii .git/hooks/pre-commit
```

---

## 3. Who builds what

Blocks are in [PLAN.md §11](../PLAN.md) and [work-orders.md §10](work-orders.md). They're ordered by risk —
**Block 2 (the typed hero path saving correctly) is the one that can kill the project**, so nothing else
matters until Ramesh shows ₹4,500 and oil shows 18.

| Person | Area | Tasks | First task |
|---|---|---|---|
| **A** | Platform, ledger and providers — Docker, FastAPI app, DynamoDB Local, atomic commit, API routes, provider router, OpenAI transcription + structured-output clients, STT model evaluation, share link | 26 | [A1.1](tasks/A1.1.md) contracts |
| **B** | Understanding engine — normalizer, number words, lexicon, matcher, rule parser, draft builder, dialog, replies, OpenAI extraction prompt + schema, transcript normalization, accuracy runner | 27 | [B1.1](tasks/B1.1.md) normalizer |
| **C** | Browser application — React tabs, confirm card, audio recorder → OpenAI, browser speech in (fallback) / out, Khata / Stock / Aaj / Report, statement page, fresh-clone and manual tests | 26 | [C1.1](tasks/C1.1.md) React app |

Write your name next to a letter in the team chat before Block 1 starts.

**Parallel-safe from the start:** A1.1, A1.2, A1.5, B1.1, B1.4, B1.6, C1.1. B and C use fixture #1 (PLAN.md §6.2)
until A's handlers land.

**If you have 30 minutes and no assignment**, do one of these:

- Write 10 real sentences the way a shopkeeper says them into `reference/utterances-raw.txt`
  (romanized and Gujarati script, your own accent). This is the most useful thing anyone can contribute
- Record ~7 short voice memos of shop sentences (Gujarati, Hindi, Hinglish, Gujarati-English; two with a fan
  running) into `reference/audio/`, each with a `.txt` of the exact words. Use only the demo customer names.
  Person A needs these for the transcription model evaluation (A3.3) by Block 3
- Write a real shop's 10 most common products with every word people use for them and their units
- Run the fresh-clone test and report anything that isn't one command
- Record the Ramesh sentence on your phone with a fan running, for the noise test (C5.2)

---

## 4. Non-negotiables from the hackathon rules

These aren't ours, and failing any one of them ends the run:

- Public GitHub repo
- `docker compose up` starts everything, one command, from a fresh clone (nginx + FastAPI + DynamoDB Local)
- One port serves the app (`8080`) and shows **our app**, not a default server page
- **Starts and shows its main screen with no keys** (and for us: no `.env`, no OpenAI key, no AWS account)
- `.env.example` present; app starts with no `.env`
- Our own code, written now, 300+ lines
- Video ≤ 3 min, public or unlisted
- Pitch deck as a PDF, **text-first** — the judges read the words, not the pictures

---

## 5. Product rules worth knowing before you write code

These come from the plan and they're the reason the product is trustworthy. Don't quietly break them:

- **Nothing is saved without a confirmed draft.** `/api/turn` cannot write to the ledger.
- **The dialog decides what to ask next and whether a draft is ready. The model never does.** The model only
  classifies and extracts.
- **Transcription and extraction are separate calls.** Audio goes to the transcription model only, is never
  stored, and the original transcript is kept on the entry.
- **The money math is code.** The model returns quantities and names; code computes ₹3,700 and ₹4,500.
- **Never guess a number.** Missing → ask. Ambiguous → ask. Uncertain → "Tame ₹450 kidhu ke ₹850?"
- **Integer paise, no floats** in the ledger. A test enforces it.
- **Never delete an entry.** Undo writes a reversing entry. The history is the proof of dues.
- **Show the parser.** When rules ran, the card says "Demo parser (no AI key)". We never pretend it's AI.
- **Phone numbers never go to OpenAI** and are masked in every log.
- **The OpenAI key lives only in the backend environment** — never in the frontend, a response or a log.

---

## 6. Submission block (not in the work orders)

30 Nov, 20:00–23:00 IST. Somebody owns this, named in the team chat by Block 3:

- Record the 3-minute video from the shot list in [PLAN.md §13](../PLAN.md)
- Write `docs/pitch-deck.md` under the four headings in PLAN.md §13 and export it to PDF
- Add README screenshots
- Upload the video (unlisted) and submit by **23:00** — one hour of buffer, used
