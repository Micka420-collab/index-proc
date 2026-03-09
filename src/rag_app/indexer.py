from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

from .models import Chunk

WORD_RE = re.compile(r"[\w\-']+")


def tokenize(text: str) -> List[str]:
    return [t.lower() for t in WORD_RE.findall(text)]


@dataclass
class RankedChunk:
    chunk: Chunk
    score: float


class HybridIndex:
    def __init__(self) -> None:
        self.chunks: List[Chunk] = []
        self.inverted: Dict[str, List[int]] = defaultdict(list)
        self.term_freqs: List[Counter[str]] = []
        self.doc_freq: Counter[str] = Counter()
        self.norms: List[float] = []

    def add_chunks(self, chunks: Iterable[Chunk]) -> None:
        for chunk in chunks:
            idx = len(self.chunks)
            self.chunks.append(chunk)
            tf = Counter(tokenize(chunk.text))
            self.term_freqs.append(tf)
            for term in tf:
                self.inverted[term].append(idx)
                self.doc_freq[term] += 1
        self._compute_norms()

    def _compute_norms(self) -> None:
        n_docs = max(len(self.chunks), 1)
        self.norms = []
        for tf in self.term_freqs:
            norm = 0.0
            for term, freq in tf.items():
                idf = math.log((n_docs + 1) / (1 + self.doc_freq[term])) + 1
                norm += (freq * idf) ** 2
            self.norms.append(math.sqrt(norm) if norm else 1.0)

    def _bm25(self, query_terms: List[str], idx: int, k1: float = 1.5, b: float = 0.75) -> float:
        tf = self.term_freqs[idx]
        dl = sum(tf.values())
        avgdl = sum(sum(v.values()) for v in self.term_freqs) / max(len(self.term_freqs), 1)
        score = 0.0
        n_docs = len(self.chunks)
        for term in query_terms:
            if term not in tf:
                continue
            df = self.doc_freq[term]
            idf = math.log((n_docs - df + 0.5) / (df + 0.5) + 1)
            num = tf[term] * (k1 + 1)
            den = tf[term] + k1 * (1 - b + b * (dl / max(avgdl, 1)))
            score += idf * (num / den)
        return score

    def _cosine(self, query_terms: List[str], idx: int) -> float:
        tf = self.term_freqs[idx]
        qtf = Counter(query_terms)
        n_docs = max(len(self.chunks), 1)
        dot = 0.0
        qnorm = 0.0
        for term, qfreq in qtf.items():
            idf = math.log((n_docs + 1) / (1 + self.doc_freq[term])) + 1
            qval = qfreq * idf
            dval = tf.get(term, 0) * idf
            dot += qval * dval
            qnorm += qval ** 2
        denom = (math.sqrt(qnorm) or 1.0) * self.norms[idx]
        return dot / denom

    def search(self, query: str, top_k: int = 5, allowed_groups: List[str] | None = None) -> List[RankedChunk]:
        terms = tokenize(query)
        candidates = set()
        for term in terms:
            candidates.update(self.inverted.get(term, []))
        if not candidates:
            candidates = set(range(len(self.chunks)))

        ranked: List[Tuple[int, float]] = []
        for idx in candidates:
            chunk = self.chunks[idx]
            if allowed_groups and chunk.acl:
                if not set(allowed_groups).intersection(chunk.acl):
                    continue
            bm25 = self._bm25(terms, idx)
            cos = self._cosine(terms, idx)
            score = 0.6 * bm25 + 0.4 * cos
            ranked.append((idx, score))

        ranked.sort(key=lambda x: x[1], reverse=True)
        return [RankedChunk(self.chunks[idx], score) for idx, score in ranked[:top_k]]


def chunk_text(doc_id: str, path: Path, text: str, chunk_size: int = 500) -> List[Chunk]:
    words = text.split()
    chunks: List[Chunk] = []
    for i in range(0, len(words), chunk_size):
        piece = " ".join(words[i : i + chunk_size])
        cid = f"{doc_id}:c{i//chunk_size:03d}"
        chunks.append(
            Chunk(
                doc_id=doc_id,
                chunk_id=cid,
                source_path=str(path),
                unit_type="section",
                position={"start_word": i, "end_word": i + len(piece.split())},
                text=piece,
            )
        )
    return chunks
