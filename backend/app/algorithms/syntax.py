"""Sentence-structure analysis backed by spaCy with a deterministic fallback."""

from __future__ import annotations

import re
from functools import lru_cache
from typing import Any, Literal
from uuid import uuid4

from app.algorithms.text import split_sentences
from app.schemas.labs import (
    DependencyNode,
    GrammarNote,
    SyntaxClause,
    SyntaxSpan,
)

SpanRole = Literal["main", "modifier", "connector"]
SYNTAX_ALGORITHM_VERSION = "syntax-v3"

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
MARKER_PATTERN = re.compile(
    r"\b("
    + "|".join(sorted(SUBCORDINATORS | RELATIVE_MARKERS, key=len, reverse=True))
    + r")\b",
    re.IGNORECASE,
)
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

CLAUSE_LABELS = {
    "advcl": "ADVERBIAL",
    "advmod": "ADVERBIAL",
    "relcl": "RELATIVE",
    "acl": "RELATIVE",
    "ccomp": "OBJECT CLAUSE",
    "xcomp": "COMPLEMENT",
    "csubj": "SUBJECT CLAUSE",
    "csubjpass": "SUBJECT CLAUSE",
    "conj": "COORDINATE",
}
CLAUSE_EXPLANATIONS = {
    "advcl": "状语从句，补充原因、时间、条件、让步或方式。",
    "advmod": "状语修饰成分，说明动作发生的方式或条件。",
    "relcl": "关系从句，修饰前面的名词。",
    "acl": "非限定修饰从句，补充说明名词。",
    "ccomp": "宾语从句或补语从句，充当谓语后的完整命题。",
    "xcomp": "非限定补语，与主句谓语共同表达完整意义。",
    "csubj": "从句主语，整个从句承担主语功能。",
    "csubjpass": "被动结构中的从句主语。",
    "conj": "并列成分，与前面的词语或谓语同级。",
}
SUBJECT_DEPS = {"nsubj", "nsubjpass", "csubj", "csubjpass"}
OBJECT_DEPS = {"dobj", "obj", "attr", "oprd", "dative", "prep"}


@lru_cache(maxsize=1)
def _load_nlp_cached() -> Any | None:
    """Load the English pipeline once when a usable model is available."""
    try:
        import spacy
    except ImportError:
        return None
    try:
        model = spacy.load("en_core_web_sm")
    except OSError:
        return None
    model.max_length = max(model.max_length, 10_000)
    return model


def _load_nlp() -> Any | None:
    """Return the pipeline, retrying later if it was not installed initially."""
    model = _load_nlp_cached()
    if model is None:
        _load_nlp_cached.cache_clear()
    return model


def analyzer_signature() -> str:
    """Identify the concrete analyzer used for cache isolation and debugging."""
    model = _load_nlp()
    if model is None:
        return f"heuristic:{SYNTAX_ALGORITHM_VERSION}"
    metadata = model.meta
    return (
        f"spacy:{metadata.get('lang', 'en')}:{metadata.get('name', 'unknown')}:"
        f"{metadata.get('version', 'unknown')}:{SYNTAX_ALGORITHM_VERSION}"
    )


def _span_text(sentence: str, start: int, end: int) -> str:
    return sentence[start:end].strip()


def _subtree_text(token: Any) -> str:
    return token.doc[token.left_edge.i : token.right_edge.i + 1].text.strip()


def _clause_label(token: Any) -> str:
    return CLAUSE_LABELS.get(token.dep_, token.dep_.upper())


def _clause_explanation(token: Any) -> str:
    base = CLAUSE_EXPLANATIONS.get(token.dep_, "从属结构，补充主干的语义。")
    if token.dep_ == "advcl" and token.children:
        mark = next((child.text for child in token.children if child.dep_ == "mark"), "")
        if mark:
            return f"由 “{mark}” 引导的{base}"
    return base


def _main_clause_from_spans(sentence: str, spans: list[SyntaxSpan]) -> str:
    parts = [sentence[span.start : span.end].strip() for span in spans if span.role == "main"]
    text = " ".join(part for part in parts if part)
    text = re.sub(r"\s+([,.;:!?])", r"\1", text)
    return text.strip(" ,;:“”\"‘’'")


