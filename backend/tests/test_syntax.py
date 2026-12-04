import pytest

from app.algorithms import syntax


def require_spacy() -> None:
    if syntax._load_nlp() is None:
        pytest.skip("en_core_web_sm is not installed; CI installs the pinned model")


def test_syntax_returns_main_clause_and_foldable_modifiers() -> None:
    require_spacy()
    sentence = (
        "Although attention is often described as a scarce resource, "
        "research on sustained reading suggests that focus is shaped by practice."
    )

    result = syntax.analyze_syntax(sentence)
    unit = result["sentences"][0]

    assert "research on sustained reading suggests" in unit["main_clause"]
    assert len(unit["clauses"]) >= 2
    assert any(span["role"] == "modifier" for span in unit["spans"])
    assert "described as a scarce resource" in unit["clauses"][1]["text"]
    assert not any(clause["text"].startswith("as ") for clause in unit["clauses"])
    assert " , " not in unit["main_clause"]
    assert unit["dependencies"][0]["detail"] == "suggests"
    assert result["provider"] == "spacy-en-core-web-sm"
    assert result["generated"] is False
    assert 0 <= result["confidence"] <= 1


def test_syntax_spans_cover_the_original_sentence() -> None:
    sentence = "The policy, which began in March, reduced traffic by 28%."

    result = syntax.analyze_syntax(sentence)
    unit = result["sentences"][0]

    spans = unit["spans"]
    assert spans[0]["start"] == 0
    assert spans[-1]["end"] == len(sentence)
    assert all(
        left["end"] <= right["start"]
        for left, right in zip(spans, spans[1:])
    )


def test_multi_sentence_input_keeps_each_sentence_separate() -> None:
    require_spacy()
    sentence = (
        "We see well-intentioned policy leave unintentional consequences, says Niu. "
        "Because land is cheaper in low-income communities, the added cost increases."
    )

    result = syntax.analyze_syntax(sentence)

    assert len(result["sentences"]) == 2
    assert result["provider"] == "spacy-en-core-web-sm"
    roots = [unit["dependencies"][0]["detail"] for unit in result["sentences"]]
    assert roots == ["says", "increases"]
    assert "the added cost increases" in result["sentences"][1]["main_clause"]


def test_heuristic_fallback_still_returns_a_usable_structure(monkeypatch) -> None:
    monkeypatch.setattr(syntax, "_load_nlp", lambda: None)

    result = syntax.analyze_syntax("The policy, which began in March, reduced traffic.")

    assert result["provider"] == "local-heuristic"
    assert result["sentences"]
