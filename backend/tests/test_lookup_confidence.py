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


def test_single_sense_with_a_cue_hit_is_confident() -> None:
    resolution = lexidna.resolve("An example of the problem.", "example", (_sense(("problem",)),))

    assert resolution.chosen is not None
    assert resolution.confidence == lexidna.SINGLE_SENSE_CONFIDENCE
    assert resolution.recordable is True


def test_single_sense_with_configured_cues_but_no_hit_is_not_recordable() -> None:
    """One candidate plus a cue list is still not evidence unless a cue hits."""
    resolution = lexidna.resolve("An example of the matter.", "example", (_sense(("problem",)),))

    assert resolution.chosen is not None
    assert resolution.confidence == lexidna.SINGLE_UNSUPPORTED_CONFIDENCE
    assert resolution.confidence < lexidna.MIN_CONFIDENCE
    assert resolution.recordable is False


def test_single_sense_without_cues_is_not_recordable() -> None:
    resolution = lexidna.resolve("An example of the problem.", "example", (_sense(()),))

    assert resolution.chosen is not None
    assert resolution.confidence == lexidna.SINGLE_UNSUPPORTED_CONFIDENCE
    assert resolution.recordable is False


def test_ambiguous_resolution_is_not_recordable() -> None:
    resolution = lexidna.resolve("The example was noted.", "example", ())

    assert resolution.ambiguous is True
    assert resolution.recordable is False