def _leading_subordinate(sent: Any) -> tuple[Any, Any] | None:
    first = next((token for token in sent if not token.is_punct and not token.is_space), None)
    if first is None or first.lower_ not in SUBCORDINATORS or first.dep_ != "mark":
        return None
    comma = next(
        (
            token
            for token in sent
            if token.text == "," and token.i > first.i
        ),
        None,
    )
    return (first, comma) if comma is not None else None


def _finite_verb_score(token: Any, terminal_index: int | None = None) -> int:
    if token.is_punct or token.is_space or token.dep_ == "amod":
        return 0
    if token.dep_ in {"pcomp", "xcomp"}:
        return 0
    morphology = token.morph.to_dict()
    score = 3 if morphology.get("VerbForm") == "Fin" else 0
    if token.pos_ in {"VERB", "AUX"}:
        score += 3
    if token.lower_ in FINITE_VERBS:
        score += 2
    if token.i > 0 and token.text.lower().endswith(("s", "es", "ed")):
        score += 1
    if terminal_index is not None and token.i == terminal_index:
        score += 5
    return score


def _correct_root(
    sent: Any,
    root: Any,
    prefix: tuple[Any, Any] | None,
    clause_tokens: list[Any],
) -> Any:
    prefix_indices: set[int] = set()
    if prefix is not None:
        start, comma = prefix
        prefix_indices = set(range(start.i, comma.i + 1))
    reliable = (
        root.i not in prefix_indices
        and root.dep_ == "ROOT"
        and root.pos_ in {"VERB", "AUX"}
    )
    if reliable:
        return root
    terminal_index = next(
        (
            token.i
            for token in reversed(sent)
            if not token.is_punct and not token.is_space
        ),
        None,
    )

    subordinate_indices = {
        token.i
        for clause in clause_tokens
        for token in clause.subtree
    }
    candidates = [
        token
        for token in sent
        if token.i not in prefix_indices
        and token.i not in subordinate_indices
        and _finite_verb_score(token, terminal_index) > 0
    ]
    if not candidates:
        return root
    return max(
        candidates,
        key=lambda token: (_finite_verb_score(token, terminal_index), token.i),
    )


