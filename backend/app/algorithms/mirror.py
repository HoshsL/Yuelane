"""Offline-safe MirrorRead generation with explicit fact-preservation checks."""

from __future__ import annotations

import re
from uuid import uuid4

from app.algorithms.text import extract_numbers, split_sentences, unique_preserving_order

REPLACEMENTS = (
    (r"\bapproximately\b", "about"),
    (r"\bdemonstrates\b", "shows"),
    (r"\bdemonstrate\b", "show"),
    (r"\bconsequently\b", "therefore"),
    (r"\bnevertheless\b", "however"),
    (r"\butilize\b", "use"),
    (r"\butilizes\b", "uses"),
    (r"\bpurchase\b", "buy"),
    (r"\bpurchased\b", "bought"),
    (r"\bin order to\b", "to"),
    (r"\bdue to the fact that\b", "because"),
    (r"\ba significant number of\b", "many"),
    (r"\ba substantial number of\b", "many"),
    (r"\bis designed to\b", "aims to"),
    (r"\bhas the ability to\b", "can"),
)

CONTRAST_SPLIT = re.compile(r"^(although|though|while)\s+(.+?),\s+(.+)$", re.IGNORECASE)
CAUSE_SPLIT = re.compile(r"^because\s+(.+?),\s+(.+)$", re.IGNORECASE)


def _capitalize_sentence(text: str) -> str:
    if not text:
        return text
    return text[0].upper() + text[1:]


def _case_preserving_replace(pattern: str, replacement: str, text: str) -> str:
    def replace(match: re.Match[str]) -> str:
        original = match.group(0)
        if original[:1].isupper():
            return replacement[:1].upper() + replacement[1:]
        return replacement

    return re.sub(pattern, replace, text, flags=re.IGNORECASE)


def _split_complex_sentence(sentence: str, level: str) -> str:
    raw = sentence.rstrip()
    suffix = raw[-1] if raw and raw[-1] in ".!?" else "."
    body = raw[:-1] if suffix == raw[-1:] and raw and raw[-1] in ".!?" else raw
    contrast = CONTRAST_SPLIT.match(body)
    if contrast:
        first, second = contrast.group(2), contrast.group(3)
        bridge = "But" if level == "A2" else "However,"
        return (
            f"{_capitalize_sentence(first.strip())}. "
            f"{bridge} {second.strip()}{suffix}"
        )
    cause = CAUSE_SPLIT.match(body)
    if cause:
        reason, result = cause.group(1), cause.group(2)
        return (
            f"{_capitalize_sentence(reason.strip())}. "
            f"So {result.strip()}{suffix}"
        )
    return raw


def _simplify_sentence(sentence: str, level: str) -> str:
    result = _split_complex_sentence(sentence, level)
    for pattern, replacement in REPLACEMENTS:
        result = _case_preserving_replace(pattern, replacement, result)
    if level == "B2":
        result = sentence
    return re.sub(r"\s+", " ", result).strip()


def _validate_mappings(
    mappings: list[dict],
    source_sentences: list[str],
    source_numbers: list[str],
) -> bool:
    simplified = " ".join(item["simplified"] for item in mappings)
    simplified_numbers = extract_numbers(simplified)
    mapped_sources = [item["source"].strip() for item in mappings]
    return (
        sorted(source_numbers) == sorted(simplified_numbers)
        and len(mappings) == len(source_sentences)
        and mapped_sources == source_sentences
        and all(item["source"].strip() and item["simplified"].strip() for item in mappings)
        and all(re.search(r"[A-Za-z]", item["simplified"]) and not re.search(r"[\u3400-\u9fff]", item["simplified"]) for item in mappings)
    )


def generate_mirror(
    title: str,
    text: str,
    target_level: str,
    ai_payload: dict | None = None,
) -> dict:
    source_sentences = [sentence for paragraph in re.split(r"\n\s*\n", text.strip()) for sentence in split_sentences(paragraph)]
    source_numbers = extract_numbers(text)
    provider = "local-rule-based"
    warning = None
    mappings: list[dict] = []
    explanation = None

    if ai_payload:
        candidate = ai_payload.get("segments")
        if isinstance(candidate, list):
            for index, item in enumerate(candidate):
                if not isinstance(item, dict):
                    candidate = None
                    break
                source = str(item.get("source", "")).strip()
                simplified = str(item.get("simplified", "")).strip()
                if not source or not simplified:
                    candidate = None
                    break
                mappings.append(
                    {
                        "sentence_id": f"sentence-{index + 1}",
                        "source": source,
                        "simplified": simplified,
                        "numeric_facts": extract_numbers(simplified),
                        "explanation": str(item.get("explanation", "")).strip() or None,
                    }
                )
            if candidate and _validate_mappings(
                mappings,
                source_sentences,
                source_numbers,
            ):
                provider = "ai-gateway"
                raw_explanation = ai_payload.get("explanation")
                if isinstance(raw_explanation, str):
                    explanation = raw_explanation.strip() or None
            else:
                mappings = []
                warning = "AI 输出未通过数字与来源事实校验，已退回本地规则版。"

    if not mappings:
        mappings = [
            {
                "sentence_id": f"sentence-{index + 1}",
                "source": sentence,
                "simplified": _simplify_sentence(sentence, target_level),
                "numeric_facts": extract_numbers(sentence),
                "explanation": None,
            }
            for index, sentence in enumerate(source_sentences)
        ]

    simplified = " ".join(item["simplified"] for item in mappings)
    simplified_numbers = extract_numbers(simplified)
    numbers_preserved = sorted(source_numbers) == sorted(simplified_numbers)
    if not numbers_preserved:
        mappings = [
            {
                **item,
                "simplified": item["source"],
                "numeric_facts": extract_numbers(item["source"]),
            }
            for item in mappings
        ]
        simplified = text
        simplified_numbers = extract_numbers(simplified)
        warning = "简化结果未能完整保留原文数字，已显示原文。"

    explanation_status = (
        "AI 生成的中文解释"
        if explanation
        else "未配置 AI 模型，中文解释暂不可用；原文与简化英文可使用。"
    )
    return {
        "id": uuid4().hex,
        "title": title,
        "target_level": target_level,
        "original": text,
        "simplified": simplified,
        "mappings": mappings,
        "explanation": explanation,
        "explanation_status": explanation_status,
        "fact_check": {
            "numbers_preserved": numbers_preserved,
            "sentences_covered": len(mappings) == len(source_sentences),
            "source_sentence_count": len(source_sentences),
            "mapped_sentence_count": len(mappings),
            "source_numbers": unique_preserving_order(source_numbers),
            "simplified_numbers": unique_preserving_order(simplified_numbers),
        },
        "provider": provider,
        "generated": True,
        "warning": warning,
    }
