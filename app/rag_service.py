"""A small, dependency-free RAG retriever for the local knowledge base."""

from __future__ import annotations

import math
import re
from collections import Counter
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent
KNOWLEDGE_BASE_DIR = PROJECT_ROOT / "knowledge_base"
SUPPORTED_SUFFIXES = {".md", ".txt"}
CHUNK_SIZE = 700
CHUNK_OVERLAP = 120


def _tokenize(text: str) -> list[str]:
    """Keep English words/numbers and CJK characters for simple lexical retrieval."""
    return re.findall(r"[a-z0-9_]+|[\u4e00-\u9fff]", text.lower())


def _chunk_text(text: str) -> list[str]:
    text = text.strip()
    if not text:
        return []

    chunks = []
    start = 0
    while start < len(text):
        end = min(len(text), start + CHUNK_SIZE)
        chunks.append(text[start:end].strip())
        if end == len(text):
            break
        start = end - CHUNK_OVERLAP
    return chunks


def load_knowledge_chunks(directory: Path | None = None) -> list[dict[str, str]]:
    directory = directory or KNOWLEDGE_BASE_DIR

    if not directory.exists():
        return []

    chunks = []
    for path in sorted(directory.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in SUPPORTED_SUFFIXES:
            continue
        text = path.read_text(encoding="utf-8")
        source = str(path.relative_to(directory)).replace("\\", "/")
        chunks.extend(
            {"source": source, "content": content}
            for content in _chunk_text(text)
        )
    return chunks


def search_knowledge_base(query: str, top_k: int = 3) -> list[dict[str, object]]:
    """Return the most relevant local document chunks using TF-IDF cosine similarity."""
    query_tokens = _tokenize(query)
    if not query_tokens or top_k < 1:
        return []

    chunks = load_knowledge_chunks()
    if not chunks:
        return []

    tokenized_chunks = [_tokenize(chunk["content"]) for chunk in chunks]
    document_frequency = Counter(
        token for tokens in tokenized_chunks for token in set(tokens)
    )
    total_documents = len(chunks)
    query_counts = Counter(query_tokens)

    def idf(token: str) -> float:
        return math.log((total_documents + 1) / (document_frequency[token] + 1)) + 1

    query_weights = {token: count * idf(token) for token, count in query_counts.items()}
    query_norm = math.sqrt(sum(weight * weight for weight in query_weights.values()))
    results = []

    for chunk, tokens in zip(chunks, tokenized_chunks):
        counts = Counter(tokens)
        chunk_weights = {token: count * idf(token) for token, count in counts.items()}
        numerator = sum(
            query_weights[token] * chunk_weights.get(token, 0)
            for token in query_weights
        )
        chunk_norm = math.sqrt(sum(weight * weight for weight in chunk_weights.values()))
        score = numerator / (query_norm * chunk_norm) if chunk_norm else 0
        if score > 0:
            results.append({**chunk, "score": round(score, 4)})

    return sorted(results, key=lambda item: item["score"], reverse=True)[:top_k]
