import { NextResponse } from "next/server";
import { config } from "@/lib/config";

export async function POST(request: Request) {
  try {
    const body = await request.json();
    const { query, mode = "hybrid_rerank", k_candidates = 30, top_judgments = 10, filters } = body;

    if (!query || typeof query !== "string") {
      return NextResponse.json({ error: "Query parameter is required" }, { status: 400 });
    }

    const res = await fetch(`${config.ML_SERVICE_URL}/retrieve`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query, mode, k_candidates, top_judgments, filters }),
    });

    if (!res.ok) {
      const err = await res.text();
      return NextResponse.json({ error: `ML Service error: ${err}` }, { status: res.status });
    }

    const data = await res.json();
    return NextResponse.json(data);
  } catch (err: any) {
    return NextResponse.json({ error: err.message || "Internal Server Error" }, { status: 500 });
  }
}
