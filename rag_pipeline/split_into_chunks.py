"""The chunker: a document's text into chunk texts, with Chonkie's recursive chunker."""

from chonkie import RecursiveChunker


def split_into_chunks(text: str, max_characters: int = 1200) -> list[str]:
    """Split a text at paragraphs, then sentences, into chunks of a limited length."""
    # The "character" tokenizer makes `chunk_size` a count of characters. Chonkie's
    # default rules split at paragraphs, then sentences, then smaller marks, and pack
    # the pieces up to the size without overlap.
    chunker = RecursiveChunker(tokenizer="character", chunk_size=max_characters)
    pieces = (chunk.text.strip() for chunk in chunker.chunk(text))
    # Chonkie returns a piece of white space alone as a chunk, which holds nothing to
    # search for.
    return [piece for piece in pieces if piece]
