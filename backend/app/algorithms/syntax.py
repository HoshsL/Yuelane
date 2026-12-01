"""Deterministic sentence-structure analysis used when no syntax model is available."""

from __future__ import annotations

import re
from dataclasses import dataclass
from uuid import uuid4

from app.schemas.labs import (
    DependencyNode,
    GrammarNote,
    SyntaxClause,
    SyntaxSpan,
)

SUBCORDINATORS = {
    "although",
    "though",
    "because",
    "since",
    "while",
    "when",
    "if",
    "unless",
    "after",
    "before",
    "whereas",
}
RELATIVE_MARKERS = {"that", "which", "who", "whom", "whose", "where", "when"}
CONNECTORS = {"and", "but", "or", "yet", "so", "not"}
MARKER_PATTERN = re.compile(
    r"\b(" + "|".join(sorted(SUBCORDINATORS | RELATIVE_MARKERS, key=len, reverse=True)) + r")\b",
    re.IGNORECASE,
)
CLAUSE_END = re.compile(r"[,;:.!?]")
FINITE_VERBS = {
    "am",
    "are",
    "be",
    "became",
    "become",
    "began",
    "begin",
    "can",
    "could",
    "did",
    "do",
    "does",
    "found",
    "had",
    "has",
    "have",
    "is",
    "made",
    "make",
    "may",
    "might",
    "must",
    "need",
    "remains",
    "said",
    "say",
    "show",
    "shows",
    "suggest",
    "suggests",
    "was",
    "were",
    "will",
    "would",
}


@dataclass(frozen=True)
class MarkerClause:
    start: int
    end: int
    marker: str
    label: str


def _nearest_boundary(sentence: str, start: int, limit: int) -> int:
    match = CLAUSE_END.search(sentence, start)
    if match and match.start() < limit:
        following = sentence[match.end() :].lstrip().lower()
        if following.startswith(("not ", "but ", "rather ", "yet ")):
            return limit
        return match.start()
    return limit


def _find_modifier_clauses(sentence: str) -> list[MarkerClause]:
    markers = list(MARKER_PATTERN.finditer(sentence))
    clauses: list[MarkerClause] = []
    for index, match in enumerate(markers):
        marker = match.group(1).lower()
        next_start = markers[index + 1].start() if index + 1 < len(markers) else len(sentence)
        end = _nearest_boundary(sentence, match.end(), next_start)
        text_after = sentence[match.end() : end].strip().lower()
        if not text_after or marker in CONNECTORS:
            continue
        if marker in SUBCORDINATORS:
            label = "ADVERBIAL" if marker != "as" else "CAUSE / MANNER"
        elif marker == "that":
            label = "NOUN / RELATIVE"
        else:
            label = "RELATIVE"
        clauses.append(MarkerClause(match.start(), end, marker, label))

    # A later marker that falls inside an earlier marker clause is nested.
    non_overlapping: list[MarkerClause] = []
    for clause in clauses:
        if non_overlapping and clause.start < non_overlapping[-1].end:
            continue
        non_overlapping.append(clause)
    return non_overlapping


def _span_text(sentence: str, start: int, end: int) -> str:
    return sentence[start:end].strip()


def _pick_verb(text: str) -> str:
    tokens = [match.group(1) for match in re.finditer(r"\b([A-Za-z]+)\b", text)]
    for token in tokens:
        if token.lower() in FINITE_VERBS:
            return token
    for token in tokens:
        lower = token.lower()
        if len(lower) > 4 and lower.endswith(("ed", "es", "s")):
            return token
    return ""


def _build_spans(sentence: str, modifiers: list[MarkerClause]) -> list[SyntaxSpan]:
    spans: list[SyntaxSpan] = []
    cursor = 0
    for clause in modifiers:
        if clause.start > cursor:
            spans.append(
                SyntaxSpan(
                    start=cursor,
                    end=clause.start,
                    role="main",
                    label="MAIN",
                    explanation="主干或主要叙述内容。",
                )
            )
        spans.append(
            SyntaxSpan(
                start=clause.start,
                end=clause.end,
                role="modifier",
                label=clause.label,
                explanation=f"由 “{clause.marker}” 引导的修饰或从属结构。",
            )
        )
        cursor = clause.end
    if cursor < len(sentence):
        spans.append(
            SyntaxSpan(
                start=cursor,
                end=len(sentence),
                role="main",
                label="MAIN",
                explanation="主干或主要叙述内容。",
            )
        )
    return spans


