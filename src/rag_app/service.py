from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List

from .indexer import HybridIndex, chunk_text
from .models import Citation, QueryResult

SUPPORTED_EXT = {".txt", ".md"}


class ProcedureRAGService:
    def __init__(self) -> None:
        self.index = HybridIndex()
        self.doc_versions: Dict[str, str] = {}

    def ingest_folder(self, folder: str, acl_by_doc: Dict[str, List[str]] | None = None) -> int:
        acl_by_doc = acl_by_doc or {}
        count = 0
        for path in Path(folder).rglob("*"):
            if not path.is_file() or path.suffix.lower() not in SUPPORTED_EXT:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            doc_id = path.stem.upper().replace(" ", "-")
            chunks = chunk_text(doc_id=doc_id, path=path, text=text)
            for c in chunks:
                c.acl = acl_by_doc.get(doc_id, [])
                c.metadata = {"title": path.stem, "ext": path.suffix.lower()}
            self.index.add_chunks(chunks)
            self.doc_versions[doc_id] = "1.0"
            count += 1
        return count

    def query(self, question: str, groups: List[str] | None = None, top_k: int = 3) -> QueryResult:
        ranked = self.index.search(question, top_k=top_k, allowed_groups=groups)
        if not ranked:
            return QueryResult(
                answer="Je ne trouve pas de procédure correspondante. Pouvez-vous préciser le système ou le code erreur ?",
                citations=[],
                confidence=0.0,
                fallback=True,
            )

        citations = [
            Citation(
                doc_id=r.chunk.doc_id,
                chunk_id=r.chunk.chunk_id,
                source_path=r.chunk.source_path,
                position=r.chunk.position,
                excerpt=r.chunk.text[:220] + ("..." if len(r.chunk.text) > 220 else ""),
            )
            for r in ranked
        ]

        top = ranked[0].chunk
        answer = (
            f"Procédure suggérée: {top.doc_id} (v{self.doc_versions.get(top.doc_id, 'n/a')}).\n"
            "Étapes recommandées:\n"
            "1) Ouvrir la procédure source.\n"
            "2) Suivre la section citée ci-dessous.\n"
            "3) En cas d’échec, escalader au support niveau 2."
        )
        confidence = min(1.0, max(0.0, ranked[0].score / 5))
        return QueryResult(answer=answer, citations=citations, confidence=confidence, fallback=False)

    def query_json(self, payload: str) -> str:
        data = json.loads(payload)
        result = self.query(data["question"], groups=data.get("groups"), top_k=data.get("top_k", 3))
        return json.dumps(
            {
                "answer": result.answer,
                "confidence": result.confidence,
                "fallback": result.fallback,
                "citations": [c.__dict__ for c in result.citations],
            },
            ensure_ascii=False,
            indent=2,
        )
