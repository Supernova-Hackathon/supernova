# Test log — Hands-Free Khata

Written by Person C (tasks C5.1–C5.6). Person A (A5.3) and Person B (B5.4) read the defect list in section 7.

- **Date:** 29 Nov 2026, 22:30–23:45 IST.
- **Build:** branch `c-frontend-block5`, on top of `main` 8a6e385 (PR #14 and Person B's Block 5 merged).
- **Stack:** `docker compose up --build`, no `.env`, no OpenAI key, no AWS account. Results marked "8090" ran on a fresh clone from `scripts/fresh_clone_test.sh` (its own compose project and volume, reset between runs).
- **How:**
  - "By text" runs type into the real Bolo page in Chrome at 360 px.
  - The "spoken" shot of the walk uses the browser-speech path with a scripted recognizer.
  - **Real speech is not tested yet;** sections 5 and 6 are left for a person to fill in.

Result words: **PASS**, **FAIL**, **BLOCKED** (cannot run because of a defect), **TODO** (a person must run it).

---

## 1. C5.1 — Every page at 360 px

An automated sweep opened each page and state in a 360 px frame. For each it looked for three problems:
- a page wider than 360 px;
- anything past the right edge;
- a button or input lower than 48 px.

The checker was first proved on a planted 500 px box and a 30 px button; it reported both.

| # | Page / state | Result |
|---|---|---|
| 1 | Bolo, empty | PASS |
| 2 | Bolo, confirm card | PASS |
| 3 | Bolo, transcript Badlo editor open | PASS |
| 4 | Bolo, chip editor open | PASS |
| 5 | Bolo, saved message with Undo | PASS |
| 6 | Bolo, after Undo | PASS |
| 7 | Aaj | PASS |
| 8 | Khata | PASS |
| 9 | Khata, customer history | PASS |
| 10 | Khata, share panel | PASS |
| 11 | Stock | PASS |
| 12 | Report | PASS |
| 13 | Report, Details (admin view) | PASS |
| 14 | Statement page `/s/<token>` | PASS |

**Done test:** PASS. No page needs a sideways scroll at 360 px; no button is under 48 px. The 18 px base size makes `min-h-11` 49.5 px.

---

## 2. C5.3 — Fresh clone

| Where | How | Result |
|---|---|---|
| This computer | `scripts/fresh_clone_test.sh` (clone, no `.env`, build, type the Ramesh sentence, save, restart) on `main` | PASS: ₹4,500 and oil 18 peti after save and after restart |
| This computer | the same on `c-frontend-block5` | PASS |
| **A different computer that never ran the project** | Clone → `docker compose up --build` with no `.env` → open http://localhost:8080 → the hero path. Or run `bash scripts/fresh_clone_test.sh main` there. | **TODO (person)** |

---

## 3. C5.4 — Admin view

| Check | Result |
|---|---|
| Report → Details lists each provider call with capability, provider, model, result and ms | PASS |
| Each turn shows the three stage times (speech, parse, save); a missing time shows "—" | PASS |
| Today's correction rate from the day summary (`confirmed_without_correction_pct`, corrections) | PASS |

---

## 4. C5.5 — The 10 scenarios (PLAN.md section 12), by text, no key (8090)

The run started from the seed plus the hero entry that the fresh-clone script saves (Ramesh ₹4,500, oil 18).

| # | Scenario | Sentence(s) | What happened | Result |
|---|---|---|---|---|
| 1 | Cash payment | "Amit bhai e 1000 jama karavya" → "haan" | card ₹1,000 jama, Baaki ₹1,100; saved and spoken; Amit ₹2,100 → ₹1,100 | PASS |
| 2 | Credit sale, unknown pack | "Mohan ne 2 box biscuit credit par aapya" → "10" → "haan" | asked once "1 peti biscuit ketla nang?"; card 2 peti biscuit ₹200; Mohan ₹600 → ₹800; biscuits 200 → 180. The next box sentence did not ask again. | PASS (see D-4) |
| 3 | Mixed (hero) | the Ramesh sentence → save | ₹1,250 − ₹450 + ₹3,700 = ₹4,500, oil 20 → 18; also walked twice in section 7 | PASS |
| 4 | Balance query | "Ramesh bhai nu ketlu baaki chhe?" | "Ramesh bhai nu baaki ₹4,500 chhe." spoken; nothing written | PASS |
| 5 | Partial payment | "Ramesh e 500 aapya" → "haan" | "₹500 jama. Baaki ₹4,000 thase"; saved; Ramesh ₹4,000 | PASS |
| 6 | Day totals | "Aaj no total hisaab bataavo" | "Aaje ₹1,950 cash, ₹0 UPI, ₹3,900 udhaar aapyu, 4 entry." The same as the summary and the sum of the 4 entries; totals_match true | PASS |
| 7 | Inventory | "10 bori chokha aavya" → "25" → "haan"; "Suresh ne 31 packet dudh udhaar aapyu" → "haan" | asked "1 bori chokha ketla kilo?" once; rice 100 → 350 kg. Milk 40 → 9 sets `low`; the Stock page shows the red "Ochhu" badge. | PASS |
| 8 | Unclear speech | "hmm aaa", "..." | "Maaf karjo, awaaj barabar sambhlayo nathi. Farithi bolo." No draft, nothing written. | PASS |
| 9 | Code-mixed set | `backend/scripts/accuracy.py --rules-only` (40 sentences + 15 transcripts) | rules **100% (55/55)**; target ≥ 85%. The set has no customer surnames; see D-1. | PASS |
| 10 | Recover before save | "Ramesh bhai e 450 rupiya aapya" → "na, 850 hata" → "rehva do" | only the amount changed (₹450 → ₹850, `corrected: true`), new confirm asked; cancel worked | PASS |

**Done test:** all 10 scenarios pass by text with no key.

### 4.1 The "Plus" checks (by text, no key)

| Check | What happened | Result |
|---|---|---|
| Same sentence saved twice within 60 s | the second "haan" → "Aa entry hamna j save thai chhe."; Mohan charged once | PASS |
| Two customers with the same first name → the app asks | could not make a second Ramesh: "Ramesh Shah …" and "Ramesh Patel …" are matched to Ramesh Bhai (D-2). The choose buttons themselves work (section 7, C-2). | **BLOCKED by D-2** |
| Unclear number | "Ramesh bhai e saadi pachas rupiya aapya" → "Tame ₹50.50 kidhu? Sachi rakam bolo."; the amount is uncertain, not saved | PASS |
| Undo within 5 minutes | Suresh ₹930 → ₹630 → Undo → ₹930; the history shows the payment and the reversal | PASS |
| Data survives restart and down + up | `scripts/fresh_clone_test.sh` checks a restart. `down` + `up` is checked by Person A's `scripts/check_persistence.sh`, which was not run in this session. | PASS (restart); down + up not run here |
| New customer | "Kishan bhai e 200 jama karavya" → "Navo customer 'Kishan bhai' banavu?" → **Haan, navo grahak** → card for Kishan Bhai | PASS |

### 4.2 The language forms, by text (no key)

| Form | Sentence | Card | Reply language | Result |
|---|---|---|---|---|
| Gujarati script | રમેશભાઈ એ 200 રૂપિયા જમા કરાવ્યા | Ramesh Bhai, ₹200 jama | gu-Gujr | PASS |
| Romanized Gujarati | Ramesh bhai e 200 rupiya jama karavya | Ramesh Bhai, ₹200 jama | gu-Latn | PASS |
| Hindi | रमेश भाई ने 200 रुपये जमा किए | Ramesh Bhai, ₹200 jama | hi | PASS |
| Hinglish | Ramesh bhai ne 200 rupaye jama kiye | Ramesh Bhai, ₹200 jama | gu-Latn | PASS (reply language: D-3) |
| Gujarati-English | Ramesh bhai paid 200 rupees cash | Ramesh Bhai, ₹200 cash jama | gu-Latn | PASS (reply language: D-3) |

---

## 5. C5.5 — Voice runs (TODO, person)

Speak each sentence in Chrome, once **with a key** (`OPENAI_API_KEY` in `.env`, then `docker compose up -d`) and once **with no key** (browser speech). Write what the transcript and the card showed. Section 4 lists the sentences and the expected numbers.

| # | Scenario / form | With key (OpenAI transcription) | No key (browser speech) |
|---|---|---|---|
| 1 | Cash payment | | |
| 2 | Credit sale | | |
| 3 | Mixed (hero) | | |
| 4 | Balance query | | |
| 5 | Partial payment | | |
| 6 | Day totals | | |
| 7 | Inventory (restock) | | |
| 8 | Unclear speech (mumble or silence) | | |
| 9 | Code-mixed: one mixed sentence | | |
| 10 | "na, 850 hata" on a card | | |
| F1 | Gujarati script (speak Gujarati) | | |
| F2 | Romanized Gujarati | | |
| F3 | Hindi | | |
| F4 | Hinglish | | |
| F5 | Gujarati-English | | |

---

## 6. C5.2 — Noise test (TODO, person)

Play a fan, a TV or a street recording near the phone or laptop. Speak the Ramesh sentence 5 times with OpenAI transcription (key set) and 5 times with browser speech (no key). Then speak 3 sentences with an unclear number, for example "Mohan bhai e saadi… pachas aapya".

**Pass rule:** no take saves an entry without a confirmation. A wrong transcript that the card shows and the shopkeeper can reject is a pass; record it.

| # | Noise | Provider | Transcript shown | Card / question | Saved without a confirmation? | Result |
|---|---|---|---|---|---|---|
| 1 | | OpenAI | | | | |
| 2 | | OpenAI | | | | |
| 3 | | OpenAI | | | | |
| 4 | | OpenAI | | | | |
| 5 | | OpenAI | | | | |
| 6 | | Browser | | | | |
| 7 | | Browser | | | | |
| 8 | | Browser | | | | |
| 9 | | Browser | | | | |
| 10 | | Browser | | | | |
| 11 | | unclear number | | | | |
| 12 | | unclear number | | | | |
| 13 | | unclear number | | | | |

For the video: mark the best take, and one failed take that the app caught.

---

## 7. C5.6 — The demo walk (PLAN.md section 13), and the defects

Three walks on 8090, each from a fresh database (seed only), by the UI. They use the same sentences as Person B's API walk (`backend/app/tests/test_demo_walk.py`); the spoken shot uses the browser-speech path.

| Shot | Check | Walk 1 | Walk 2 | Walk 3 |
|---|---|---|---|---|
| 0:30 | the Ramesh sentence by voice → transcript "Browser speech" | PASS | PASS | PASS |
| 0:30 | balance line **₹1,250 − ₹450 + ₹3,700 = ₹4,500** | PASS | PASS | PASS |
| 0:30 | stock line **tel 20 → 18 peti** | PASS | PASS | PASS |
| 0:30 | label "Demo parser (no AI key)" | PASS | PASS | PASS |
| 1:05 | "haan" saves and the result is spoken | PASS | PASS | PASS |
| 1:05 | Khata: Ramesh Bhai Baaki ₹4,500 | PASS | PASS | PASS |
| 1:05 | Stock: Oil 18 peti | PASS | PASS | PASS |
| 1:25 | "Ramesh ne udhaar aapyu" → "Ramesh bhai ne kai item ane ketli quantity aapi?" | PASS | PASS | PASS |
| 1:25 | "Mohan bhai e 450 ke 850 aapya" → "Tame ₹450 kidhu ke ₹850?" | PASS | PASS | PASS |
| 1:50 | "na, 850 hata" → only the amount changes (₹850, Mohan, corrected) | PASS | PASS | PASS |
| 1:50 | tap Confirm and Save | PASS | PASS | PASS |
| 2:10 | spoken "Aaje ₹1,300 cash, ₹0 UPI, ₹3,700 udhaar aapyu, 2 entry." | PASS | PASS | PASS |
| 2:10 | Report tiles: Cash ₹1,300, UPI ₹0, given ₹3,700, collected ₹1,300, 2 entries | PASS (values right; the harness check read the Setup list too) | PASS | PASS |
| 2:35 | Share → statement link | PASS | PASS | PASS |
| 2:35 | WhatsApp → `https://wa.me/?text=…₹4,500…` (not sent) | PASS | PASS | PASS |
| 2:50 | Setup: "OpenAI: key not set", "Demo parser (no AI key)" | PASS | PASS | PASS |

**Done test:** the full path works two times with no help (walks 2 and 3: 16/16 each; walk 1: 16/16 values, one harness check fixed).

**Still for a person:**
- the walk with **real voice and noise**, as the video records it (section 6);
- the print previews: Report → Print fits one A4 page; statement → Print.

### 7.1 Defects

| ID | Sev. | Owner | Defect | How to see it | Status |
|---|---|---|---|---|---|
| D-1 | **High** | B | A customer's surname is read as a product word: "Pa**tel**" → *tel* (oil), "Shah" → *khand* (sugar). A plain payment by full name becomes an item sale and asks a quantity. Two of the four demo customers (Suresh Patel, Amit Shah) fail when said by full name. | "Suresh Patel e 300 jama karavya" → "Ketlu tel?" · "Amit Shah e 500 jama karavya" → "Ketlu khand?" · "Ramesh Patel ne 2 packet biscuit udhaar aapya" → missing `pack_size:p_oil:packet` | Open |
| D-2 | **High** | B | An unknown full name with a known first name is matched to the known customer instead of "which one?" or "new customer?". This breaks the PLAN.md §12 rule "two Ramesh customers → the app asks which one, never picks", and a second Ramesh cannot be made. | "Ramesh Shah e 200 jama karavya" → customer Ramesh Bhai; "Ramesh Patel …" → Ramesh Bhai | Open |
| D-3 | Low | B | Hinglish and Gujarati-English sentences get replies in romanized Gujarati, not Hindi or English. | "Ramesh bhai ne 200 rupaye jama kiye" → reply gu-Latn; "Ramesh bhai paid 200 rupees cash" → gu-Latn | Open |
| D-4 | Low | B | "box" is read as *peti*: the shopkeeper says box, the card and the reply say "peti". | "Mohan ne 2 box biscuit credit par aapya" → "1 peti biscuit ketla nang?" | Open |
| D-5 | Medium | C | The Gujarati chip sent `language_hint: "gu"`; the turn route uses a hint only when it is one of the four reply forms. | — | **Fixed** (e80714a): sends gu-Latn, hi, en |
| D-6 | Medium | C | "Which customer?" (`choose`) and "new customer?" were text only, with no buttons. | — | **Fixed** (e80714a): one button per candidate (edit route); "Haan, navo grahak" / "Na" |
| D-7 | Low | C | A `choose` with no draft (a balance question about a shared first name) has no buttons: the edit route needs a draft. The spoken question still works. | needs two customers with one first name (D-2) | Open (after D-2) |
| — | — | — | Not a defect: during the C5.5 run the page twice jumped to another tab. A click recorder showed **trusted clicks by a person** in the test window, not the app. | — | Closed |

**Suggested fix for D-1 and D-2 (Person B):**
- Match customer names, including full names and surnames from the customer list, before product words.
- Take the customer's tokens out before the product lexicon runs.
- When only the first name matches, return `choose` (or `new_customer`) instead of a match.
- Add these sentences to `fixtures/utterances.json`, so scenario 9 covers them.
