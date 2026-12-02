"""Corpus ingestion, lexical search, optional embeddings, and evaluation."""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path

HEADING = re.compile(r"^# (\d{4}) shareholder letter\s*$", re.I | re.M)
ORIGINAL = re.compile(r"^Original:\s*(https://www\.berkshirehathaway\.com/\S+)", re.M)
TOKEN = re.compile(r"[\w]+", re.UNICODE)
DEFAULT_DB = Path("data/index/letters.sqlite3")
DEFAULT_EMBED = Path("data/index/embeddings.npz")


@dataclass(frozen=True)
class Chunk:
    id: str
    year: int
    url: str
    start_line: int
    end_line: int
    text: str


def parse_corpus(raw: str, chunk_lines: int = 42, overlap_lines: int = 8) -> list[Chunk]:
    if chunk_lines < 1 or not 0 <= overlap_lines < chunk_lines:
        raise ValueError("Require chunk_lines > overlap_lines >= 0")
    headings = list(HEADING.finditer(raw))
    if not headings:
        raise ValueError("No '# YYYY shareholder letter' headings found")
    years = [int(h.group(1)) for h in headings]
    if len(years) != len(set(years)):
        raise ValueError("Duplicate annual letter headings")
    chunks: list[Chunk] = []
    for pos, head in enumerate(headings):
        end = headings[pos + 1].start() if pos + 1 < len(headings) else len(raw)
        section = raw[head.end():end]
        source = ORIGINAL.search(section)
        if source is None:
            raise ValueError(f"No original Berkshire URL for {head.group(1)}")
        prefix_lines = raw.count("\n", 0, head.end())
        lines = section.splitlines(keepends=True)
        # Remove source metadata, but retain offsets into the user's compiled text.
        relevant = [(prefix_lines + n + 1, line.strip()) for n, line in enumerate(lines)
                    if line.strip() and not line.startswith("Original:")]
        step = chunk_lines - overlap_lines
        ordinal = 0
        for start in range(0, len(relevant), step):
            window = relevant[start:start + chunk_lines]
            if not window:
                continue
            text = " ".join(line for _, line in window)
            year = int(head.group(1))
            ordinal += 1
            chunks.append(Chunk(f"{year}-{ordinal:04}", year, source.group(1),
                                window[0][0], window[-1][0], text))
            if start + chunk_lines >= len(relevant):
                break
    return chunks


def connect(db: Path = DEFAULT_DB) -> sqlite3.Connection:
    con = sqlite3.connect(db)
    con.row_factory = sqlite3.Row
    return con


def ingest(corpus: Path, db: Path = DEFAULT_DB, chunk_lines: int = 42,
           overlap_lines: int = 8) -> int:
    chunks = parse_corpus(corpus.read_text(encoding="utf-8-sig"), chunk_lines, overlap_lines)
    db.parent.mkdir(parents=True, exist_ok=True)
    with connect(db) as con:
        con.executescript("""DROP TABLE IF EXISTS chunk_fts;
            DROP TABLE IF EXISTS chunks;
            CREATE TABLE chunks(id TEXT PRIMARY KEY, year INTEGER, url TEXT,
                start_line INTEGER, end_line INTEGER, text TEXT NOT NULL);
            CREATE VIRTUAL TABLE chunk_fts USING fts5(id UNINDEXED, year, text, tokenize='unicode61');""")
        con.executemany("INSERT INTO chunks VALUES (?, ?, ?, ?, ?, ?)",
                        [(c.id, c.year, c.url, c.start_line, c.end_line, c.text) for c in chunks])
        con.executemany("INSERT INTO chunk_fts(id, year, text) VALUES (?, ?, ?)",
                        [(c.id, str(c.year), c.text) for c in chunks])
    return len(chunks)


def _fetch(con: sqlite3.Connection, ids: list[str]) -> list[Chunk]:
    if not ids:
        return []
    rows = con.execute(f"SELECT * FROM chunks WHERE id IN ({','.join('?' for _ in ids)})", ids)
    by_id = {r["id"]: Chunk(**dict(r)) for r in rows}
    return [by_id[i] for i in ids]


