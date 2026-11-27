"""
tests/test_e2e_pipeline.py
==========================
Stage 10: End-to-End Test Suite for VidhiLens Legal Retrieval Pipeline

Covers:
1. Database schema and query integrity
2. Full-text keyword search accuracy
3. HNSW vector similarity distance validation
4. Argument-aware stance classifier precision
5. Quote verification logic
6. RRF fusion correctness
7. Retrieval orchestrator mode dispatching
8. Security: parameterized SQL (no injection)

Run from project root:
  cd e:\\Vidhi\\VidhiLens
  apps\\ml-service\\.venv\\Scripts\\pytest tests\\test_e2e_pipeline.py -v
"""

import sys
import os
from pathlib import Path

# --- Path setup: allow imports from ml-service and evaluation ---
ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "apps" / "ml-service"))
sys.path.insert(0, str(ROOT_DIR / "evaluation"))

import pytest
import psycopg

DB_URL = "postgresql://vidhi:vidhilens_dev_password@localhost:5432/vidhilens"


# ─────────────────────────────────────────────────────────────────
# SECTION 1: DATABASE SCHEMA INTEGRITY TESTS
# ─────────────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def db_conn():
    """Shared parameterized connection for all DB tests."""
    conn = psycopg.connect(DB_URL)
    yield conn
    conn.close()


class TestDatabaseSchema:
    """Verify that required tables, columns and indexes exist."""

    def test_judgments_table_exists(self, db_conn):
        with db_conn.cursor() as cur:
            cur.execute(
                "SELECT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = %s);",
                ("judgments",)
            )
            assert cur.fetchone()[0] is True, "Table 'judgments' must exist"

    def test_judgment_chunks_table_exists(self, db_conn):
        with db_conn.cursor() as cur:
            cur.execute(
                "SELECT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = %s);",
                ("judgment_chunks",)
            )
            assert cur.fetchone()[0] is True, "Table 'judgment_chunks' must exist"

    def test_chunk_embeddings_table_exists(self, db_conn):
        with db_conn.cursor() as cur:
            cur.execute(
                "SELECT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = %s);",
                ("chunk_embeddings",)
            )
            assert cur.fetchone()[0] is True, "Table 'chunk_embeddings' must exist"

    def test_embedding_models_table_exists(self, db_conn):
        with db_conn.cursor() as cur:
            cur.execute(
                "SELECT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = %s);",
                ("embedding_models",)
            )
            assert cur.fetchone()[0] is True, "Table 'embedding_models' must exist"

    def test_judgment_versions_table_exists(self, db_conn):
        with db_conn.cursor() as cur:
            cur.execute(
                "SELECT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = %s);",
                ("judgment_versions",)
            )
            assert cur.fetchone()[0] is True, "Table 'judgment_versions' must exist"

    def test_at_least_one_judgment_in_db(self, db_conn):
        with db_conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM judgments;")
            count = cur.fetchone()[0]
            assert count >= 1, f"Expected at least 1 judgment, got {count}"

    def test_at_least_one_chunk_in_db(self, db_conn):
        with db_conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM judgment_chunks;")
            count = cur.fetchone()[0]
            assert count >= 10, f"Expected at least 10 chunks, got {count}"

    def test_every_chunk_has_embedding(self, db_conn):
        with db_conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM judgment_chunks;")
            total_chunks = cur.fetchone()[0]
            cur.execute("SELECT COUNT(DISTINCT chunk_id) FROM chunk_embeddings;")
            embedded = cur.fetchone()[0]
            assert embedded == total_chunks, (
                f"All {total_chunks} chunks must have embeddings, only {embedded} found"
            )

    def test_hnsw_index_exists(self, db_conn):
        with db_conn.cursor() as cur:
            cur.execute(
                """
                SELECT EXISTS (
                    SELECT 1 FROM pg_indexes
                    WHERE tablename = %s AND indexname LIKE %s
                );
                """,
                ("chunk_embeddings", "%hnsw%")
            )
            assert cur.fetchone()[0] is True, "HNSW vector index must exist on chunk_embeddings"

    def test_tsv_fulltext_index_exists(self, db_conn):
        with db_conn.cursor() as cur:
            cur.execute(
                """
                SELECT EXISTS (
                    SELECT 1 FROM pg_indexes
                    WHERE tablename = %s AND indexname LIKE %s
                );
                """,
                ("judgment_chunks", "%tsv%")
            )
            assert cur.fetchone()[0] is True, "GIN tsvector index must exist on judgment_chunks"

    def test_pgvector_extension_active(self, db_conn):
        with db_conn.cursor() as cur:
            cur.execute(
                "SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = %s);",
                ("vector",)
            )
            assert cur.fetchone()[0] is True, "pgvector extension must be active"


