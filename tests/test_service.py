from rag_app.service import ProcedureRAGService


def test_query_returns_citations_for_known_question():
    service = ProcedureRAGService()
    ingested = service.ingest_folder("data")
    assert ingested >= 1

    result = service.query("Comment réinitialiser un badge ?")
    assert result.fallback is False
    assert len(result.citations) > 0
    assert "Procédure suggérée" in result.answer


def test_acl_filter_blocks_results_when_no_group_match():
    service = ProcedureRAGService()
    service.ingest_folder("data", acl_by_doc={"PROCEDURE_BADGE": ["it-support"]})
    result = service.query("badge", groups=["finance"])
    assert result.fallback is True
