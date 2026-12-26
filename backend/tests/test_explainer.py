import json
from types import SimpleNamespace

from agent import explainer


def test_explain_problem_uses_the_llm_answer(monkeypatch):
    """Regression: missing imports made every call fall back to placeholder text."""
    answer = [{"label": label, "body": f"{label} body"} for label in ("Formula", "Example", "Answer")]
    llm = SimpleNamespace(invoke=lambda messages: SimpleNamespace(content=json.dumps(answer)))
    monkeypatch.setattr(explainer, "build_fast_llm", lambda: llm)

    assert explainer.explain_problem("2+2", "Addition", "adding") == answer
