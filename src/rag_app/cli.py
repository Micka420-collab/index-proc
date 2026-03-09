from __future__ import annotations

import argparse
import json

from .service import ProcedureRAGService


def main() -> None:
    parser = argparse.ArgumentParser(description="MVP RAG procédures")
    parser.add_argument("--docs", default="data", help="Dossier de documents txt/md")
    parser.add_argument("--question", required=True, help="Question utilisateur")
    parser.add_argument("--groups", default="", help="Groupes ACL séparés par des virgules")
    args = parser.parse_args()

    service = ProcedureRAGService()
    ingested = service.ingest_folder(args.docs)
    groups = [g.strip() for g in args.groups.split(",") if g.strip()]
    result = service.query(args.question, groups=groups)

    print(f"Documents ingérés: {ingested}")
    print(json.dumps({
        "answer": result.answer,
        "confidence": result.confidence,
        "fallback": result.fallback,
        "citations": [c.__dict__ for c in result.citations],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
