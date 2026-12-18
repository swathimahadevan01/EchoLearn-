"""Offline tests: run the whole loop with a fake model (no API key or internet needed).

    python test_logic.py
"""
import os
import tempfile

os.environ["ECHOLEARN_DB"] = os.path.join(tempfile.mkdtemp(), "test.db")

import store  # noqa: E402
import tutor  # noqa: E402

SOURCE = "Packets carry addresses. A router forwards packets. TCP reorders packets."
CONCEPTS = ["Packets carry addresses", "Routers forward packets", "TCP puts packets in order"]


def fake_explain(system, user):
    return {"explanation": "x", "concepts": CONCEPTS + ["extra1", "extra2", "extra3"]}


def fake_check(system, user):
    # Model forgets a field and returns an out-of-range score and a made-up concept.
    return {"covered": ["Packets carry addresses", "NOT A REAL CONCEPT"], "score": 150}


def test_explain_caps_concepts():
    data = tutor.explain(SOURCE, "Tamil", ask=fake_explain)
    assert len(data["concepts"]) == 5
    assert data["key_terms"] == [] and data["quotes"] == []


def test_check_never_loses_gaps():
    data = tutor.check_understanding(SOURCE, CONCEPTS, "my answer", "Hindi", ask=fake_check)
    assert data["covered"] == ["Packets carry addresses"]
    assert data["missing"] == ["Routers forward packets", "TCP puts packets in order"]
    assert data["score"] == 100  # clamped
    assert data["misconceptions"] == []


def test_bad_score_falls_back():
    data = tutor.check_understanding(
        SOURCE, CONCEPTS, "a", "Telugu", ask=lambda s, u: {"covered": CONCEPTS[:1], "score": "high"})
    assert data["score"] == 33


def test_reteach_prompt_lists_gaps():
    seen = {}

    def spy(system, user):
        seen["user"] = user
        return {"reteach": "r", "example": "e", "question": "q", "expected_answer": "a"}

    gaps = {"missing": ["TCP puts packets in order"],
            "misconceptions": [{"student_said": "TCP is a router", "correction": "TCP reorders"}]}
    tutor.reteach(SOURCE, gaps, "Tamil", ask=spy)
    assert "missing: TCP puts packets in order" in seen["user"]
    assert "TCP is a router" in seen["user"]


def test_grade_returns_bool():
    d = tutor.grade_answer("q", "a", "b", SOURCE, "Tamil", ask=lambda s, u: {"correct": "yes"})
    assert d["correct"] is True


def test_mastery():
    assert tutor.next_mastery(0, 60) == 60
    assert tutor.next_mastery(40, 80) == 60


def test_store_before_after_and_gaps():
    store.log_attempt("a", "net", "Tamil", CONCEPTS, CONCEPTS[:1], 1, 33)
    store.log_attempt("a", "net", "Tamil", CONCEPTS, CONCEPTS, 2, 100)
    store.log_attempt("b", "net", "Hindi", CONCEPTS, [], 1, 0)
    (student_a,) = [r for r in store.before_after() if r[0] == "a"]
    assert student_a[2] == 33 and student_a[3] == 100
    top = store.class_gaps()[0]
    assert top[1] in CONCEPTS[1:] and top[3] == 2  # missed by both students in round 1
    prog = dict(((t, c), cov) for t, c, cov, s in store.student_progress("a"))
    assert all(prog.values())  # latest round covered everything


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("ok", t.__name__)
    print(f"{len(tests)} tests passed")
