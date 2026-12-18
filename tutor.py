"""Core tutoring logic. Pure functions: pass `ask` so tests can use a fake model."""
import prompts
from llm import ask_json


def _lang(language):
    return prompts.LANGUAGES[language]["name"]


def explain(source, language, ask=ask_json):
    data = ask(prompts.EXPLAIN.format(lang=_lang(language)), f"SOURCE TEXT:\n{source}")
    data.setdefault("key_terms", [])
    data.setdefault("quotes", [])
    data["concepts"] = [str(c) for c in data.get("concepts", [])][:5]
    return data


def check_understanding(source, concepts, student_text, language, ask=ask_json):
    user = (
        f"SOURCE TEXT:\n{source}\n\nCONCEPTS:\n"
        + "\n".join(f"- {c}" for c in concepts)
        + f"\n\nSTUDENT EXPLANATION:\n{student_text}"
    )
    data = ask(prompts.CHECK.format(lang=_lang(language)), user)
    covered = [c for c in data.get("covered", []) if c in concepts]
    # Anything the model did not confirm as covered counts as missing, so gaps are never lost.
    missing = [c for c in concepts if c not in covered]
    data["covered"], data["missing"] = covered, missing
    data.setdefault("misconceptions", [])
    try:
        data["score"] = max(0, min(100, int(data.get("score", 0))))
    except (TypeError, ValueError):
        data["score"] = round(100 * len(covered) / max(len(concepts), 1))
    return data


def reteach(source, gaps, language, ask=ask_json):
    lines = [f"- missing: {c}" for c in gaps["missing"]]
    lines += [
        f"- misconception: student said '{m.get('student_said', '')}', correct idea: {m.get('correction', '')}"
        for m in gaps["misconceptions"]
    ]
    user = f"SOURCE TEXT:\n{source}\n\nGAPS:\n" + "\n".join(lines)
    return ask(prompts.RETEACH.format(lang=_lang(language)), user)


def grade_answer(question, expected, student_answer, source, language, ask=ask_json):
    user = (
        f"SOURCE TEXT:\n{source}\n\nQUESTION: {question}\nEXPECTED ANSWER: {expected}\n"
        f"STUDENT ANSWER: {student_answer}"
    )
    data = ask(prompts.GRADE.format(lang=_lang(language)), user)
    data["correct"] = bool(data.get("correct"))
    return data


def english_feedback(source, concepts, key_terms, english_text, language, ask=ask_json):
    terms = ", ".join(t.get("english", "") for t in key_terms)
    user = (
        f"SOURCE TEXT:\n{source}\n\nCONCEPTS:\n" + "\n".join(f"- {c}" for c in concepts)
        + f"\n\nKEY TERMS: {terms}\n\nSTUDENT ENGLISH ANSWER:\n{english_text}"
    )
    return ask(prompts.ENGLISH.format(lang=_lang(language)), user)


def next_mastery(old, score):
    """Moving average so one lucky answer does not fully 'master' a topic."""
    return round(0.5 * old + 0.5 * score) if old else score