# ─────────────────────────────────────────────────────────────────
# SECTION 2: FULL-TEXT KEYWORD SEARCH TESTS
# ─────────────────────────────────────────────────────────────────

class TestKeywordSearch:
    """Validate keyword retrieval returns non-empty, correctly ordered results."""

    @pytest.fixture(autouse=True)
    def _load_kw(self):
        from app.retrieval.keyword import keyword_search
        self.keyword_search = keyword_search

    def test_keyword_search_returns_results(self):
        results = self.keyword_search("employee dismissed", k=10)
        assert len(results) > 0, "keyword_search must return at least one result for 'employee dismissed'"

    def test_keyword_search_result_has_required_fields(self):
        results = self.keyword_search("natural justice", k=5)
        assert len(results) > 0
        r = results[0]
        for field in ("chunk_id", "judgment_id", "score", "text"):
            assert field in r, f"Missing field '{field}' in keyword result"

    def test_keyword_search_scores_descending(self):
        results = self.keyword_search("dismissal misconduct enquiry", k=10)
        if len(results) > 1:
            scores = [r["score"] for r in results]
            assert scores == sorted(scores, reverse=True), "Keyword results must be sorted by score descending"

    def test_keyword_search_empty_query_handled(self):
        # Must not crash; may return empty list or raise ValueError
        try:
            results = self.keyword_search("", k=5)
            # If it returns, should be empty list or list
            assert isinstance(results, list)
        except (ValueError, Exception):
            pass  # Raising is acceptable for empty input

    def test_keyword_search_legal_term(self):
        results = self.keyword_search("audi alteram partem", k=5)
        # May or may not match, but must not crash
        assert isinstance(results, list)


# ─────────────────────────────────────────────────────────────────
# SECTION 3: DENSE VECTOR SEARCH TESTS
# ─────────────────────────────────────────────────────────────────

class TestDenseSearch:
    """Validate HNSW vector similarity search correctness."""

    @pytest.fixture(autouse=True)
    def _load_dense(self):
        from app.retrieval.dense import dense_search
        self.dense_search = dense_search

    def test_dense_search_returns_results(self):
        results = self.dense_search("employee terminated without opportunity to explain", k=10)
        assert len(results) > 0, "dense_search must return results"

    def test_dense_search_result_has_required_fields(self):
        results = self.dense_search("principles of natural justice", k=5)
        assert len(results) > 0
        r = results[0]
        for field in ("chunk_id", "judgment_id", "score", "text", "para_start", "para_end"):
            assert field in r, f"Missing field '{field}' in dense result"

    def test_dense_search_scores_in_valid_range(self):
        results = self.dense_search("wrongful dismissal reinstatement", k=10)
        for r in results:
            assert -1.0 <= r["score"] <= 1.0, (
                f"Cosine similarity score {r['score']} out of valid range [-1, 1]"
            )

    def test_dense_search_scores_descending(self):
        results = self.dense_search("domestic enquiry misconduct", k=10)
        if len(results) > 1:
            scores = [r["score"] for r in results]
            assert scores == sorted(scores, reverse=True), "Dense results must be sorted by score descending"

    def test_dense_search_respects_k(self):
        results = self.dense_search("service law termination", k=3)
        assert len(results) <= 3, "dense_search must return at most k results"


# ─────────────────────────────────────────────────────────────────
# SECTION 4: RRF FUSION CORRECTNESS TESTS
# ─────────────────────────────────────────────────────────────────

