# EchoLearn

**Explain it back, fix the gap, say it in English.**
A GenAI tutor for first-year college students from regional-language-medium schools
(GHCI 27 Hackathon, Accessible Learning track).

Translation tools show a textbook in another language. EchoLearn checks whether the student
actually **understood** it, finds the exact gap, reteaches only that gap, and then helps the
student answer in English.

## How it works

1. Paste or upload a short piece of your textbook (txt or pdf).
2. EchoLearn explains it in Tamil, Hindi or Telugu, keeping key English terms, with read-aloud audio.
3. The student explains the topic back in their own words (any language or a mix).
4. The model compares it with the key concepts of the text and shows what was covered, what is
   missing and any misconceptions, with quotes from the student's own text.
5. It reteaches only the gaps with an example and one question, then the student tries again.
6. The student writes an English answer and gets a clearer version plus the key terms to use.
7. Every attempt is stored per concept, which powers the progress tab and a teacher view that
   shows which ideas the class misses most and first-round vs latest-round scores.

## Run it

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .streamlit/secrets.toml.example .streamlit/secrets.toml   # then add your API key
streamlit run app.py
```

You need ONE key: `GEMINI_API_KEY` (free tier at Google AI Studio) or `ANTHROPIC_API_KEY`.
Never commit `secrets.toml` (it is in `.gitignore`).

Test the logic without any key or internet: `python test_logic.py`

## Files

| File | Purpose |
|---|---|
| `app.py` | Streamlit app (learn flow, progress tab, teacher view) |
| `tutor.py` | Explain / check / reteach / grade / English feedback logic |
| `prompts.py` | Prompts that keep answers grounded in the uploaded text |
| `llm.py` | Gemini or Claude API wrapper returning JSON |
| `store.py` | SQLite per-concept progress and class statistics |
| `test_logic.py` | Offline tests using a fake model |

## Responsible AI

- Answers must use only the uploaded text, and misconceptions quote the source.
- Concepts the model does not confirm as understood are always counted as gaps.
- Only learning progress is stored (a name you type, topic, concept, score).
- Non-English output should be reviewed by a fluent speaker before claiming a language works.

## Known limits

- Tamil, Hindi and Telugu only; more languages are a one-line change in `prompts.py`.
- Voice input uses the phone keyboard's microphone; read-aloud uses gTTS and needs internet.
- No offline mode yet: the model needs an internet connection.
- Pilot results (before/after) must be collected from real students before they are reported.

## Pilot plan

Each student learns one topic from the English text alone and an equally hard topic with
EchoLearn, then takes a short quiz on both. Compare scores, time taken and confidence.
