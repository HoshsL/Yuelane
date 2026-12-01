from app.algorithms.independence import assess_independence


def test_independence_score_is_weighted_and_explainable() -> None:
    result = assess_independence(
        {
            "unaided_accuracy": 80,
            "vocabulary_coverage": 70,
            "reading_speed_wpm": 180,
            "transfer_accuracy": 60,
            "assistance_dependency": 20,
        }
    )

    assert result["score"] == 78.0
    assert result["band"] == "稳步独立"
    assert len(result["dimensions"]) == 5
    assert round(sum(item["weight"] for item in result["dimensions"]), 2) == 1.0
    assert "不等同于标准化英语考试成绩" in result["disclaimer"]
