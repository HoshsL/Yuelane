"""Evidence-linked comparison of reports about the same event."""

from __future__ import annotations

import re
from uuid import uuid4

from app.algorithms.text import content_words, extract_numbers, split_sentences

STANCE_TERMS = {
    "supportive": {
        "benefit",
        "opportunity",
        "progress",
        "promising",
        "success",
        "improve",
        "strengthen",
        "welcome",
    },
    "cautious": {
        "concern",
        "risk",
        "uncertain",
        "delay",
        "cost",
        "careful",
        "may",
        "could",
        "monitor",
    },
    "critical": {
        "fail",
        "flawed",
        "unfair",
        "unacceptable",
        "misleading",
        "should not",
        "too slow",
    },
}

THEMES = {
    "成本与经济影响": {"cost", "funding", "price", "economic", "budget", "job"},
    "风险与安全": {"risk", "safety", "safe", "damage", "harm", "protect"},
    "执行与时间安排": {"delay", "schedule", "plan", "deadline", "implement"},
    "公平与责任": {"fair", "equity", "accountable", "responsibility", "community"},
    "环境与长期影响": {"environment", "climate", "emission", "long-term", "sustainable"},
}


def _evidence(report: dict, quote: str) -> dict:
    return {
        "report_id": report["id"],
        "report_title": report["title"],
        "source": report["source"],
        "quote": quote,
        "url": report.get("url"),
    }


def _profile(report: dict) -> dict:
    sentences = split_sentences(report["text"])
    joined = " ".join(sentences).lower()
    counts = {
        stance: sum(joined.count(term) for term in terms)
        for stance, terms in STANCE_TERMS.items()
    }
    stance_key = max(counts, key=counts.get) if max(counts.values(), default=0) else "neutral"
    stance_labels = {
        "supportive": "积极 / 支持",
        "cautious": "谨慎 / 关注风险",
        "critical": "质疑 / 批判",
        "neutral": "中性 / 以事实为主",
    }
    cues = [
        term
        for terms in STANCE_TERMS.values()
        for term in sorted(terms)
        if term in joined
    ]
    summary_sentence = sentences[0] if sentences else report["text"][:180]
    return {
        "report_id": report["id"],
        "title": report["title"],
        "source": report["source"],
        "stance": stance_labels[stance_key],
        "framing_cues": cues[:6],
        "summary": summary_sentence,
    }


def _sentence_for_token(report: dict, token: str) -> str | None:
    for sentence in split_sentences(report["text"]):
        if token.lower() in sentence.lower():
            return sentence
    return None


def _evidence_fragment(sentence: str, token: str, radius: int = 70) -> str:
    position = sentence.lower().find(token.lower())
    if position < 0:
        return sentence
    start = max(0, position - radius)
    end = min(len(sentence), position + len(token) + radius)
    if start > 0:
        boundary = sentence.find(" ", start)
        start = boundary + 1 if boundary >= 0 and boundary < position else start
    if end < len(sentence):
        boundary = sentence.rfind(" ", position + len(token), end)
        end = boundary if boundary > position else end
    fragment = sentence[start:end].strip()
    return ("…" if start > 0 else "") + fragment + ("…" if end < len(sentence) else "")


def _shared_numeric_facts(reports: list[dict]) -> list[dict]:
    token_reports: dict[str, list[tuple[dict, str]]] = {}
    for report in reports:
        for sentence in split_sentences(report["text"]):
            for number in extract_numbers(sentence):
                token_reports.setdefault(number, []).append((report, sentence))
    results = []
    for token, occurrences in token_reports.items():
        report_ids = {report["id"] for report, _ in occurrences}
        if len(report_ids) < 2:
            continue
        evidence_by_report: dict[str, dict] = {}
        for report, sentence in occurrences:
            evidence_by_report.setdefault(report["id"], _evidence(report, sentence))
        first_sentence = occurrences[0][1]
        results.append(
            {
                "fact": f"多篇报道共同提及：{_evidence_fragment(first_sentence, token)}",
                "evidence": list(evidence_by_report.values()),
            }
        )
    return results[:6]


def _shared_terms(reports: list[dict]) -> set[str]:
    sets = [content_words(report["text"]) for report in reports]
    if not sets:
        return set()
    shared = set.intersection(*sets)
    return {
        term
        for term in shared
        if len(term) >= 5 and not term.isdigit()
    }


def _shared_claim_facts(reports: list[dict], existing: set[str]) -> list[dict]:
    shared = _shared_terms(reports)
    candidates = sorted(shared, key=lambda term: (-len(term), term))[:8]
    results = []
    for term in candidates:
        if term in existing:
            continue
        evidence = []
        for report in reports:
            sentence = _sentence_for_token(report, term)
            if sentence:
                evidence.append(_evidence(report, sentence))
        if len({item["report_id"] for item in evidence}) >= 2:
            results.append(
                {
                    "fact": f"多篇报道共同出现主题词 “{term}”，需结合所引原句理解具体含义。",
                    "evidence": evidence,
                }
            )
    return results[:5]


def _difference(report: dict) -> dict | None:
    text_lower = report["text"].lower()
    best_theme = ""
    best_matches = 0
    for theme, terms in THEMES.items():
        matches = sum(1 for term in terms if term in text_lower)
        if matches > best_matches:
            best_theme = theme
            best_matches = matches
    if not best_theme:
        best_theme = "报道重点"

    sentences = split_sentences(report["text"])
    stance_terms = {term for terms in STANCE_TERMS.values() for term in terms}
    chosen = next(
        (sentence for sentence in sentences if any(term in sentence.lower() for term in stance_terms)),
        sentences[0] if sentences else report["text"][:180],
    )
    return {
        "theme": f"{report['source']} · {best_theme}",
        "summary": f"{report['source']} 把重点放在“{best_theme}”，以下原句提供可核验依据。",
        "evidence": [_evidence(report, chosen)],
    }


def compare_perspective(event: str, reports: list[dict]) -> dict:
    numeric_facts = _shared_numeric_facts(reports)
    used_numbers = {
        item["fact"].rsplit("：", 1)[-1] for item in numeric_facts
    }
    claim_facts = _shared_claim_facts(reports, used_numbers)
    differences = [
        difference
        for report in reports
        if (difference := _difference(report)) is not None
    ]
    return {
        "id": uuid4().hex,
        "event": event,
        "common_facts": numeric_facts + claim_facts,
        "differences": differences,
        "report_profiles": [_profile(report) for report in reports],
        "method": "本地证据匹配：数字、重复主题词与原句定位",
        "warning": (
            "共同主题词只说明多篇报道都提及该概念，不等同于事实一致。"
            "观点判断为基于措辞线索的辅助结果，请以所引原句为准。"
        ),
    }
