# index-proc (MVP)

MVP logiciel pour indexer des procédures (`.txt`, `.md`) et répondre via un chat RAG hybride (lexical + sémantique simplifiée), avec citations.

## Lancer

```bash
python -m rag_app.cli --docs data --question "Comment réinitialiser un badge ?"
```

## Fonctionnalités MVP
- ingestion de documents;
- découpage en chunks;
- recherche hybride BM25 + cosine TF-IDF;
- filtrage ACL par groupes;
- réponse structurée + citations.
