from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List


@dataclass
class Chunk:
    doc_id: str
    chunk_id: str
    source_path: str
    unit_type: str
    position: Dict[str, int]
    text: str
    acl: List[str] = field(default_factory=list)
    metadata: Dict[str, str] = field(default_factory=dict)


@dataclass
class Citation:
    doc_id: str
    chunk_id: str
    source_path: str
    position: Dict[str, int]
    excerpt: str


@dataclass
class QueryResult:
    answer: str
    citations: List[Citation]
    confidence: float
    fallback: bool