def _unit_from_spacy(sentence_index: int, sent: Any) -> dict:
    sentence = sent.text.strip()
    sent_start = sent.start_char
    original_root = sent.root
    clause_tokens = [
        token
        for token in sent
        if token.dep_ in CLAUSE_LABELS and token.pos_ in {"VERB", "AUX", "ADJ"}
    ]
    subordinate_prefix = _leading_subordinate(sent)
    root = _correct_root(sent, original_root, subordinate_prefix, clause_tokens)
    modifier_indices = {
        token.i
        for clause in clause_tokens
        for token in clause.subtree
    }
    modifier_owners = {
        token.i: clause
        for clause in clause_tokens
        for token in clause.subtree
    }
    connector_indices = {
        token.i
        for token in sent
        if token.dep_ in {"cc", "mark"} or token.lower_ in {"and", "but", "or", "so", "not"}
    }

    role_flags: list[tuple[SpanRole, str, str]] = [
        ("main", "MAIN", "主干或主要叙述内容。")
        for _ in sentence
    ]
    for token in sent:
        start = token.idx - sent_start
        end = start + len(token.text)
        for index in range(max(0, start), min(len(sentence), end)):
            if token.i in modifier_indices:
                owner = modifier_owners[token.i]
                role_flags[index] = (
                    "modifier",
                    _clause_label(owner),
                    _clause_explanation(owner),
                )
            if token.i in connector_indices:
                role_flags[index] = (
                    "connector",
                    "CONNECTOR",
                    "连接词或从属标记，提示逻辑关系。",
                )
    if subordinate_prefix is not None:
        mark, comma = subordinate_prefix
        for token in sent[
            mark.i - sent.start : comma.i - sent.start + 1
        ]:
            start = token.idx - sent_start
            end = start + len(token.text)
            for index in range(max(0, start), min(len(sentence), end)):
                role_flags[index] = (
                    "connector" if token.i == mark.i else "modifier",
                    "CONNECTOR" if token.i == mark.i else "ADVERBIAL",
                    (
                        "从属标记，提示主句与从句的逻辑关系。"
                        if token.i == mark.i
                        else "状语从句，补充主句的原因、时间、条件或让步。"
                    ),
                )

    spans: list[SyntaxSpan] = []
    cursor = 0
    while cursor < len(sentence):
        role, label, explanation = role_flags[cursor]
        end = cursor + 1
        while end < len(sentence) and role_flags[end] == role_flags[cursor]:
            end += 1
        if sentence[cursor:end]:
            spans.append(
                SyntaxSpan(
                    start=cursor,
                    end=end,
                    role=role,
                    label=label,
                    explanation=explanation,
                )
            )
        cursor = end

    excluded_indices = {
        token.i
        for clause in clause_tokens
        if clause.dep_ in {"advcl", "relcl", "acl", "ccomp", "csubj", "csubjpass"}
        for token in clause.subtree
    }
    if subordinate_prefix is not None:
        mark, comma = subordinate_prefix
        excluded_indices.update(range(mark.i, comma.i + 1))
    main_clause = " ".join(
        token.text
        for token in sent
        if token.i not in excluded_indices
    )
    main_clause = re.sub(r"\s+([,.;:!?])", r"\1", main_clause)
    main_clause = main_clause.strip(" ,;:“”\"‘’'")
    if not main_clause:
        main_clause = _subtree_text(root)

    clauses: list[SyntaxClause] = [
        SyntaxClause(
            id=f"sentence-{sentence_index}-main",
            text=main_clause,
            label="MAIN",
            start=0,
            end=len(sentence),
            depth=0,
        )
    ]
    manual_prefix_added = False
    clause_ids = {clause.i for clause in clause_tokens}
    for order, clause in enumerate(clause_tokens, start=1):
        depth = sum(1 for ancestor in clause.ancestors if ancestor.i in clause_ids)
        mark = next((child for child in clause.children if child.dep_ == "mark"), None)
        clause_start = min(
            clause.left_edge.idx,
            mark.idx if mark is not None else clause.left_edge.idx,
        )
        clause_end = clause.right_edge.idx + len(clause.right_edge.text)
        clauses.append(
            SyntaxClause(
                id=f"sentence-{sentence_index}-clause-{clause.i}",
                text=_span_text(sentence, clause_start - sent_start, clause_end - sent_start),
                label=_clause_label(clause),
                start=clause_start - sent_start,
                end=clause_end - sent_start,
                depth=min(depth + 1, 3),
                parent_id=f"sentence-{sentence_index}-main",
            )
        )
    if subordinate_prefix is not None:
        mark, comma = subordinate_prefix
        if not any(clause.start == mark.idx - sent_start for clause in clauses[1:]):
            manual_prefix_added = True
            clauses.append(
                SyntaxClause(
                    id=f"sentence-{sentence_index}-manual-advcl",
                    text=_span_text(
                        sentence,
                        mark.idx - sent_start,
                        comma.idx + len(comma.text) - sent_start,
                    ),
                    label="ADVERBIAL",
                    start=mark.idx - sent_start,
                    end=comma.idx + len(comma.text) - sent_start,
                    depth=1,
                    parent_id=f"sentence-{sentence_index}-main",
                )
            )

    subjects = [_subtree_text(child) for child in root.children if child.dep_ in SUBJECT_DEPS]
    objects = [_subtree_text(child) for child in root.children if child.dep_ in OBJECT_DEPS]
    if root.i != original_root.i:
        root_position = main_clause.lower().rfind(root.text.lower())
        if root_position > 0:
            subjects = [main_clause[:root_position].strip(" ,;")]
        objects = []
    dependency_children: list[DependencyNode] = []
    if subjects:
        dependency_children.append(
            DependencyNode(
                id=f"sentence-{sentence_index}-dep-subject",
                label="主语",
                role="main",
                detail="；".join(subjects),
            )
        )
    if objects:
        dependency_children.append(
            DependencyNode(
                id=f"sentence-{sentence_index}-dep-object",
                label="宾语 / 补语 / 介词短语",
                role="main",
                detail="；".join(objects),
            )
        )
    for order, clause in enumerate(clause_tokens, start=1):
        mark = next((child for child in clause.children if child.dep_ == "mark"), None)
        clause_start = min(
            clause.left_edge.idx,
            mark.idx if mark is not None else clause.left_edge.idx,
        )
        clause_end = clause.right_edge.idx + len(clause.right_edge.text)
        dependency_children.append(
            DependencyNode(
                id=f"sentence-{sentence_index}-dep-clause-{order}",
                label=f"修饰节点 · {_clause_label(clause)}",
                role="modifier",
                detail=_span_text(sentence, clause_start - sent_start, clause_end - sent_start),
            )
        )
    if manual_prefix_added and subordinate_prefix is not None:
        mark, comma = subordinate_prefix
        dependency_children.append(
            DependencyNode(
                id=f"sentence-{sentence_index}-dep-manual-advcl",
                label="修饰节点 · ADVERBIAL",
                role="modifier",
                detail=_span_text(
                    sentence,
                    mark.idx - sent_start,
                    comma.idx + len(comma.text) - sent_start,
                ),
            )
        )
    dependencies = [
        DependencyNode(
            id=f"sentence-{sentence_index}-dep-root",
            label="根节点 / 主要谓语",
            role="main",
            detail=root.text,
            children=dependency_children,
        )
    ]

    grammar_notes = [
        GrammarNote(
            role="main",
            label="MAIN",
            explanation=(
                f"谓语为 “{root.text}”。"
                + (f" 主语为 “{'；'.join(subjects)}”。" if subjects else "")
                + (f" 谓语后接 “{'；'.join(objects)}”。" if objects else "")
            ),
            evidence=main_clause,
        )
    ]
    for clause in clause_tokens:
        mark = next((child for child in clause.children if child.dep_ == "mark"), None)
        clause_start = min(
            clause.left_edge.idx,
            mark.idx if mark is not None else clause.left_edge.idx,
        )
        clause_end = clause.right_edge.idx + len(clause.right_edge.text)
        grammar_notes.append(
            GrammarNote(
                role="modifier",
                label=_clause_label(clause),
                explanation=_clause_explanation(clause),
                evidence=_span_text(sentence, clause_start - sent_start, clause_end - sent_start),
            )
        )
    if manual_prefix_added and subordinate_prefix is not None:
        mark, comma = subordinate_prefix
        grammar_notes.append(
            GrammarNote(
                role="modifier",
                label="ADVERBIAL",
                explanation=f"由 “{mark.text}” 引导的状语从句，修饰主句谓语。",
                evidence=_span_text(
                    sentence,
                    mark.idx - sent_start,
                    comma.idx + len(comma.text) - sent_start,
                ),
            )
        )

    return {
        "id": f"sentence-{sentence_index}",
        "sentence": sentence,
        "main_clause": main_clause,
        "spans": [span.model_dump() for span in spans],
        "clauses": [clause.model_dump() for clause in clauses],
        "dependencies": [node.model_dump() for node in dependencies],
        "grammar_notes": [note.model_dump() for note in grammar_notes],
    }


