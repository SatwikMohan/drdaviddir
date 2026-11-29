from services.speech_chunker import IncrementalSpeechSegments


def test_first_natural_clause_can_start_speech_before_sentence_end():
    splitter = IncrementalSpeechSegments()
    assert splitter.push("The answer depends on the available evidence, ") == [
        "The answer depends on the available evidence,"]
    assert splitter.push("which I will explain in two parts.") == [
        "which I will explain in two parts."]
    assert splitter.finish() == []
