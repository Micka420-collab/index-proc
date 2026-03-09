# Conception d’une application d’indexation de procédures et de chat conversationnel (RAG hybride)

## 1) Objectif
Transformer un corpus hétérogène de procédures (PDF, DOCX, PPTX, XLSX) en base de connaissances consultable par chat :
- l’utilisateur décrit un incident métier,
- le système retrouve la procédure pertinente,
- extrait les passages utiles,
- répond avec **citations traçables** (page/slide/onglet + lien vers la source).

## 2) Périmètre et hypothèses
### 2.1 Périmètre fonctionnel (MVP)
- Ingestion incrémentale d’au moins 1 source documentaire.
- Recherche hybride (BM25 + embeddings) avec filtrage par droits.
- Réponse RAG structurée, avec citations cliquables.
- Journalisation des accès et des réponses générées.

### 2.2 Hypothèses de dimensionnement
Trois profils de charge à considérer dès le design :
- **Petit** : ≤ 50k pages, < 500 requêtes/jour.
- **Moyen** : 50k–1M pages, 500–10k requêtes/jour.
- **Grand** : > 1M pages, > 10k requêtes/jour.

Ces profils pilotent le choix entre services managés et déploiement “best-of-breed”.

## 3) Principes d’architecture
Architecture modulaire recommandée :
1. **Ingestion asynchrone** (connecteurs + détection incrémentale)
2. **Parsing/OCR** (texte + structure)
3. **Normalisation pivot** (chunks citables)
4. **Double indexation** : textuelle (BM25) + vectorielle (embeddings)
5. **Retrieval hybride** (fusion + ACL)
6. **Génération RAG** (réponse ancrée + citations)
7. **UI chat procédure-first**
8. **Sécurité, audit, conformité RGPD end-to-end**

## 4) Architecture cible
```mermaid
flowchart LR
  U[Utilisateur] --> UI[UI Chat + Recherche]
  UI --> API[API Gateway / Backend]
  API --> AUTH[AuthN/AuthZ + RBAC/ABAC]
  API --> CHAT[Service Chat RAG]
  CHAT --> RET[Service Retrieval Hybride]
  RET --> TXT[Index texte BM25]
  RET --> VEC[Index vecteur ANN]
  RET --> META[DB métadonnées + ACL]
  CHAT --> DOC[Stockage documents]

  ING[Ingestion asynchrone] --> PARSE[Parseurs + OCR]
  PARSE --> NORM[Normalisation + chunking]
  NORM --> EMB[Embeddings]
  EMB --> VEC
  NORM --> TXT
  NORM --> META
  PARSE --> DOC

  API --> AUDIT[Audit & Observabilité]
  CHAT --> CACHE[Cache retrieval/réponse]
```

## 5) Ingestion et normalisation
### 5.1 Détection des changements
- **Sources cloud (SharePoint/OneDrive)** : delta query / notifications.
- **File shares** : scan incrémental (`mtime`, hash) + identifiant/version stables.
- **Idempotence** : retraiter uniquement les fichiers dont le hash de contenu change.

### 5.2 Parsing/OCR par format
- PDF natif : extraction layout-aware.
- PDF scanné : OCR fallback.
- DOCX : paragraphes + tableaux.
- PPTX : texte + **notes de slide**.
- XLSX : onglets + plages + valeurs/formules selon besoin.

### 5.3 Format pivot (recommandé)
Chaque chunk stocke :
- `doc_id`, `doc_version`, `chunk_id`
- `source_path`, `source_type`, `source_checksum`
- `unit_type` (page/slide/section/onglet)
- `position` (numéro page/slide/onglet + offsets)
- `text`, `table_repr` (si tableau)
- `acl` (groupes/rôles)
- `metadata` (domaine, propriétaire, criticité, confidentialité)

Exemple minimal :
```json
{
  "doc_id": "PROC-ERP-001",
  "doc_version": "2026.02",
  "chunk_id": "PROC-ERP-001:p12:c03",
  "unit_type": "page",
  "position": { "page": 12, "start_char": 420, "end_char": 1095 },
  "text": "...",
  "acl": ["it-support", "finance-level2"],
  "metadata": {
    "owner": "Equipe ERP",
    "criticality": "high",
    "confidentiality": "internal"
  }
}
```

## 6) Recherche hybride et stratégie RAG
### 6.1 Pipeline retrieval
1. Query rewriting léger (optionnel)
2. Recherche BM25 top-N
3. Recherche vectorielle top-N
4. Fusion des résultats (RRF)
5. Filtrage ACL
6. Reranking (optionnel, V2)
7. Sélection finale top-k contextuels

### 6.2 Politique de génération
Le prompt système doit imposer :
- réponse uniquement depuis les passages retrouvés,
- citations obligatoires,
- absence de réponse explicite si sources insuffisantes,
- pas d’invention.