def _analyze_with_spacy(text: str) -> dict | None:
    nlp = _load_nlp()
    if nlp is None:
        return None
    doc = nlp(text)
    units = [
        _unit_from_spacy(index, sent)
        for index, sent in enumerate(doc.sents, start=1)
        if sent.text.strip()
    ]
    if not units:
        return None
    return _aggregate_units(text, units, provider="spacy-en-core-web-sm", mode="spaCy 依存分析")


def _heuristic_unit(sentence: str, index: int) -> dict:
    modifiers = _find_modifier_clauses(sentence)
    spans = _build_spans(sentence, modifiers)
    main_clause = _main_clause(sentence, spans)
    return {
        "id": f"sentence-{index}",
        "sentence": sentence,
        "main_clause": main_clause,
        "spans": [span.model_dump() for span in spans],
        "clauses": [clause.model_dump() for clause in _clauses(sentence, modifiers)],
        "dependencies": [
            node.model_dump()
            for node in _dependencies(sentence, modifiers, main_clause)
        ],
        "grammar_notes": [
            note.model_dump()
            for note in _grammar_notes(sentence, main_clause, modifiers)
        ],
    }


def _aggregate_units(text: str, units: list[dict], *, provider: str, mode: str) -> dict:
    spans: list[dict] = []
    clauses: list[dict] = []
    dependencies: list[dict] = []
    grammar_notes: list[dict] = []
    cursor = 0
    for unit in units:
        sentence = unit["sentence"]
        offset = text.find(sentence, cursor)
        if offset < 0:
            offset = cursor
        for span in unit["spans"]:
            spans.append({**span, "start": span["start"] + offset, "end": span["end"] + offset})
        for clause in unit["clauses"]:
            clauses.append(
                {
                    **clause,
                    "start": clause["start"] + offset,
                    "end": clause["end"] + offset,
                }
            )
        dependencies.extend(unit["dependencies"])
        grammar_notes.extend(unit["grammar_notes"])
        cursor = offset + len(sentence)
    return {
        "id": uuid4().hex,
        "sentence": text,
        "main_clause": " / ".join(unit["main_clause"] for unit in units),
        "translation": None,
        "spans": spans,
        "clauses": clauses,
        "dependencies": dependencies,
        "grammar_notes": grammar_notes,
        "sentences": units,
        "provider": provider,
        "analysis_mode": mode,
        "generated": False,
        "confidence": 0.96 if provider.startswith("spacy") else 0.62,
    }


