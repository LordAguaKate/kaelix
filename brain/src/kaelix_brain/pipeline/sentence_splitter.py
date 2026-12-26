import re
from collections.abc import Iterable, Iterator

_SENTENCE_BOUNDARY = re.compile(r"(?:[.!?…]+\s+|\n+)")


def iter_sentences(tokens: Iterable[str]) -> Iterator[str]:
    """Agrupa tokens en streaming y emite frases completas sin cortar decimales."""
    buffer = ""
    for token in tokens:
        buffer += token
        while (match := _SENTENCE_BOUNDARY.search(buffer)) is not None:
            sentence = buffer[: match.end()].strip()
            buffer = buffer[match.end() :]
            if sentence:
                yield sentence

    remainder = buffer.strip()
    if remainder:
        yield remainder
