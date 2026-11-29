# Recordings for the transcription evaluation (A3.3)

Put the team's recordings here. Git ignores everything in this folder except this README, so audio
and `.txt` files are never committed. `backend/scripts/stt_eval.py` reads this folder.

## One recording = two files

```
gu_01.webm      the audio (webm, ogg, mp4, m4a, wav or mp3; under 60 s and 10 MB)
gu_01.txt       the exact words said, in the script you would write them (UTF-8)
```

Name: `<lang>_<nn>[_noise].<ext>`

- `lang` is `gu`, `hi`, `hinglish` or `gu-en`. It sets the language chip: `gu` and `gu-en` → gu-IN,
  `hi` and `hinglish` → hi-IN.
- `nn` is any number.
- Add `_fan`, `_tv` or `_noise` for a recording with background noise, e.g. `gu-en_07_fan.webm`.

Use only the demo customers (Ramesh Bhai, Mohan Bhai, Suresh Patel, Amit Shah) and the demo products
(tel, chokha, aato/lot, khand, biscuit, dudh).

## Suggested set (about 20)

| File | Say |
|---|---|
| `gu-en_01` | Ramesh bhai ne 450 rupiya cash aapya ane 2 peti tel udhaar lidhu |
| `gu-en_02_fan` | Ramesh bhai ne 450 rupiya cash aapya ane 2 peti tel udhaar lidhu |
| `gu-en_03` | Amit bhai ne 200 GPay karya ane 5 packet biscuit udhaar lidha |
| `gu-en_04` | Mohan bhai e 300 cash aapya and 1 peti tel udhaar |
| `gu-en_05` | Suresh bhai ne 2 kilo khand credit par aapi |
| `gu_06` | રમેશભાઈએ ૪૫૦ આપ્યા |
| `gu_07` | અમિતભાઈ એ દોઢ હજાર ઓનલાઇન જમા કર્યા |
| `gu_08` | મોહનભાઈને ૨ પેટી તેલ ઉધાર આપ્યું |
| `gu_09` | ૫ બોરી લોટ આવ્યો |
| `gu_10_tv` | રમેશભાઈ એ ૫૦૦ રોકડા આપ્યા અને ૩ પેકેટ બિસ્કિટ ઉધાર લીધા |
| `gu_11` | સુરેશભાઈ નું કેટલું બાકી છે? |
| `hi_12` | रमेश भाई ने 500 रुपये जमा किए |
| `hi_13` | मोहन भाई को 2 पैकेट दूध उधार दिया |
| `hi_14_fan` | Suresh bhai ne dhai sau rupaye nakad diye |
| `hi_15` | 5 kilo chawal cash mein becha |
| `hinglish_16` | Ramesh bhai ka 1,850 payment phonepe se aaya |
| `hinglish_17` | Today total cash kitna aaya? |
| `hinglish_18` | Atta nu stock kitna bacha hai? |
| `gu-en_19` | Ramesh bhai ne saadi chaar so rupiya aapya |
| `gu-en_20` | Mohan ne 13 packet biscuit udhaar |

Write the `.txt` with the words as said. If you say "saadi chaar so", write that, not "450".

## Run

```
cd backend
python scripts/stt_eval.py --dry-run        # lists what it found; no API calls
python scripts/stt_eval.py --set-default    # runs, writes docs/stt-eval.md, sets the default model
```

The key comes from the repo `.env` (`OPENAI_API_KEY`) and is never printed.