# Compatibility helpers for deterministic fallback analysis.
def _nearest_boundary(sentence: str, start: int, limit: int) -> int:
    match = re.search(r"[,;:.!?]", sentence[start:])
    if match and start + match.start() < limit:
        following = sentence[start + match.end() :].lstrip().lower()
        if following.startswith(("not ", "but ", "rather ", "yet ")):
            return limit
        return start + match.start()
    return limit


def _find_modifier_clauses(sentence: str) -> list[Any]:
    from dataclasses import dataclass

    @dataclass(frozen=True)
    class MarkerClause:
        start: int
        end: int
        marker: str
        label: str

    markers = list(MARKER_PATTERN.finditer(sentence))
    clauses: list[MarkerClause] = []
    for index, match in enumerate(markers):
        marker = match.group(1).lower()
        next_start = markers[index + 1].start() if index + 1 < len(markers) else len(sentence)
        end = _nearest_boundary(sentence, match.end(), next_start)
        text_after = sentence[match.end() : end].strip().lower()
        if not text_after:
            continue
        if marker in SUBCORDINATORS:
            label = "ADVERBIAL"
        elif marker == "that":
            label = "NOUN / RELATIVE"
        else:
            label = "RELATIVE"
        clauses.append(MarkerClause(match.start(), end, marker, label))
    return clauses


def _build_spans(sentence: str, modifiers: list[Any]) -> list[SyntaxSpan]:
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
    return _main_clause_from_spans(sentence, spans) or sentence


def _clauses(sentence: str, modifiers: list[Any]) -> list[SyntaxClause]:
    result = [
        SyntaxClause(
            id="clause-main",
            text=_main_clause(sentence, _build_spans(sentence, modifiers)),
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


def _pick_verb(text: str) -> str:
    tokens = [match.group(1) for match in re.finditer(r"\b([A-Za-z]+)\b", text)]
    for token in tokens:
        if token.lower() in FINITE_VERBS:
            return token
    return ""


def _dependencies(
    sentence: str, modifiers: list[Any], main_clause: str
) -> list[DependencyNode]:
    root_verb = _pick_verb(main_clause)
    root_index = main_clause.lower().find(root_verb.lower()) if root_verb else -1
    subject = main_clause[:root_index].strip(" ,;") if root_index > 0 else ""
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
    sentence: str, main_clause: str, modifiers: list[Any]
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
    return notes


def _analyze_with_fallback(text: str) -> dict:
    sentences = split_sentences(text)
    if not sentences:
        sentences = [text]
    cursor = 0
    units: list[dict] = []
    for index, sentence in enumerate(sentences, start=1):
        offset = text.find(sentence, cursor)
        if offset < 0:
            offset = cursor
        units.append(_heuristic_unit(sentence, index))
        cursor = offset + len(sentence)
    return _aggregate_units(text, units, provider="local-heuristic", mode="本地启发式")


def analyze_syntax(sentence: str) -> dict:
    """Analyze each sentence with spaCy when available, otherwise fall back."""
    normalized = re.sub(r"\s+", " ", sentence).strip()
    return _analyze_with_spacy(normalized) or _analyze_with_fallback(normalized)
