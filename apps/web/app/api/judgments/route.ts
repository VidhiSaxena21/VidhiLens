import { NextResponse } from "next/server";
import { pool } from "@/lib/db";

export async function GET(request: Request) {
  try {
    const { searchParams } = new URL(request.url);
    const id = searchParams.get("id");

    if (!id) {
      return NextResponse.json({ error: "Missing judgment id parameter" }, { status: 400 });
    }

    const judgmentRes = await pool.query(
      `SELECT j.id, j.title, j.bench, j.appeal_no, j.decision_date, j.language,
              v.clean_text, v.raw_sha256,
              p.source_url, p.licence, p.attribution
       FROM judgments j
       LEFT JOIN judgment_versions v ON j.id = v.judgment_id
       LEFT JOIN source_provenance p ON j.id = p.judgment_id
       WHERE j.id = $1
       ORDER BY v.created_at DESC LIMIT 1;`,
      [id]
    );

    if (judgmentRes.rows.length === 0) {
      return NextResponse.json({ error: "Judgment not found" }, { status: 404 });
    }

    // Also fetch chunks for this judgment
    const chunksRes = await pool.query(
      `SELECT chunk_index, para_start, para_end, chunk_text, token_count
       FROM judgment_chunks
       WHERE judgment_id = $1
       ORDER BY chunk_index ASC;`,
      [id]
    );

    const judgment = judgmentRes.rows[0];
    judgment.chunks = chunksRes.rows;

    return NextResponse.json(judgment);
  } catch (err: any) {
    return NextResponse.json({ error: err.message || "Internal Server Error" }, { status: 500 });
  }
}