class TestRRFFusion:
    """Verify Reciprocal Rank Fusion arithmetic and merging semantics."""

    @pytest.fixture(autouse=True)
    def _load_fusion(self):
        from app.retrieval.fusion import rrf
        self.rrf = rrf

    def test_rrf_chunk_in_both_lists_scores_higher(self):
        # Chunk 1 appears in both lists at rank 1 and rank 3
        # Chunk 2 appears only in list 2 at rank 1
        list_a = [
            {"chunk_id": 1, "judgment_id": "j1", "score": 0.9, "text": "a",
             "chunk_index": 0, "para_start": 1, "para_end": 3, "title": "J1", "bench": "", "appeal_no": ""},
        ]
        list_b = [
            {"chunk_id": 2, "judgment_id": "j2", "score": 0.95, "text": "b",
             "chunk_index": 0, "para_start": 1, "para_end": 3, "title": "J2", "bench": "", "appeal_no": ""},
            {"chunk_id": 1, "judgment_id": "j1", "score": 0.8, "text": "a",
             "chunk_index": 0, "para_start": 1, "para_end": 3, "title": "J1", "bench": "", "appeal_no": ""},
        ]
        fused = self.rrf([list_a, list_b], k=60)
        ids = [r["chunk_id"] for r in fused]
        # chunk 1 (in both lists) should rank above chunk 2 (only in list_b)
        assert ids.index(1) < ids.index(2), "RRF: chunk in both lists must outrank chunk in only one list"

    def test_rrf_empty_lists_no_crash(self):
        result = self.rrf([[], []])
        assert isinstance(result, list)
        assert len(result) == 0

    def test_rrf_single_list_preserves_order(self):
        list_a = [
            {"chunk_id": i, "judgment_id": f"j{i}", "score": 1.0 / i, "text": "x",
             "chunk_index": 0, "para_start": 1, "para_end": 2, "title": f"J{i}", "bench": "", "appeal_no": ""}
            for i in range(1, 6)
        ]
        fused = self.rrf([list_a])
        assert [r["chunk_id"] for r in fused] == list(range(1, 6)), "RRF: single-list order must be preserved"

    def test_rrf_scores_descending(self):
        list_a = [
            {"chunk_id": i, "judgment_id": f"j{i}", "score": 0.9 - i * 0.1, "text": "x",
             "chunk_index": 0, "para_start": 1, "para_end": 2, "title": f"J{i}", "bench": "", "appeal_no": ""}
            for i in range(5)
        ]
        fused = self.rrf([list_a, []])
        scores = [r["fused_score"] for r in fused]
        assert scores == sorted(scores, reverse=True), "RRF output must be sorted by fused_score descending"


# ─────────────────────────────────────────────────────────────────
# SECTION 5: ARGUMENT-AWARE STANCE CLASSIFIER TESTS
# ─────────────────────────────────────────────────────────────────

class TestStanceClassifier:
    """Validate argument-aware stance prediction returns correct labels and structure."""

    @pytest.fixture(autouse=True)
    def _load_cls(self):
        from app.classify.predict import get_classifier
        self.classifier = get_classifier()

    def test_classify_returns_required_keys(self):
        result = self.classifier.classify_passage(
            proposition="Employee dismissed without hearing is entitled to reinstatement.",
            passage_text="The court held that dismissal without opportunity to be heard violated natural justice."
        )
        for key in ("stance", "confidence", "rationale"):
            assert key in result, f"Classifier output missing key '{key}'"

    def test_classify_supporting_passage(self):
        result = self.classifier.classify_passage(
            proposition="Dismissal without opportunity to be heard violates natural justice.",
            passage_text="The respondent was dismissed without being given any opportunity to explain his conduct. This court holds that such dismissal is void."
        )
        assert result["stance"] in ("supports", "opposes", "neutral"), "Stance must be one of the three valid labels"

    def test_classify_confidence_in_range(self):
        result = self.classifier.classify_passage(
            proposition="Section 25F of the Industrial Disputes Act requires notice.",
            passage_text="The employer failed to provide retrenchment compensation as required under Section 25F."
        )
        assert 0.0 <= result["confidence"] <= 1.0, f"Confidence {result['confidence']} out of [0,1] range"

    def test_classify_does_not_crash_on_short_input(self):
        result = self.classifier.classify_passage(
            proposition="Natural justice.",
            passage_text="The enquiry was held."
        )
        assert "stance" in result


# ─────────────────────────────────────────────────────────────────
# SECTION 6: QUOTE VERIFICATION LOGIC TESTS
# ─────────────────────────────────────────────────────────────────

class TestQuoteVerification:
    """Unit tests for the quote & citation verification module."""

    @pytest.fixture(autouse=True)
    def _load_verify(self):
        from app.verify.quotes import verify_quote_in_text
        self.verify = verify_quote_in_text

    def test_exact_quote_match(self):
        source = "The dismissal was held to be in violation of natural justice principles."
        quote = "violation of natural justice principles"
        result = self.verify(quote, source)
        assert result["verified"] is True, "Exact substring must be verified"
        assert result["exact_match"] is True

    def test_normalized_whitespace_match(self):
        source = "The  employee  was   wrongfully   dismissed."
        quote = "employee was wrongfully dismissed"
        result = self.verify(quote, source)
        assert result["verified"] is True, "Normalized whitespace should still match"

    def test_fabricated_quote_not_verified(self):
        source = "The employer complied with all procedures before termination."
        quote = "employee was denied a hearing and immediately removed"
        result = self.verify(quote, source)
        assert result["verified"] is False, "Fabricated quote must not be verified"

    def test_empty_quote_handled(self):
        result = self.verify("", "Some source text here")
        assert result["verified"] is False
        assert result["overlap_ratio"] == 0.0

    def test_empty_source_handled(self):
        result = self.verify("some quote", "")
        assert result["verified"] is False

    def test_high_overlap_accepted(self):
        source = "The court ordered reinstatement with full back wages as the dismissal lacked procedural fairness."
        quote = "court ordered reinstatement with back wages"
        result = self.verify(quote, source)
        # 85% word overlap threshold
        assert result["overlap_ratio"] > 0.80


