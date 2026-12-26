from kaelix_brain.pipeline.sentence_splitter import iter_sentences


def test_splits_streaming_tokens_into_sentences() -> None:
    tokens = ["Hola, ", "soy Kaelix. ", "¿Cómo ", "estás? ", "Todo bien."]
    assert list(iter_sentences(tokens)) == [
        "Hola, soy Kaelix.",
        "¿Cómo estás?",
        "Todo bien.",
    ]


def test_preserves_decimal_numbers_without_premature_split() -> None:
    tokens = ["La raíz es ", "2.", "23", ". ", "Listo."]
    assert list(iter_sentences(tokens)) == [
        "La raíz es 2.23.",
        "Listo.",
    ]


def test_ignores_empty_stream() -> None:
    assert list(iter_sentences(["", "   "])) == []
