"""Dictionary provider interface and the local seed dictionary.

The provider is an adapter boundary: the full ECDICT import, a remote service or
a model-backed dictionary can replace ``SeedDictionary`` without changing the
lexicon API. The seed set is intentionally small and hand-written so that the
differentiation features can be demonstrated without shipping a large corpus
whose licensing is unresolved.
"""

from dataclasses import dataclass, field
from typing import Protocol


@dataclass(frozen=True)
class SenseRecord:
    """One dictionary sense with the cues that discriminate it."""

    sense_key: str
    lemma: str
    pos: str | None
    definition_zh: str
    definition_en: str | None = None
    cues: tuple[str, ...] = field(default_factory=tuple)


class DictionaryProvider(Protocol):
    """Look up the senses of a lemma."""

    def lookup(self, lemma: str) -> tuple[SenseRecord, ...]:
        """Return every known sense of ``lemma``; empty when unknown."""


class SeedDictionary:
    """A small in-process dictionary with discriminating cue words."""

    def __init__(self, senses: tuple[SenseRecord, ...]) -> None:
        index: dict[str, list[SenseRecord]] = {}
        for sense in senses:
            index.setdefault(sense.lemma, []).append(sense)
        self._index = {lemma: tuple(items) for lemma, items in index.items()}

    def lookup(self, lemma: str) -> tuple[SenseRecord, ...]:
        return self._index.get(lemma, ())

    def lemmas(self) -> tuple[str, ...]:
        return tuple(sorted(self._index))


SEED_SENSES: tuple[SenseRecord, ...] = (
    SenseRecord(
        "address#n#location",
        "address",
        "n",
        "地址；住址",
        "the details of where someone lives",
        ("lives", "home", "street", "postal", "mail"),
    ),
    SenseRecord(
        "address#v#deal_with",
        "address",
        "v",
        "处理；应对",
        "to deal with a problem or issue",
        ("problem", "issue", "concern", "challenge", "crisis", "question"),
    ),
    SenseRecord(
        "bank#n#finance",
        "bank",
        "n",
        "银行",
        "an institution that holds money",
        ("money", "account", "loan", "deposit", "interest", "payment"),
    ),
    SenseRecord(
        "bank#n#riverside",
        "bank",
        "n",
        "河岸",
        "the land alongside a river",
        ("river", "water", "shore", "current", "flood"),
    ),
    SenseRecord(
        "charge#v#bill",
        "charge",
        "v",
        "收费；要价",
        "to ask an amount of money for something",
        ("fee", "price", "cost", "amount", "pay", "dollar"),
    ),
    SenseRecord(
        "charge#n#accusation",
        "charge",
        "n",
        "指控",
        "a formal accusation of a crime",
        ("crime", "court", "accuse", "prosecutor", "trial"),
    ),
    SenseRecord(
        "charge#v#power",
        "charge",
        "v",
        "充电",
        "to put electricity into a battery",
        ("battery", "phone", "power", "electric", "plug"),
    ),
    SenseRecord(
        "light#n#illumination",
        "light",
        "n",
        "光；光线",
        "visible energy that lets things be seen",
        ("sun", "bright", "dark", "window", "lamp", "shadow"),
    ),
    SenseRecord(
        "light#adj#weight",
        "light",
        "adj",
        "轻的",
        "not heavy",
        ("weight", "heavy", "carry", "lift"),
    ),
    SenseRecord(
        "run#v#operate",
        "run",
        "v",
        "经营；管理",
        "to manage or operate something",
        ("company", "business", "store", "operation", "manage"),
    ),
    SenseRecord(
        "run#v#move_fast",
        "run",
        "v",
        "跑",
        "to move quickly on foot",
        ("fast", "race", "distance", "mile", "sprint"),
    ),
    SenseRecord(
        "issue#n#topic",
        "issue",
        "n",
        "问题；议题",
        "an important topic or problem for debate",
        ("problem", "debate", "concern", "policy", "public"),
    ),
    SenseRecord(
        "issue#v#publish",
        "issue",
        "v",
        "发布；发行",
        "to officially publish or supply something",
        ("statement", "report", "stamp", "notice", "release"),
    ),
    SenseRecord(
        "sense#n#meaning",
        "sense",
        "n",
        "意义；含义",
        "the meaning of a word or expression",
        ("meaning", "word", "phrase", "definition"),
    ),
    SenseRecord(
        "sense#n#feeling",
        "sense",
        "n",
        "感觉",
        "a feeling about something",
        ("feel", "smell", "taste", "touch", "intuition"),
    ),
    SenseRecord(
        "matter#v#importance",
        "matter",
        "v",
        "要紧；有关系",
        "to be important",
        ("important", "significant", "care", "whether"),
    ),
    SenseRecord(
        "matter#n#substance",
        "matter",
        "n",
        "物质",
        "physical substance",
        ("physical", "solid", "particle", "material"),
    ),
)

SEED_DICTIONARY = SeedDictionary(SEED_SENSES)
