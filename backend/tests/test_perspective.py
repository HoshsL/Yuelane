from app.algorithms.perspective import compare_perspective


def test_perspective_finds_shared_numbers_with_exact_evidence() -> None:
    reports = [
        {
            "id": "one",
            "source": "Civic Journal",
            "title": "City approves trial",
            "url": "https://example.com/one",
            "text": (
                "Northport approved a trial. The $4.20 charge aims to cut traffic by 28%."
            ),
        },
        {
            "id": "two",
            "source": "Coastal Guardian",
            "title": "Residents raise concerns",
            "url": None,
            "text": (
                "Residents are concerned about the $4.20 fee, while officials expect "
                "traffic to fall by 28%."
            ),
        },
    ]

    result = compare_perspective("Congestion charge", reports)

    assert result["common_facts"]
    assert any(fact["fact"].startswith("多篇报道共同提及") for fact in result["common_facts"])
    assert result["differences"]
    evidence = [
        item
        for fact in result["common_facts"]
        for item in fact["evidence"]
    ]
    assert {item["report_id"] for item in evidence} == {"one", "two"}
    assert all(item["quote"] for item in evidence)
    assert "原句" in result["method"]
