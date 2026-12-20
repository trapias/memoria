"""Tests for text chunking."""

from itertools import islice

import pytest

from mcp_memoria.embeddings.chunking import (
    ChunkingConfig,
    TextChunk,
    TextChunker,
    chunk_for_embedding,
)


class TestTextChunk:
    """Tests for TextChunk dataclass."""

    def test_chunk_creation(self):
        """Test creating a text chunk."""
        chunk = TextChunk(
            text="Hello world",
            start_idx=0,
            end_idx=11,
            chunk_index=0,
        )
        assert chunk.text == "Hello world"
        assert chunk.length == 11


class TestTextChunker:
    """Tests for TextChunker."""

    def test_short_text_single_chunk(self):
        """Test that short text returns a single chunk."""
        chunker = TextChunker(ChunkingConfig(chunk_size=500, min_chunk_size=10))
        chunks = chunker.chunk("This is a short text.")

        assert len(chunks) == 1
        assert chunks[0].text == "This is a short text."

    def test_long_text_multiple_chunks(self):
        """Test that long text is split into multiple chunks."""
        config = ChunkingConfig(chunk_size=50, chunk_overlap=10, min_chunk_size=10)
        chunker = TextChunker(config)

        long_text = "This is a longer text. " * 10
        chunks = chunker.chunk(long_text)

        assert len(chunks) > 1

    @pytest.mark.parametrize(
        ("length", "expected"),
        [
            (500, [(0, 500)]),
            (501, [(0, 500), (450, 501)]),
            (950, [(0, 500), (450, 950)]),
            (951, [(0, 500), (450, 950), (900, 951)]),
        ],
    )
    def test_continuous_text_stops_at_last_window(self, length, expected, monkeypatch):
        chunker = TextChunker()
        text = ("文字列" * length)[:length]
        split = chunker._hard_split
        # Bound the regression to one extra window so a repeat cannot exhaust RAM.
        monkeypatch.setattr(
            chunker, "_hard_split", lambda *args: islice(split(*args), len(expected) + 1)
        )
        chunks = chunker.chunk(text)
        assert [(c.start_idx, c.end_idx) for c in chunks] == expected
        assert chunks[0].text + "".join(c.text[50:] for c in chunks[1:]) == text

    @pytest.mark.parametrize("overlap", [-1, 500, 501])
    def test_invalid_hard_split_step(self, overlap):
        chunker = TextChunker(ChunkingConfig(chunk_overlap=overlap))
        with pytest.raises(ValueError, match="chunk_overlap"):
            next(chunker._hard_split("x" * 501, {}, 0))

    def test_chunk_indices(self):
        """Test that chunk indices are sequential."""
        config = ChunkingConfig(chunk_size=50, min_chunk_size=10)
        chunker = TextChunker(config)

        text = "First sentence. Second sentence. Third sentence. Fourth sentence."
        chunks = chunker.chunk(text)

        for i, chunk in enumerate(chunks):
            assert chunk.chunk_index == i

    def test_empty_text(self):
        """Test empty text returns no chunks."""
        chunker = TextChunker()
        chunks = chunker.chunk("")

        assert len(chunks) == 0

    def test_whitespace_normalization(self):
        """Test that whitespace is normalized."""
        chunker = TextChunker(ChunkingConfig(min_chunk_size=10))
        text = "Text   with    extra    spaces"
        chunks = chunker.chunk(text)

        assert "  " not in chunks[0].text

    def test_estimate_chunks(self):
        """Test chunk estimation."""
        config = ChunkingConfig(chunk_size=100, chunk_overlap=10)
        chunker = TextChunker(config)

        short_text = "Short"
        long_text = "x" * 500

        assert chunker.estimate_chunks(short_text) == 1
        assert chunker.estimate_chunks(long_text) > 1


class TestChunkForEmbedding:
    """Tests for convenience chunking function."""

    def test_chunk_for_embedding(self):
        """Test chunking for embedding with context limit."""
        text = "Sample text. " * 100
        chunks = chunk_for_embedding(text, max_context=512)

        # All chunks should be under the context limit
        for chunk in chunks:
            # Rough check - actual token count may vary
            assert len(chunk.text) < 512 * 4  # ~4 chars per token