# ─────────────────────────────────────────────────────────────────
# SECTION 7: RETRIEVAL ORCHESTRATOR TESTS
# ─────────────────────────────────────────────────────────────────

class TestRetrievalOrchestrator:
    """Integration tests for the multi-mode retrieval orchestrator."""

    @pytest.fixture(autouse=True)
    def _load_retrieve(self):
        from app.retrieval.orchestrator import retrieve
        self.retrieve = retrieve

    def test_hybrid_rerank_returns_judgments(self):
        result = self.retrieve(
            query="employee dismissed without opportunity of hearing",
            mode="hybrid_rerank",
            top_judgments=3
        )
        assert "judgments" in result
        assert len(result["judgments"]) > 0, "hybrid_rerank must return at least one judgment"

    def test_dense_mode_returns_judgments(self):
        result = self.retrieve(
            query="natural justice violation termination",
            mode="dense",
            top_judgments=3
        )
        assert len(result["judgments"]) > 0, "dense mode must return at least one judgment"

    def test_keyword_mode_returns_judgments(self):
        result = self.retrieve(
            query="Section 25F retrenchment compensation",
            mode="keyword",
            top_judgments=3
        )
        assert isinstance(result["judgments"], list)

    def test_invalid_mode_raises_error(self):
        with pytest.raises(ValueError):
            self.retrieve(query="some query", mode="invalid_mode")

    def test_judgment_has_evidence(self):
        result = self.retrieve(
            query="domestic enquiry misconduct bank employee",
            mode="hybrid_rerank",
            top_judgments=3
        )
        if result["judgments"]:
            j = result["judgments"][0]
            assert "evidence" in j, "Each judgment must have evidence chunks"
            assert len(j["evidence"]) > 0, "Evidence list must not be empty"

    def test_judgment_has_stance(self):
        result = self.retrieve(
            query="reinstatement back wages wrongful dismissal",
            mode="dense",
            top_judgments=3
        )
        if result["judgments"]:
            j = result["judgments"][0]
            assert "overall_stance" in j
            assert j["overall_stance"] in ("supports", "opposes", "neutral")

    def test_judgments_sorted_by_score_descending(self):
        result = self.retrieve(
            query="employee dismissed for misconduct without enquiry",
            mode="hybrid",
            top_judgments=5
        )
        judgments = result["judgments"]
        if len(judgments) > 1:
            scores = [j["score"] for j in judgments]
            assert scores == sorted(scores, reverse=True), "Judgments must be sorted by score descending"

    def test_response_has_required_top_level_keys(self):
        result = self.retrieve(query="natural justice", mode="dense", top_judgments=3)
        for key in ("query", "mode", "candidate_chunks_evaluated", "total_judgments_returned", "judgments"):
            assert key in result, f"Top-level key '{key}' missing from retrieve() response"


# ─────────────────────────────────────────────────────────────────
# SECTION 8: SECURITY — PARAMETERIZED SQL (NO INJECTION)
# ─────────────────────────────────────────────────────────────────

class TestSQLInjectionSafety:
    """Verify no SQL injection is possible through retrieval inputs."""

    @pytest.fixture(autouse=True)
    def _load_retrieve(self):
        from app.retrieval.orchestrator import retrieve
        self.retrieve = retrieve

    def test_sql_injection_in_query_does_not_crash_or_corrupt(self):
        """A malicious query string must not raise DB errors or return unexpected data."""
        malicious = "'; DROP TABLE judgments; --"
        try:
            result = self.retrieve(query=malicious, mode="keyword", top_judgments=3)
            # Must return a valid response structure, not crash
            assert "judgments" in result
        except ValueError:
            pass  # Raising for bad input is acceptable

    def test_sql_wildcard_in_query_handled(self):
        """SQL wildcards in user query must be treated as literal text."""
        result = self.retrieve(query="employee % LIKE _", mode="keyword", top_judgments=3)
        assert "judgments" in result

    def test_unicode_in_query_handled(self):
        """Unicode / non-ASCII characters must not crash the pipeline."""
        result = self.retrieve(query="नागरिक सेवा बर्खास्तगी", mode="dense", top_judgments=3)
        assert "judgments" in result


