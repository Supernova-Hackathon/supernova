# Transcription model evaluation (A3.3)

**Status: not run yet.** The team recordings are not in `reference/audio/` yet. Until the run, the
default stays the provisional `gpt-4o-transcribe` (A3.2), which the key lists.

## How to run

1. Put about 20 recordings in [`reference/audio/`](../reference/audio/README.md) (audio is git-ignored), each with a `.txt`
   holding the correct words. Name them `<lang>_<nn>[_noise].<ext>` with `lang` one of `gu`, `hi`,
   `hinglish`, `gu-en`, and `_fan`, `_tv` or `_noise` for the two or more noisy ones.
   Use only the demo customer names.
2. `cd backend`
3. `python scripts/stt_eval.py --dry-run` checks the files without calling the API.
4. `python scripts/stt_eval.py --set-default` runs each recording through each model, with no `language`
   value and with the chip language. It then rewrites this file with the results table, sets
   `DEFAULT_TRANSCRIPTION_MODEL` in `backend/app/config.py`, and sets `SEND_LANGUAGE` in
   `backend/app/providers/stt/openai.py`.

The key is read from the environment or the repo `.env` and is never printed.

## What is scored

The numbers and names decide the ledger, so they rank first:

1. **Numbers:** correct numbers found in the transcript.
2. **Names:** the customer the rule parser matches is the right one.
3. **Product words:** product IDs found in the transcript.
4. **Script kept:** the transcript is in the same script as the correct text.
5. **Draft match:** the rule parser gives the same draft from the transcript as from the correct text.
6. **Median time** in ms, and the error count.

## Models the key lists (29 Nov 2026)

`gpt-4o-mini-transcribe`, `gpt-4o-mini-transcribe-2025-03-20`, `gpt-4o-mini-transcribe-2025-12-15`,
`gpt-4o-transcribe`, `gpt-transcribe`, `whisper-1`. `gpt-live-transcribe` is also listed but is left out:
it is a realtime model and does not take a plain audio file.

The SDK marks `whisper-1`, `gpt-4o-transcribe` and the `gpt-4o-mini-transcribe` models as deprecated, with
shutdown on 2027-02-26. `gpt-transcribe` takes `keywords` and `languages` but returns no log probabilities,
so its confidence is `null`.

## Smoke test (one synthetic clip, not the evaluation)

One clip of the Ramesh sentence made with OpenAI text-to-speech checked that every model takes the
request the client sends. All six answered with no `language` value, in Gujarati script. With the
chip language, every model except `whisper-1` answered; `whisper-1` refuses `language=gu`
("Language 'gu' is not supported").

**Known gap before the run (B3.5):** several models write the amount as Gujarati words. The rule parser
then misreads it:

- `ચારસો પચાસ` (450) gives ₹50.
- `દો` (2) is not read.
- `કેશ` (cash) is not a known mode word.

Fix these in the number and lexicon modules (B3.5) before the run. Otherwise the number score penalizes
models that write numbers as words.