def lexical(question: str, db: Path, limit: int = 30) -> list[str]:
    terms = TOKEN.findall(question.lower())
    if not terms:
        return []
    # Quoted tokens avoid exposing FTS5 syntax in user queries. OR tolerates paraphrases.
    query = " OR ".join('"' + t.replace('"', '') + '"' for t in terms)
    with connect(db) as con:
        rows = con.execute("""SELECT id FROM chunk_fts WHERE chunk_fts MATCH ?
            ORDER BY bm25(chunk_fts) LIMIT ?""", (query, limit))
        return [r["id"] for r in rows]


def _fingerprint(chunks: list[Chunk]) -> str:
    h = hashlib.sha256()
    for c in chunks:
        h.update(c.id.encode()); h.update(c.text.encode())
    return h.hexdigest()


def build_embeddings(db: Path, path: Path = DEFAULT_EMBED,
                     model_name: str = "sentence-transformers/all-MiniLM-L6-v2") -> int:
    import numpy as np
    from sentence_transformers import SentenceTransformer
    with connect(db) as con:
        chunks = [Chunk(**dict(row)) for row in con.execute("SELECT * FROM chunks ORDER BY id")]
    if not chunks:
        raise ValueError("Ingest the corpus first")
    model = SentenceTransformer(model_name)
    vectors = model.encode([c.text for c in chunks], batch_size=32,
                           normalize_embeddings=True, show_progress_bar=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(path, vectors=vectors, ids=np.array([c.id for c in chunks]),
                        model=model_name, corpus_hash=_fingerprint(chunks))
    return len(chunks)


def dense(question: str, db: Path, path: Path = DEFAULT_EMBED, limit: int = 30) -> list[str]:
    import numpy as np
    from sentence_transformers import SentenceTransformer
    with np.load(path, allow_pickle=False) as index:
        ids = index["ids"].tolist()
        model_name = str(index["model"])
        expected = str(index["corpus_hash"])
        with connect(db) as con:
            chunks = [Chunk(**dict(row)) for row in con.execute("SELECT * FROM chunks ORDER BY id")]
        if expected != _fingerprint(chunks) or ids != [c.id for c in chunks]:
            raise ValueError("Embedding index is stale; run embed again")
        vec = SentenceTransformer(model_name).encode([question], normalize_embeddings=True)[0]
        scores = index["vectors"] @ vec
        return [ids[int(i)] for i in np.argsort(-scores)[:limit]]


def rrf(rankings: list[list[str]], k: int = 60) -> list[str]:
    scores: dict[str, float] = {}
    for ranking in rankings:
        for rank, id_ in enumerate(ranking, start=1):
            scores[id_] = scores.get(id_, 0.0) + 1 / (k + rank)
    return sorted(scores, key=lambda id_: (-scores[id_], id_))


def search(question: str, db: Path = DEFAULT_DB, mode: str = "bm25",
           top_k: int = 5, embeddings: Path = DEFAULT_EMBED) -> list[Chunk]:
    if top_k < 1:
        raise ValueError("top_k must be positive")
    if mode not in {"bm25", "dense", "hybrid"}:
        raise ValueError("mode must be bm25, dense, or hybrid")
    lexical_ids = lexical(question, db) if mode != "dense" else []
    dense_ids = dense(question, db, embeddings) if mode != "bm25" else []
    ids = rrf([lexical_ids, dense_ids]) if mode == "hybrid" else (lexical_ids or dense_ids)
    with connect(db) as con:
        return _fetch(con, ids[:top_k])


def evaluate(gold: Path, db: Path = DEFAULT_DB, mode: str = "bm25",
             top_k: int = 5) -> dict:
    cases = [json.loads(line) for line in gold.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not cases:
        raise ValueError("Gold set is empty")
    hits = reciprocal = 0.0
    failures = []
    for case in cases:
        ranked = search(case["question"], db, mode, top_k)
        phrase = " ".join(case["evidence"].casefold().split())
        rank = next((i for i, c in enumerate(ranked, 1) if c.year == case["year"]
                     and phrase in " ".join(c.text.casefold().split())), None)
        if rank:
            hits += 1; reciprocal += 1 / rank
        else:
            failures.append({"question": case["question"], "expected_year": case["year"],
                             "retrieved_ids": [c.id for c in ranked]})
    return {"mode": mode, "top_k": top_k, "n": len(cases),
            "recall_at_k": hits / len(cases), "mrr_at_k": reciprocal / len(cases),
            "failures": failures}