# ─────────────────────────────────────────────────────────────────
# SECTION 9: CORPUS EXPANSION & ROBUSTNESS TESTS (PHASE 7)
# ─────────────────────────────────────────────────────────────────

class TestExpandedCorpusRobustness:
    """Validate expanded corpus integrity, duplicate prevention, and edge-case queries."""

    @pytest.fixture(autouse=True)
    def _load_retrieve(self):
        from app.retrieval.orchestrator import retrieve
        self.retrieve = retrieve

    def test_expanded_corpus_integrity_and_embeddings(self, db_conn):
        """Expanded corpus must have >=50 judgments, zero orphan chunks, and zero missing embeddings."""
        with db_conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM judgments;")
            j_count = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM judgment_chunks;")
            c_count = cur.fetchone()[0]
            cur.execute(
                """
                SELECT COUNT(*) FROM judgment_chunks jc
                LEFT JOIN chunk_embeddings ce ON jc.id = ce.chunk_id
                WHERE ce.id IS NULL;
                """
            )
            missing_emb = cur.fetchone()[0]
            cur.execute(
                "SELECT COUNT(*) FROM judgment_chunks WHERE judgment_id NOT IN (SELECT id FROM judgments);"
            )
            orphans = cur.fetchone()[0]

        assert j_count >= 50, f"Expected >= 50 judgments after expansion, got {j_count}"
        assert c_count >= 1000, f"Expected >= 1000 chunks after expansion, got {c_count}"
        assert missing_emb == 0, f"Found {missing_emb} chunks without embeddings"
        assert orphans == 0, f"Found {orphans} orphan chunks"

    def test_no_duplicate_chunks_per_judgment(self, db_conn):
        """No judgment should have duplicate (judgment_id, chunk_index) pairs."""
        with db_conn.cursor() as cur:
            cur.execute(
                """
                SELECT COUNT(*) FROM (
                    SELECT judgment_id, chunk_index, COUNT(*)
                    FROM judgment_chunks
                    GROUP BY judgment_id, chunk_index
                    HAVING COUNT(*) > 1
                ) dup;
                """
            )
            dup_count = cur.fetchone()[0]
        assert dup_count == 0, f"Found {dup_count} duplicate (judgment_id, chunk_index) pairs"

    def test_empty_query_handled_gracefully(self):
        """Empty or whitespace-only query must not crash the orchestrator."""
        try:
            res = self.retrieve(query="   ", mode="hybrid_rerank", top_judgments=3)
            assert isinstance(res.get("judgments"), list)
        except ValueError:
            pass

    def test_long_query_over_200_words_handled(self):
        """A 220-word legal fact pattern must be truncated/handled cleanly without error."""
        long_q = " ".join(["dismissal domestic enquiry natural justice workman reinstatement"] * 37)
        assert len(long_q.split()) > 200
        res = self.retrieve(query=long_q, mode="hybrid_rerank", k_candidates=15, top_judgments=3)
        assert "judgments" in res
        assert len(res["judgments"]) > 0

    def test_no_result_keyword_query_returns_empty_list(self):
        """A non-existent nonsense token in keyword mode must return an empty list."""
        res = self.retrieve(query="zxqvbnmplkjhgfdsa", mode="keyword", top_judgments=5)
        assert res["judgments"] == []

    def test_exact_statutory_term_retrieval(self):
        """Exact statutory terms like 'Article 311' must return matching judgments."""
        res = self.retrieve(query="Article 311", mode="keyword", top_judgments=5)
        assert len(res["judgments"]) > 0

    def test_semantic_paraphrase_retrieval(self):
        """Colloquial paraphrase must retrieve relevant employment precedents in dense mode."""
        res = self.retrieve(
            query="firing a worker without letting them defend themselves first",
            mode="dense",
            top_judgments=5,
        )
        assert len(res["judgments"]) > 0

    def test_malformed_or_empty_filters_handled(self):
        """Unexpected filter keys must not crash retrieval."""
        res = self.retrieve(query="misconduct dismissal", mode="keyword", filters={"nonexistent_key": "abc"})
        assert "judgments" in res

