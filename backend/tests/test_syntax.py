from app.algorithms.syntax import analyze_syntax


def test_syntax_returns_main_clause_and_foldable_modifiers() -> None:
    sentence = (
        "Although attention is often described as a scarce resource, "
        "research on sustained reading suggests that focus is shaped by practice."
    )

    result = analyze_syntax(sentence)

    assert "research on sustained reading suggests" in result["main_clause"]
    assert len(result["clauses"]) >= 2
    assert any(span["role"] == "modifier" for span in result["spans"])
    assert "described as a scarce resource" in result["clauses"][1]["text"]
    assert not any(clause["text"].startswith("as ") for clause in result["clauses"])
    assert " , " not in result["main_clause"]
    assert result["dependencies"][0]["detail"] == "suggests"
    assert result["analysis_mode"] == "本地启发式"
    assert result["generated"] is False
    assert 0 <= result["confidence"] <= 1


def test_syntax_spans_cover_the_original_sentence() -> None:
    sentence = "The policy, which began in March, reduced traffic by 28%."

    result = analyze_syntax(sentence)

    spans = result["spans"]
    assert spans[0]["start"] == 0
    assert spans[-1]["end"] == len(sentence)
    assert all(
        left["end"] <= right["start"]
        for left, right in zip(spans, spans[1:])
    )
