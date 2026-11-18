"""
apps/ml-service/app/main.py
===========================
VidhiLens ML Service (FastAPI)
Exposes:
- /health
- /embed
- /search/dense
- /classify
- /retrieve
- /verify/quote
- /rag/generate
"""

from typing import Any, Literal
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from app.retrieval.dense import dense_search, get_model
from app.retrieval.rerank import get_reranker
from app.retrieval.orchestrator import retrieve
from app.classify.predict import get_classifier
from app.verify.quotes import verify_quote_against_judgment
from app.verify.rag import synthesize_grounded_answer

app = FastAPI(
    title="VidhiLens ML Service",
    description="AI-powered Legal Precedent Discovery, RAG & Citation Verification API",
    version="0.5.0",
)


class EmbedRequest(BaseModel):
    texts: list[str] = Field(..., min_items=1, description="List of texts to embed")


class DenseSearchRequest(BaseModel):
    query: str = Field(..., min_length=2, description="Legal search query or proposition")
    k: int = Field(default=10, ge=1, le=50, description="Top-k results to retrieve")
    filters: dict[str, Any] | None = Field(default=None, description="Optional metadata filters")


class RetrieveRequest(BaseModel):
    query: str = Field(..., min_length=2, description="Search query or proposition")
    mode: Literal["keyword", "dense", "hybrid", "hybrid_rerank"] = Field(
        default="hybrid_rerank", description="Retrieval pipeline mode"
    )
    k_candidates: int = Field(default=30, ge=5, le=100, description="Candidate chunks to retrieve per method")
    top_judgments: int = Field(default=10, ge=1, le=50, description="Top judgments to return")
    filters: dict[str, Any] | None = Field(default=None, description="Optional metadata filters")


class ClassifyRequest(BaseModel):
    proposition: str = Field(..., min_length=3, description="Legal proposition or claim")
    passage: str = Field(..., min_length=5, description="Judgment passage text to evaluate")


class VerifyQuoteRequest(BaseModel):
    judgment_id: str = Field(..., description="Target judgment ID (e.g. '2018/2018_11_455_469_EN.pdf')")
    quote: str = Field(..., min_length=3, description="Quoted excerpt to verify")


class RagRequest(BaseModel):
    query: str = Field(..., min_length=3, description="Advocate's legal scenario or query")
    top_k: int = Field(default=3, ge=1, le=10, description="Number of authorities to synthesize")


@app.on_event("startup")
def startup_event():
    print("[*] Warming up BAAI/bge-small-en-v1.5 embedding model...")
    get_model()
    print("[*] Warming up cross-encoder/ms-marco-MiniLM-L-6-v2 reranker...")
    get_reranker()
    print("[*] Warming up argument-aware stance classifier...")
    get_classifier()
    print("[+] All neural, argument & verification models initialized.")


@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "service": "ml-service",
        "models": {
            "embedding": "BAAI/bge-small-en-v1.5",
            "reranker": "cross-encoder/ms-marco-MiniLM-L-6-v2",
            "classifier": "ArgumentAwareStanceClassifier",
            "verifier": "QuoteAndCitationVerifier",
        },
    }


@app.get("/")
def home():
    return {
        "message": "Welcome to VidhiLens ML Service",
        "docs": "/docs",
    }


@app.post("/embed")
def embed_endpoint(req: EmbedRequest):
    model = get_model()
    vectors = model.encode(req.texts, normalize_embeddings=True).tolist()
    return {
        "model": "BAAI/bge-small-en-v1.5",
        "dimension": len(vectors[0]) if vectors else 0,
        "count": len(vectors),
        "vectors": vectors,
    }


@app.post("/search/dense")
def search_dense_endpoint(req: DenseSearchRequest):
    try:
        results = dense_search(query_text=req.query, k=req.k, filters=req.filters)
        return {
            "query": req.query,
            "count": len(results),
            "results": results,
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/classify")
def classify_endpoint(req: ClassifyRequest):
    try:
        classifier = get_classifier()
        return classifier.classify_passage(proposition=req.proposition, passage_text=req.passage)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/retrieve")
def retrieve_endpoint(req: RetrieveRequest):
    try:
        return retrieve(
            query=req.query,
            mode=req.mode,
            k_candidates=req.k_candidates,
            top_judgments=req.top_judgments,
            filters=req.filters,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/verify/quote")
def verify_quote_endpoint(req: VerifyQuoteRequest):
    try:
        return verify_quote_against_judgment(judgment_id=req.judgment_id, quote=req.quote)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/rag/generate")
def rag_generate_endpoint(req: RagRequest):
    try:
        return synthesize_grounded_answer(query=req.query, top_k=req.top_k)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