def _main_clause(sentence: str, spans: list[SyntaxSpan]) -> str:
    main_parts = [
        sentence[span.start : span.end].strip()
        for span in spans
        if span.role == "main"
    ]
    candidate = " ".join(part for part in main_parts if part)
    candidate = re.sub(r"^[,;:\s]+|[,;:\s]+$", "", candidate)
    candidate = re.sub(r"\s+([,;:.!?])", r"\1", candidate)
    return candidate or sentence


def _clauses(sentence: str, modifiers: list[MarkerClause]) -> list[SyntaxClause]:
    result = [
        SyntaxClause(
            id="clause-main",
            text=_main_clause(
                sentence,
                _build_spans(sentence, modifiers),
            ),
            label="MAIN",
            start=0,
            end=len(sentence),
            depth=0,
        )
    ]
    for index, clause in enumerate(modifiers, start=1):
        result.append(
            SyntaxClause(
                id=f"clause-{index}",
                text=_span_text(sentence, clause.start, clause.end),
                label=clause.label,
                start=clause.start,
                end=clause.end,
                depth=1,
                parent_id="clause-main",
            )
        )
    return result


def _dependencies(
    sentence: str, modifiers: list[MarkerClause], main_clause: str
) -> list[DependencyNode]:
    root_verb = _pick_verb(main_clause)
    root_index = main_clause.lower().find(root_verb.lower()) if root_verb else -1
    subject = main_clause[:root_index].strip(" ,;") if root_index > 0 else "未可靠识别"
    remainder = main_clause[root_index + len(root_verb) :].strip(" ,;") if root_verb else ""
    children: list[DependencyNode] = []
    if subject:
        children.append(
            DependencyNode(
                id="dep-subject",
                label="主语",
                role="main",
                detail=subject,
            )
        )
    if remainder:
        children.append(
            DependencyNode(
                id="dep-object",
                label="谓语后续 / 宾语或补语",
                role="main",
                detail=remainder,
            )
        )
    for index, clause in enumerate(modifiers, start=1):
        children.append(
            DependencyNode(
                id=f"dep-modifier-{index}",
                label=f"修饰节点 · {clause.label}",
                role="modifier",
                detail=_span_text(sentence, clause.start, clause.end),
            )
        )
    return [
        DependencyNode(
            id="dep-root",
            label="根节点 / 主要谓语",
            role="main",
            detail=root_verb or "未可靠识别",
            children=children,
        )
    ]


def _grammar_notes(
    sentence: str, main_clause: str, modifiers: list[MarkerClause]
) -> list[GrammarNote]:
    notes = [
        GrammarNote(
            role="main",
            label="MAIN",
            explanation="先定位可独立表达主要事件的有限谓语，再沿主语和宾语理解核心意思。",
            evidence=main_clause,
        )
    ]
    for clause in modifiers:
        notes.append(
            GrammarNote(
                role="modifier",
                label=clause.label,
                explanation=(
                    f"“{clause.marker}” 引出从属或修饰内容。先读主干，再恢复这部分补充信息。"
                ),
                evidence=_span_text(sentence, clause.start, clause.end),
            )
        )
    connector_matches = [
        match.group(0)
        for match in re.finditer(r"\b(and|but|or|yet|so|not)\b", sentence, re.IGNORECASE)
    ]
    if connector_matches:
        notes.append(
            GrammarNote(
                role="connector",
                label="CONNECTIVE",
                explanation="连接词提示并列、转折或否定的逻辑关系。",
                evidence="、".join(dict.fromkeys(connector_matches)),
            )
        )
    return notes


def analyze_syntax(sentence: str) -> dict:
    """Return a conservative structural view; the mode is explicit in the payload."""
    normalized = re.sub(r"\s+", " ", sentence).strip()
    modifiers = _find_modifier_clauses(normalized)
    spans = _build_spans(normalized, modifiers)
    main_clause = _main_clause(normalized, spans)
    clause_count = max(1, len(modifiers))
    confidence = min(0.88, 0.52 + clause_count * 0.04)
    return {
        "id": uuid4().hex,
        "sentence": normalized,
        "main_clause": main_clause,
        "translation": None,
        "spans": [span.model_dump() for span in spans],
        "clauses": [clause.model_dump() for clause in _clauses(normalized, modifiers)],
        "dependencies": [
            node.model_dump() for node in _dependencies(normalized, modifiers, main_clause)
        ],
        "grammar_notes": [
            note.model_dump() for note in _grammar_notes(normalized, main_clause, modifiers)
        ],
        "provider": "local-heuristic",
        "analysis_mode": "本地启发式",
        "generated": False,
        "confidence": round(confidence, 2),
    }
