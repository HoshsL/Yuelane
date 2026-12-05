from app.algorithms import lexidna
from app.providers.dictionary import SEED_DICTIONARY


def _resolve(sentence: str, surface: str):
    lemma = lexidna.lemmatise(surface)
    return lexidna.resolve(sentence, surface, SEED_DICTIONARY.lookup(lemma))


def test_cue_words_select_the_verb_sense_of_address() -> None:
    resolution = _resolve("The report must address the problem of noise.", "address")

    assert resolution.chosen is not None
    assert resolution.chosen.sense_key == "address#v#deal_with"
    assert resolution.confidence >= lexidna.MIN_CONFIDENCE


def test_cue_words_select_the_location_sense_of_address() -> None:
    resolution = _resolve("Write your postal address and street on the form.", "address")

    assert resolution.chosen is not None
    assert resolution.chosen.sense_key == "address#n#location"


def test_no_evidence_is_reported_as_ambiguous() -> None:
    resolution = _resolve("The address was noted.", "address")

    assert resolution.ambiguous is True
    assert resolution.chosen is None
    assert resolution.confidence == lexidna.AMBIGUOUS_CONFIDENCE


def test_equal_support_is_reported_as_ambiguous() -> None:
    resolution = _resolve("The bank connects money and the river.", "bank")

    assert resolution.ambiguous is True
    assert len(resolution.candidates) == 2


def test_unknown_word_yields_no_candidates() -> None:
    resolution = _resolve("Nothing here is relevant.", "xyzzy")

    assert resolution.candidates == ()
    assert resolution.chosen is None


def test_evidence_for_the_verb_sense_of_matter() -> None:
    resolution = _resolve("It does not matter whether we agree.", "matter")

    assert resolution.chosen is not None
    assert resolution.chosen.sense_key == "matter#v#importance"


def test_lemmatise_handles_common_endings() -> None:
    assert lexidna.lemmatise("addressed") == "address"
    assert lexidna.lemmatise("running") == "run"
    assert lexidna.lemmatise("banks") == "bank"
    assert lexidna.lemmatise("issues") == "issue"
    assert lexidna.lemmatise("charged") == "charge"
    assert lexidna.lemmatise("studied") == "study"