### 6.3 Format de réponse chat attendu
1. Procédure + version + périmètre
2. Prérequis/sécurité
3. Étapes numérotées
4. Cas d’échec / escalade
5. Citations + lien “ouvrir à la page/slide/onglet”

## 7) API backend (contrat minimum)
### 7.1 `POST /v1/chat/query`
Entrée :
```json
{
  "conversation_id": "optional",
  "question": "Erreur E-413 sur équipement X",
  "user_context": { "groups": ["maintenance-l2"] }
}
```

Sortie :
```json
{
  "answer": "...",
  "citations": [
    {
      "doc_id": "PROC-MNT-009",
      "doc_version": "3.1",
      "unit_type": "page",
      "position": { "page": 7 },
      "deep_link": "..."
    }
  ],
  "confidence": 0.82,
  "fallback": false
}
```

### 7.2 `POST /v1/ingestion/jobs`
Crée un job d’ingestion incrémentale et retourne son `job_id`.

### 7.3 `GET /v1/ingestion/jobs/{job_id}`
Retourne état, métriques et erreurs éventuelles.

## 8) Sécurité, conformité, audit
- SSO/MFA et RBAC/ABAC.
- Permission trimming sur recherche et génération.
- Journaux d’audit séparés des logs techniques.
- Chiffrement au repos/en transit.
- Politique de rétention définie pour docs/index/logs.
- Privacy by design/default + minimisation.
- AIPD/DPIA si risque élevé.

Contrôles recommandés :
- Journaliser `who/what/when/why` pour toute consultation sensible.
- Mettre en place des alertes sur requêtes massives/anormales.
- Isoler les secrets (KMS/Vault) et rotation régulière.

## 9) Qualité, évaluation et SLO
### 9.1 Métriques retrieval/génération
- `precision@k`, `recall@k`, MRR.
- Taux de réponses avec citation valide.
- Groundedness/faithfulness.
- Taux de fallback (“procédure introuvable”).

### 9.2 SLO indicatifs
- P95 latence chat ≤ 6 s (réponse streamée).
- Disponibilité API ≥ 99.5% (MVP), 99.9% (V2+).
- Succès ingestion > 99% des fichiers non corrompus.

### 9.3 Dataset d’évaluation
- 100 à 300 questions réelles annotées (MVP).
- Golden passages par question.
- Suite de non-régression exécutée à chaque changement modèle/prompt.

## 10) Performance, coûts, scalabilité
- Ingestion parallèle + upserts incrémentaux.
- Ne pas re-vectoriser si hash inchangé.
- Gestion des suppressions (propagation + tombstone audit).
- Cache retrieval et cache prompt quand disponible.
- Streaming côté chat pour latence perçue.

## 11) Roadmap
### MVP (0–8 semaines)
- 1 source documentaire
- parsing/OCR minimal
- index hybride
- chat avec citations
- RBAC de base
- métriques retrieval (precision@k, recall@k)

### V1 (8–16 semaines)
- ACL avancées
- navigation directe à la page/slide
- feedback utilisateur
- observabilité complète
- tests non-régression prompts/modèles

### V2 (16–28 semaines)
- reranking
- multi-sources
- déduplication
- versioning procédure robuste
- optimisation coûts (batch/caching)

### V3
- multimodal avancé
- automatisation conformité (registre/rétention)
- haute dispo / SLA renforcé

## 12) Risques principaux et parades
- **Risque** : faible qualité OCR sur scans dégradés.  
  **Parade** : pipeline OCR alternatif + seuil qualité + reprise manuelle.
- **Risque** : fuite d’information via retrieval.  
  **Parade** : ACL strictes, tests de permission trimming, audit régulier.
- **Risque** : coûts LLM imprévus.  
  **Parade** : cache, limites de tokens, observabilité coût par requête.

## 13) Recommandation de stack par défaut
- **Ingestion** : pipeline containerisé + parseurs natifs + OCR fallback.
- **Recherche** : moteur hybride unique (texte + vecteurs) ou architecture best-of-breed.
- **LLM** : cloud gouverné (rapide à lancer) ou on-prem (contrôle maximal), selon exigences de sensibilité et de conformité.

## 14) Checklist opérationnelle
- [ ] Taxonomie procédure (ID/version/domaine/propriétaire/criticité)
- [ ] Politique de conservation documents/index/logs
- [ ] Stratégie ACL unifiée (index + chat)
- [ ] Format pivot citable validé
- [ ] Dataset d’évaluation + golden passages
- [ ] Mesures precision@k/recall@k + groundedness
- [ ] Audit trail immuable pour actions sensibles
- [ ] Processus de gestion des suppressions/versions
- [ ] Budget tokens/OCR mensuel + alerting coûts
- [ ] Plan de rollback modèle/prompt
