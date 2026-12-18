"""EchoLearn: explain it back, fix the gap, say it in English.

Run with:  streamlit run app.py
"""
import io

import streamlit as st

import llm
import prompts
import store
import tutor

st.set_page_config(page_title="EchoLearn", page_icon="🔁", layout="centered")

DEFAULTS = dict(stage="input", source="", topic="", exp=None, check=None, rt=None,
                round_no=1, grade=None, english=None)
for key, value in DEFAULTS.items():
    st.session_state.setdefault(key, value)


def reset_topic():
    for key, value in DEFAULTS.items():
        st.session_state[key] = value


# ---------- sidebar: language, access settings, student ----------
with st.sidebar:
    st.header("EchoLearn")
    student = st.text_input("Your name", value="student1").strip() or "student1"
    language = st.selectbox("Explain in", list(prompts.LANGUAGES))
    size = st.slider("Text size", 14, 28, 18)
    st.caption("Tip: on a phone, use the keyboard's microphone button to speak your answer.")
    if llm.provider() is None:
        st.error("No API key found. Add GEMINI_API_KEY or ANTHROPIC_API_KEY (see README).")
    else:
        st.caption(f"Model provider: {llm.provider()}")
    if st.button("Start a new topic"):
        reset_topic()
        st.rerun()

st.markdown(
    f"<style>.stMarkdown p, .stMarkdown li, .stTextArea textarea {{font-size:{size}px !important;}}</style>",
    unsafe_allow_html=True,
)


# ---------- helpers ----------
@st.cache_data(show_spinner=False)
def speak(text, code):
    from gtts import gTTS

    buf = io.BytesIO()
    gTTS(text=text, lang=code).write_to_fp(buf)
    return buf.getvalue()


def read_aloud(text, key):
    if st.button("🔊 Read aloud", key=key):
        try:
            st.audio(speak(text, prompts.LANGUAGES[language]["tts"]), format="audio/mp3")
        except Exception:
            st.warning("Read-aloud needs an internet connection. Please try again.")


def run(fn, *args):
    """Call the tutor with a spinner and a friendly error message."""
    try:
        with st.spinner("Thinking..."):
            return fn(*args)
    except Exception as e:  # network, quota, bad JSON
        st.error(f"Something went wrong: {e}")
        st.stop()


def read_upload(file):
    if file.name.lower().endswith(".pdf"):
        from pypdf import PdfReader

        return "\n".join((p.extract_text() or "") for p in PdfReader(file).pages)
    return file.read().decode("utf-8", errors="ignore")


# ---------- tabs ----------
learn, progress, teacher = st.tabs(["Learn", "My progress", "Teacher view"])

