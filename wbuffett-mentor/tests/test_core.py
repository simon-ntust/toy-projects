from pathlib import Path

import pytest

from buffett_rag.core import evaluate, ingest, parse_corpus, rrf, search

CORPUS = """# Berkshire letters
# 1977 shareholder letter
Original: https://www.berkshirehathaway.com/letters/1977.html

We prefer return on equity capital to earnings per share.
Insurance businesses did very well.

# 2024 shareholder letter
Original: https://www.berkshirehathaway.com/letters/2024ltr.pdf

Greg Abel will replace me as CEO.
Pete Liegl founded Forest River.
"""


def test_ingest_search_and_evaluate(tmp_path: Path):
    corpus = tmp_path / "letters.txt"; corpus.write_text(CORPUS, encoding="utf-8")
    db = tmp_path / "index.sqlite3"
    assert ingest(corpus, db, chunk_lines=2, overlap_lines=0) == 2
    chunks = search("Greg Abel CEO", db)
    assert chunks and chunks[0].year == 2024
    assert chunks[0].url.endswith("2024ltr.pdf")
    gold = tmp_path / "gold.jsonl"
    gold.write_text('{"question":"Greg Abel CEO","year":2024,"evidence":"Greg Abel"}\n')
    assert evaluate(gold, db, top_k=1)["recall_at_k"] == 1


def test_duplicate_year_and_overlap():
    assert parse_corpus(CORPUS, chunk_lines=1, overlap_lines=0)[0].id == "1977-0001"
    with pytest.raises(ValueError, match="Duplicate"):
        parse_corpus(CORPUS + CORPUS)
    with pytest.raises(ValueError, match="overlap"):
        parse_corpus(CORPUS, chunk_lines=2, overlap_lines=2)


def test_rrf():
    assert rrf([["a", "b"], ["b", "c"]])[0] == "b"
