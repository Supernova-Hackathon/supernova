# Task files — Hands-Free Khata

One file for each task. 79 tasks: A 26, B 27, C 26.
Read [the work orders](../work-orders.md) first. Each file names its owner, block, dependencies, files, steps and done test.

Blocks follow the build priorities: 1 core application, 2 transaction workflow, 3 AI integration, 4 voice and reports, 5 testing and polish.

## Person A — Platform, ledger and providers

| ID | Task | Block |
|---|---|---|
| [A1.1](A1.1.md) | Write the contracts as Pydantic models | 1 |
| [A1.2](A1.2.md) | Write docker-compose.yml, the Dockerfiles and nginx.conf | 1 |
| [A1.3](A1.3.md) | Write the FastAPI application, the configuration and the status routes | 1 |
| [A1.4](A1.4.md) | Write the table setup and the seed step | 1 |
| [A1.5](A1.5.md) | Write .env.example, .gitignore and the secret scan config | 1 |
| [A1.6](A1.6.md) | Write the customer and product routes | 1 |
| [A1.7](A1.7.md) | Tell the team that the contracts are ready | 1 |
| [A2.1](A2.1.md) | Write the atomic commit | 2 |
| [A2.2](A2.2.md) | Add the 60-second duplicate block | 2 |
| [A2.3](A2.3.md) | Write the commit route | 2 |
| [A2.4](A2.4.md) | Add draft storage with expiry | 2 |
| [A2.5](A2.5.md) | Add the restock path and the low-stock flag | 2 |
| [A2.6](A2.6.md) | Test that a failed commit writes nothing | 2 |
| [A2.7](A2.7.md) | Test that the data stays after a restart | 2 |
| [A3.1](A3.1.md) | Write the provider router | 3 |
| [A3.2](A3.2.md) | Write the OpenAI transcription client and the transcribe route | 3 |
| [A3.3](A3.3.md) | Evaluate the transcription models for Gujarati, Hindi and Hinglish | 3 |
| [A3.4](A3.4.md) | Write the OpenAI structured-output client | 3 |
| [A3.5](A3.5.md) | Mask phone numbers and check for key leaks | 3 |
| [A4.1](A4.1.md) | Write the day totals and the summary route | 4 |
| [A4.2](A4.2.md) | Write the undo route | 4 |
| [A4.3](A4.3.md) | Write the statement share route | 4 |
| [A4.4](A4.4.md) | Add the correction-rate counter | 4 |
| [A5.1](A5.1.md) | Add the provider call log and the stage times | 5 |
| [A5.2](A5.2.md) | Add the no-float test for the ledger | 5 |
| [A5.3](A5.3.md) | Fix each defect in your area | 5 |

## Person B — Understanding engine

| ID | Task | Block |
|---|---|---|
| [B1.1](B1.1.md) | Write the text normalizer | 1 |
| [B1.2](B1.2.md) | Write the number parsers for gu, hi and en | 1 |
| [B1.3](B1.3.md) | Write the number parser tests | 1 |
| [B1.4](B1.4.md) | Write the product, unit and direction lexicon | 1 |
| [B1.5](B1.5.md) | Write the customer and product matcher | 1 |
| [B1.6](B1.6.md) | Write the 40-sentence test set | 1 |
| [B2.1](B2.1.md) | Write the rule parser | 2 |
| [B2.2](B2.2.md) | Write the draft builder | 2 |
| [B2.3](B2.3.md) | Write the dialog order | 2 |
| [B2.4](B2.4.md) | Write the reply strings | 2 |
| [B2.5](B2.5.md) | Write the turn route | 2 |
| [B2.6](B2.6.md) | Add the global intents | 2 |
| [B2.7](B2.7.md) | Test the typed hero path end to end | 2 |
| [B3.1](B3.1.md) | Add the clarification flows | 3 |
| [B3.2](B3.2.md) | Write the edit route | 3 |
| [B3.3](B3.3.md) | Write the OpenAI parser | 3 |
| [B3.4](B3.4.md) | Test that the dialog does not depend on the parser | 3 |
| [B3.5](B3.5.md) | Normalize the OpenAI transcripts | 3 |
| [B3.6](B3.6.md) | Write the accuracy runner | 3 |
| [B4.1](B4.1.md) | Add the query intents and the spoken answers | 4 |
| [B4.2](B4.2.md) | Add the language policy | 4 |
| [B4.3](B4.3.md) | Add undo and the stock warning | 4 |
| [B4.4](B4.4.md) | Add the no-advice reply | 4 |
| [B5.1](B5.1.md) | Tune the lexicon from the accuracy failures | 5 |
| [B5.2](B5.2.md) | Check the reply strings in each language | 5 |
| [B5.3](B5.3.md) | Test the unclear numbers and the noise transcripts | 5 |
| [B5.4](B5.4.md) | Fix each defect in your area | 5 |

## Person C — Browser application

| ID | Task | Block |
|---|---|---|
| [C1.1](C1.1.md) | Make the React application | 1 |
| [C1.2](C1.2.md) | Add the Gujarati and Devanagari fonts | 1 |
| [C1.3](C1.3.md) | Write the tab bar and the five page shells | 1 |
| [C1.4](C1.4.md) | Write the Bolo page | 1 |
| [C1.5](C1.5.md) | Write the Setup status panel | 1 |
| [C2.1](C2.1.md) | Write the typed API client | 2 |
| [C2.2](C2.2.md) | Write the confirm card | 2 |
| [C2.3](C2.3.md) | Add Confirm and Save and Edit | 2 |
| [C2.4](C2.4.md) | Write the Khata page | 2 |
| [C2.5](C2.5.md) | Write the Stock page | 2 |
| [C2.6](C2.6.md) | Run the fresh-clone test | 2 |
| [C3.1](C3.1.md) | Record audio and send it to the transcribe route | 3 |
| [C3.2](C3.2.md) | Add the silence stop and the mic errors | 3 |
| [C3.3](C3.3.md) | Add tap-to-edit on the confirm card | 3 |
| [C3.4](C3.4.md) | Show the speech source and the transcription errors | 3 |
| [C4.1](C4.1.md) | Write the browser speech input fallback | 4 |
| [C4.2](C4.2.md) | Write the browser speech output | 4 |
| [C4.3](C4.3.md) | Write the Aaj and Report pages | 4 |
| [C4.4](C4.4.md) | Write the statement page and the share buttons | 4 |
| [C4.5](C4.5.md) | Add the Undo button | 4 |
| [C5.1](C5.1.md) | Check each page at 360 px | 5 |
| [C5.2](C5.2.md) | Run the noise test | 5 |
| [C5.3](C5.3.md) | Run the fresh-clone test on a different computer | 5 |
| [C5.4](C5.4.md) | Add the admin view | 5 |
| [C5.5](C5.5.md) | Run the 10 scenarios and the language set by hand | 5 |
| [C5.6](C5.6.md) | Walk the full demo two times and fix your defects | 5 |