with learn:
    ss = st.session_state

    # Stage 1: paste or upload the textbook text
    if ss.stage == "input":
        st.subheader("1. Add a short piece of your textbook")
        st.caption("Use one topic at a time (about 100 to 400 words works best).")
        if st.button("Use sample text"):
            ss.source = open("sample_text.txt", encoding="utf-8").read()
            ss.topic = "Computer networks basics"
        upload = st.file_uploader("Upload a .txt or .pdf", type=["txt", "pdf"])
        if upload:
            ss.source = read_upload(upload)
            ss.topic = ss.topic or upload.name.rsplit(".", 1)[0]
        ss.source = st.text_area("Or paste text here", value=ss.source, height=220)
        ss.topic = st.text_input("Topic name", value=ss.topic)
        if st.button("Explain it to me", type="primary", disabled=len(ss.source.split()) < 30):
            ss.exp = run(tutor.explain, ss.source, language)
            ss.topic = ss.topic or "Untitled topic"
            ss.stage = "explain_back"
            st.rerun()
        if len(ss.source.split()) < 30:
            st.caption("Add at least 30 words to continue.")

    # Stage 2: read the explanation, then explain it back
    elif ss.stage == "explain_back":
        st.subheader(f"2. Understand: {ss.topic}")
        st.markdown(ss.exp.get("explanation", ""))
        read_aloud(ss.exp.get("explanation", ""), key="read1")
        if ss.exp["key_terms"]:
            st.markdown("**Key terms**")
            st.table([{"English": t.get("english", ""), language: t.get("native", ""),
                       "Meaning": t.get("meaning", "")} for t in ss.exp["key_terms"]])
        with st.expander("Show the lines from your text this is based on"):
            for q in ss.exp["quotes"]:
                st.markdown(f"> {q}")
        st.subheader(f"3. Explain it back (round {ss.round_no})")
        st.caption("Close the explanation in your mind and write what you understood. "
                   f"Use {language}, English or both.")
        answer = st.text_area("Your explanation", height=180, key=f"echo_{ss.round_no}")
        if st.button("Check my understanding", type="primary", disabled=len(answer.split()) < 5):
            ss.check = run(tutor.check_understanding, ss.source, ss.exp["concepts"], answer, language)
            store.log_attempt(student, ss.topic, language, ss.exp["concepts"],
                              ss.check["covered"], ss.round_no, ss.check["score"])
            ss.stage = "feedback"
            st.rerun()

    # Stage 3: feedback on the gaps
    elif ss.stage == "feedback":
        c = ss.check
        st.subheader(f"4. Your understanding: {c['score']}%")
        st.progress(c["score"] / 100)
        st.markdown(c.get("feedback", ""))
        for item in c["covered"]:
            st.markdown(f"✅ {item}")
        for item in c["missing"]:
            st.markdown(f"❌ {item}")
        for m in c["misconceptions"]:
            st.warning(f"You said: {m.get('student_said', '')}\n\n"
                       f"Better: {m.get('correction', '')}\n\n"
                       f"From your text: \"{m.get('source_quote', '')}\"")
        if c["missing"] or c["misconceptions"]:
            if st.button("Teach me just the gaps", type="primary"):
                ss.rt = run(tutor.reteach, ss.source, c, language)
                ss.grade = None
                ss.stage = "retest"
                st.rerun()
        else:
            st.success("You understood every key idea. Now try it in English.")
            if st.button("Continue to English practice", type="primary"):
                ss.stage = "english"
                st.rerun()

    # Stage 4: reteach and quick question
    elif ss.stage == "retest":
        rt = ss.rt
        st.subheader("5. Let's fix the gap")
        st.markdown(rt.get("reteach", ""))
        st.markdown(f"**Example:** {rt.get('example', '')}")
        read_aloud(f"{rt.get('reteach', '')} {rt.get('example', '')}", key="read2")
        st.markdown(f"**Question:** {rt.get('question', '')}")
        ans = st.text_input("Your answer")
        if st.button("Check answer", disabled=not ans.strip()):
            ss.grade = run(tutor.grade_answer, rt.get("question", ""), rt.get("expected_answer", ""),
                           ans, ss.source, language)
        if ss.grade:
            (st.success if ss.grade["correct"] else st.info)(ss.grade.get("feedback", ""))
            col1, col2 = st.columns(2)
            if col1.button("Explain the whole topic again"):
                ss.round_no += 1
                ss.stage = "explain_back"
                st.rerun()
            if col2.button("Go to English practice"):
                ss.stage = "english"
                st.rerun()

    # Stage 5: say it in English
    elif ss.stage == "english":
        st.subheader("6. Now say it in English")
        st.caption("Write a short answer in English, as you would in an exam or interview.")
        text = st.text_area("Your English answer", height=160)
        if st.button("Get feedback", type="primary", disabled=len(text.split()) < 5):
            ss.english = run(tutor.english_feedback, ss.source, ss.exp["concepts"],
                             ss.exp["key_terms"], text, language)
        if ss.english:
            e = ss.english
            st.markdown("**Clearer version**")
            st.info(e.get("improved", ""))
            st.markdown("Terms used: " + (", ".join(e.get("terms_used", [])) or "none yet"))
            st.markdown("Terms to add: " + (", ".join(e.get("terms_missing", [])) or "none"))
            st.markdown(e.get("feedback", ""))
            st.caption("Press 'Start a new topic' in the sidebar to continue.")

with progress:
    rows = store.student_progress(student)
    if not rows:
        st.info("Finish one round and your progress will appear here.")
    else:
        st.dataframe([{"Topic": t, "Concept": c, "Understood": "Yes" if cov else "Not yet",
                       "Last score": s} for t, c, cov, s in rows], use_container_width=True)

with teacher:
    st.caption("Shows which ideas students miss most often in their first explanation.")
    gaps = store.class_gaps()
    if not gaps:
        st.info("No data yet.")
    else:
        st.dataframe([{"Topic": t, "Concept": c, "Attempts": n, "Missed": m,
                       "Miss rate": f"{round(100 * m / n)}%"} for t, c, n, m in gaps],
                     use_container_width=True)
        st.markdown("**Before and after (average score, first round vs latest round)**")
        st.dataframe([{"Student": s, "Topic": t, "First round": round(b or 0), "Latest round": round(a or 0)}
                      for s, t, b, a in store.before_after()], use_container_width=True)
