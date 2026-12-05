from app.algorithms.mirror import generate_mirror


def test_mirror_maps_every_source_sentence_and_preserves_numbers() -> None:
    text = (
        "Although the programme is costly, it may reduce traffic by 28%. "
        "A 2026 review of 1,240 learners found that approximately 64% read more slowly."
    )

    result = generate_mirror("Traffic trial", text, "A2")

    assert result["fact_check"]["numbers_preserved"] is True
    assert result["fact_check"]["sentences_covered"] is True
    assert result["fact_check"]["source_sentence_count"] == 2
    assert len(result["mappings"]) == 2
    assert "But it may reduce traffic" in result["simplified"]
    assert result["generated"] is True
    assert sorted(result["fact_check"]["source_numbers"]) == sorted(
        result["fact_check"]["simplified_numbers"]
    )


def test_mirror_rejects_ai_output_that_changes_numbers() -> None:
    text = "The charge is $4.20 and aims to cut traffic by 28%."
    ai_payload = {
        "explanation": "测试解释",
        "segments": [
            {
                "source": text,
                "simplified": "The charge is $5.00 and aims to cut traffic by 30%.",
                "explanation": "测试",
            }
        ],
    }

    result = generate_mirror("Charge", text, "B1", ai_payload=ai_payload)

    assert result["provider"] == "local-rule-based"
    assert result["fact_check"]["numbers_preserved"] is True
    assert result["warning"] is not None


def test_mirror_rejects_chinese_in_simplified_english() -> None:
    text = "The city built 10 schools last year."
    result = generate_mirror("Schools", text, "B1", ai_payload={
        "segments": [{"source": text, "simplified": "这座城市去年建了 10 所学校。"}],
    })
    assert result["provider"] != "ai-gateway"
