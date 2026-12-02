"""Build answerable questions from local text and dictionary entries."""

import re
from dataclasses import dataclass
from random import SystemRandom

from app.algorithms.text import split_sentences, words

_NUMBER = re.compile(r"(?<![\w.,-])(?:0|[1-9]\d{0,5})%?(?![\w%-]|[.,]\d)")
_CAUSE = re.compile(r"^(?P<fact>.+?)\s+because\s+(?P<cause>[^,;.!?]+)[.!?]?$", re.IGNORECASE)
_RANDOM = SystemRandom()


@dataclass(frozen=True)
class Question:
    prompt: str
    context: str
    options: list[str]
    answer: int
    evidence: str


def choice(prompt: str, context: str, answer: str, alternatives: list[str], evidence: str) -> Question:
    options = list(dict.fromkeys([answer, *alternatives]))[:4]
    _RANDOM.shuffle(options)
    return Question(prompt, context, options, options.index(answer), evidence)


def comprehension_questions(paragraphs: list[str]) -> list[Question]:
    """Check details and explicit reasons with answers in the source sentences."""
    questions = []
    causes: list[tuple[str, str, str]] = []
    for paragraph in paragraphs:
        for sentence in split_sentences(paragraph):
            cause = _CAUSE.fullmatch(sentence)
            if cause and len(words(cause["fact"])) >= 4 and 3 <= len(words(cause["cause"])) <= 25:
                causes.append((cause["fact"], cause["cause"].strip(), sentence))
            numbers = list(_NUMBER.finditer(sentence))
            if len(numbers) != 1 or not 6 <= len(words(sentence)) <= 70:
                continue
            match = numbers[0]
            answer = match.group()
            percent = answer.endswith("%")
            value = int(answer.rstrip("%"))
            if percent and value > 100:
                continue
            distance = max(1, value // 10)
            neighbors = [value + change * distance for change in (-2, -1, 1, 2, 3)]
            alternatives = [
                f"{option}{'%' if percent else ''}"
                for option in neighbors if 0 <= option <= (100 if percent else 999999)
            ]
            if len(alternatives) < 2:
                continue
            questions.append(choice(
                "原文在这里给出了哪个数值？",
                sentence[:match.start()] + " […] " + sentence[match.end():],
                answer, alternatives, sentence,
            ))
            if len(questions) == 3:
                return questions
    for fact, answer, evidence in causes:
        alternatives = list(dict.fromkeys(
            item for other_fact, item, _ in causes
            if other_fact != fact and item.casefold() != answer.casefold()
        ))
        if not alternatives:
            continue
        if any(question.evidence == evidence for question in questions):
            continue
        questions.append(choice("原文给出的原因是什么？", f"{fact} because […]", answer, alternatives, evidence))
        if len(questions) == 3:
            break
    return questions
