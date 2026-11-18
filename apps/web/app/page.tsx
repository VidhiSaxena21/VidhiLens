"use client";

import { useState, useEffect } from "react";

interface EvidenceChunk {
  chunk_id: number;
  chunk_index: number;
  para_start: number;
  para_end: number;
  score: number;
  text: string;
  stance?: "supports" | "opposes" | "neutral";
  confidence?: number;
  rationale?: string;
}

interface JudgmentResult {
  judgment_id: string;
  title: string;
  bench: string;
  appeal_no: string;
  score: number;
  overall_stance: "supports" | "opposes" | "neutral";
  evidence: EvidenceChunk[];
}

interface RagResponse {
  query: string;
  synthesis: string;
  total_authorities: number;
  supporting_count: number;
  opposing_count: number;
  all_citations_verified: boolean;
  authorities: any[];
}

export default function VidhiLensApp() {
  const [query, setQuery] = useState("employee dismissed without opportunity of hearing in domestic enquiry");
  const [mode, setMode] = useState<"hybrid_rerank" | "hybrid" | "dense" | "keyword">("hybrid_rerank");
  const [loading, setLoading] = useState(false);
  const [results, setResults] = useState<JudgmentResult[]>([]);
  const [ragData, setRagData] = useState<RagResponse | null>(null);
  const [systemHealth, setSystemHealth] = useState<{ api: string; db: string; mlService: string } | null>(null);

  // Source Viewer Modal State
  const [selectedJudgment, setSelectedJudgment] = useState<any | null>(null);
  const [loadingSource, setLoadingSource] = useState(false);

  // Feedback State
  const [feedbackRating, setFeedbackRating] = useState<number>(5);
  const [feedbackSubmitted, setFeedbackSubmitted] = useState(false);

  useEffect(() => {
    fetch("/api/health")
      .then((r) => r.json())
      .then(setSystemHealth)
      .catch(() => setSystemHealth({ api: "down", db: "down", mlService: "down" }));
  }, []);

  const handleSearch = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (!query.trim()) return;

    setLoading(true);
    setResults([]);
    setRagData(null);
    setFeedbackSubmitted(false);

    try {
      // 1. Fetch multi-mode retrieval
      const retPromise = fetch("/api/retrieve", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query, mode, k_candidates: 30, top_judgments: 6 }),
      }).then((r) => r.json());

      // 2. Fetch grounded RAG summary
      const ragPromise = fetch("/api/rag", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query, top_k: 3 }),
      }).then((r) => r.json());

      const [retData, ragRes] = await Promise.all([retPromise, ragPromise]);

      if (retData.judgments) {
        setResults(retData.judgments);
      }
      if (ragRes && !ragRes.error) {
        setRagData(ragRes);
      }
    } catch (err) {
      console.error("Search error:", err);
    } finally {
      setLoading(false);
    }
  };

  const openSourceViewer = async (jid: string) => {
    setLoadingSource(true);
    setSelectedJudgment(null);
    try {
      const res = await fetch(`/api/judgments?id=${encodeURIComponent(jid)}`);
      const data = await res.json();
      setSelectedJudgment(data);
    } catch (err) {
      console.error("Error loading source:", err);
    } finally {
      setLoadingSource(false);
    }
  };

  const submitFeedback = async (jid: string) => {
    try {
      await fetch("/api/feedback", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query, judgment_id: jid, rating: feedbackRating }),
      });
      setFeedbackSubmitted(true);
    } catch (e) {
      console.error(e);
    }
  };

  const PRESET_QUERIES = [
    "employee dismissed without opportunity of hearing in domestic enquiry",
    "retrenchment of workman without compliance of Section 25F of Industrial Disputes Act",
    "departmental enquiry violation of principles of natural justice show cause notice",
    "misconduct by bank employee and entitlement to reinstatement with back wages",
  ];

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 font-sans">
      {/* Top Navigation */}
      <header className="border-b border-slate-200 bg-white sticky top-0 z-40 shadow-xs">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <span className="text-2xl">⚖️</span>
            <div>
              <span className="font-bold text-lg tracking-tight text-slate-900">VidhiLens</span>
              <span className="ml-2 px-2 py-0.5 text-xs font-semibold rounded bg-blue-100 text-blue-800">
                SC Employment Law
              </span>
            </div>
          </div>

          <div className="flex items-center gap-4 text-xs">
            {systemHealth ? (
              <div className="flex items-center gap-2 border border-slate-200 rounded-full px-3 py-1 bg-slate-50">
                <span className="flex items-center gap-1 font-mono">
                  <span className={`w-2 h-2 rounded-full ${systemHealth.api === "ok" ? "bg-emerald-500" : "bg-rose-500"}`} /> API
                </span>
                <span className="flex items-center gap-1 font-mono">
                  <span className={`w-2 h-2 rounded-full ${systemHealth.db === "ok" ? "bg-emerald-500" : "bg-rose-500"}`} /> DB
                </span>
                <span className="flex items-center gap-1 font-mono">
                  <span className={`w-2 h-2 rounded-full ${systemHealth.mlService === "ok" ? "bg-emerald-500" : "bg-rose-500"}`} /> ML
                </span>
              </div>
            ) : (
              <span className="text-slate-400">Connecting...</span>
            )}
            <span className="text-slate-500 font-mono">CC-BY-4.0</span>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {/* Search Hero */}
        <section className="bg-white rounded-2xl p-6 border border-slate-200 shadow-sm mb-8">
          <h1 className="text-xl font-bold text-slate-800 mb-2">Semantic Retrieval & Argument-Aware Ranking</h1>
          <p className="text-sm text-slate-500 mb-4">
            Search Indian Supreme Court precedents by proposition, factual circumstance, or statutory violation.
          </p>

          <form onSubmit={handleSearch} className="flex flex-col gap-3">
            <div className="flex gap-2">
              <input
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Describe the legal situation or argument..."
                className="flex-1 px-4 py-3 rounded-xl border border-slate-300 focus:outline-none focus:ring-2 focus:ring-blue-500 text-sm"
              />
              <button
                type="submit"
                disabled={loading}
                className="px-6 py-3 bg-blue-600 hover:bg-blue-700 text-white font-medium rounded-xl text-sm transition-colors shadow-xs disabled:opacity-50"
              >
                {loading ? "Retrieving..." : "Search Precedents"}
              </button>
            </div>

            {/* Mode Selector & Presets */}
            <div className="flex flex-wrap items-center justify-between gap-3 text-xs pt-2">
              <div className="flex items-center gap-2">
                <span className="font-semibold text-slate-600">Retrieval Mode:</span>
                {(
                  [
                    ["hybrid_rerank", "Hybrid + Reranker (Default)"],
                    ["hybrid", "Hybrid (RRF)"],
                    ["dense", "Dense Vector (BGE)"],
                    ["keyword", "Keyword (PostgreSQL FTS)"],
                  ] as const
                ).map(([mKey, label]) => (
                  <button
                    key={mKey}
                    type="button"
                    onClick={() => setMode(mKey)}
                    className={`px-2.5 py-1 rounded-md font-medium transition-colors ${
                      mode === mKey
                        ? "bg-slate-900 text-white"
                        : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>
            </div>

            {/* Quick Presets */}
            <div className="flex flex-wrap items-center gap-1.5 pt-2 text-xs text-slate-500">
              <span className="font-semibold text-slate-600">Preset Scenarios:</span>
              {PRESET_QUERIES.map((pq, idx) => (
                <button
                  key={idx}
                  type="button"
                  onClick={() => {
                    setQuery(pq);
                  }}
                  className="px-2 py-0.5 rounded bg-slate-100 hover:bg-slate-200 text-slate-700 text-left truncate max-w-xs"
                  title={pq}
                >
                  {pq}
                </button>
              ))}
            </div>
          </form>
        </section>

        {/* Loading Spinner */}
        {loading && (
          <div className="flex flex-col items-center justify-center py-16 gap-3">
            <div className="w-8 h-8 border-3 border-blue-600 border-t-transparent rounded-full animate-spin" />
            <span className="text-sm font-medium text-slate-600">Evaluating corpus & neural reranking candidates...</span>
          </div>
        )}

        {/* Grounded Legal Synthesis (RAG) */}
        {!loading && ragData && (
          <section className="bg-linear-to-r from-blue-50/70 to-indigo-50/50 rounded-2xl p-6 border border-blue-200 shadow-xs mb-8">
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-sm font-bold tracking-wider uppercase text-blue-900 flex items-center gap-2">
                <span>🤖</span> AI Grounded Legal Brief
              </h2>
              {ragData.all_citations_verified && (
                <span className="px-2.5 py-0.5 text-xs font-semibold rounded-full bg-emerald-100 text-emerald-800 border border-emerald-300">
                  ✓ 100% Corpus Grounded
                </span>
              )}
            </div>

            <div className="whitespace-pre-line text-sm text-slate-800 leading-relaxed font-sans mb-4">
              {ragData.synthesis}
            </div>

            <div className="text-xs text-slate-500 flex gap-4 pt-2 border-t border-blue-200/60 font-mono">
              <span>Supporting: {ragData.supporting_count}</span>
              <span>Adverse: {ragData.opposing_count}</span>
              <span>Total Cited: {ragData.total_authorities}</span>
            </div>
          </section>
        )}

        {/* Precedent Results List */}
        {!loading && results.length > 0 && (
          <section className="space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-bold text-slate-900">
                Retrieved Precedents ({results.length})
              </h2>
              <span className="text-xs text-slate-500 font-mono">Ranked via {mode}</span>
            </div>

            <div className="grid grid-cols-1 gap-4">
              {results.map((j, idx) => {
                const stanceBadge =
                  j.overall_stance === "supports"
                    ? "bg-emerald-100 text-emerald-800 border-emerald-300"
                    : j.overall_stance === "opposes"
                    ? "bg-rose-100 text-rose-800 border-rose-300"
                    : "bg-slate-100 text-slate-700 border-slate-300";

                return (
                  <div key={j.judgment_id} className="bg-white rounded-xl p-5 border border-slate-200 shadow-xs hover:border-blue-300 transition-colors">
                    <div className="flex items-start justify-between gap-3 mb-2">
                      <div className="flex items-center gap-2 flex-wrap">
                        <span className="font-mono text-xs px-2 py-0.5 rounded bg-slate-100 font-bold text-slate-700">
                          #{idx + 1}
                        </span>
                        <h3 className="font-bold text-base text-slate-900">{j.title}</h3>
                        <span className={`px-2 py-0.5 rounded text-xs font-semibold uppercase tracking-wide border ${stanceBadge}`}>
                          {j.overall_stance}
                        </span>
                      </div>
                      <span className="text-xs font-mono font-semibold text-blue-700 bg-blue-50 px-2 py-1 rounded">
                        Score: {j.score.toFixed(4)}
                      </span>
                    </div>

                    <div className="text-xs text-slate-500 flex flex-wrap gap-4 mb-3">
                      <span><strong>Case ID:</strong> {j.judgment_id}</span>
                      {j.appeal_no && <span><strong>Appeal:</strong> {j.appeal_no}</span>}
                      {j.bench && <span><strong>Bench:</strong> {j.bench}</span>}
                    </div>

                    {/* Evidence Chunks */}
                    <div className="space-y-2 mt-3">
                      {j.evidence.map((ev, eIdx) => (
                        <div key={eIdx} className="bg-slate-50 rounded-lg p-3 text-xs border border-slate-200/80">
                          <div className="flex items-center justify-between text-slate-600 mb-1 font-mono">
                            <span className="font-semibold text-slate-800">
                              Paragraphs {ev.para_start}–{ev.para_end}
                            </span>
                            <span className="text-slate-400">Chunk #{ev.chunk_index}</span>
                          </div>
                          <p className="text-slate-700 leading-relaxed font-sans line-clamp-3">
                            "{ev.text}"
                          </p>
                        </div>
                      ))}
                    </div>

                    {/* Actions */}
                    <div className="mt-4 pt-3 border-t border-slate-100 flex items-center justify-between">
                      <button
                        onClick={() => openSourceViewer(j.judgment_id)}
                        className="text-xs font-semibold text-blue-600 hover:text-blue-800 flex items-center gap-1"
                      >
                        📖 Inspect Full Judgment in Source Viewer →
                      </button>

                      {/* Feedback Widget */}
                      <div className="flex items-center gap-2 text-xs">
                        <span className="text-slate-500">Relevance:</span>
                        {[1, 2, 3, 4, 5].map((star) => (
                          <button
                            key={star}
                            onClick={() => {
                              setFeedbackRating(star);
                              submitFeedback(j.judgment_id);
                            }}
                            className={`hover:scale-110 transition-transform ${
                              star <= feedbackRating ? "text-amber-400" : "text-slate-300"
                            }`}
                          >
                            ★
                          </button>
                        ))}
                        {feedbackSubmitted && <span className="text-emerald-600 font-medium">Saved!</span>}
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          </section>
        )}
      </main>

      {/* Source Viewer Modal */}
      {selectedJudgment && (
        <div className="fixed inset-0 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-2xl max-w-4xl w-full max-h-[90vh] flex flex-col shadow-2xl border border-slate-200">
            {/* Modal Header */}
            <div className="p-6 border-b border-slate-200 flex items-start justify-between bg-slate-50 rounded-t-2xl">
              <div>
                <span className="text-xs font-mono text-blue-600 font-bold uppercase tracking-wider">
                  Source Provenance & Text Viewer
                </span>
                <h2 className="text-lg font-bold text-slate-900 mt-1">{selectedJudgment.title}</h2>
                <div className="text-xs text-slate-500 mt-1 space-x-3">
                  <span>Date: {selectedJudgment.decision_date || "Recorded"}</span>
                  <span>SHA-256: {selectedJudgment.raw_sha256?.slice(0, 16)}...</span>
                  <span>License: {selectedJudgment.licence || "CC-BY-4.0"}</span>
                </div>
              </div>
              <button
                onClick={() => setSelectedJudgment(null)}
                className="text-slate-400 hover:text-slate-600 text-xl font-bold p-1"
              >
                ✕
              </button>
            </div>

            {/* Modal Body: Judgment Text */}
            <div className="p-6 overflow-y-auto flex-1 text-sm text-slate-800 font-mono whitespace-pre-line leading-relaxed">
              {selectedJudgment.clean_text}
            </div>

            {/* Modal Footer */}
            <div className="p-4 border-t border-slate-200 bg-slate-50 rounded-b-2xl flex items-center justify-between text-xs text-slate-500">
              <span>{selectedJudgment.attribution}</span>
              <a
                href={selectedJudgment.source_url}
                target="_blank"
                rel="noreferrer"
                className="font-semibold text-blue-600 hover:underline"
              >
                Original AWS S3 Object ↗
              </a>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
