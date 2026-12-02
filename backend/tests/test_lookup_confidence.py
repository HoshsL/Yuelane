from app.algorithms import lexidna
from app.providers.dictionary import SenseRecord


def _sense(cues: tuple[str, ...]) -> SenseRecord:
    return SenseRecord(
        sense_key="example#n#only",
        lemma="example",
        pos="n",
        definition_zh="示例",
        definition_en=None,
        cues=cues,
    )


def test_single_sense_with_cues_is_confident() -> None:
    resolution = lexidna.resolve("An example of the problem.", "example", (_sense(("problem",)),))

    assert resolution.chosen is not None
    assert resolution.confidence == lexidna.SINGLE_SENSE_CONFIDENCE


def test_single_sense_without_cues_stays_below_the_tracking_threshold() -> None:
    """A bare glossary line must not be recorded as a certain sense."""
    resolution = lexidna.resolve("An example of the problem.", "example", (_sense(()),))

    assert resolution.chosen is not None
    assert resolution.confidence == lexidna.SINGLE_UNSUPPORTED_CONFIDENCE
    assert resolution.confidence < lexidna.MIN_CONFIDENCE
