import { NextResponse } from "next/server";

export async function POST(request: Request) {
  try {
    const body = await request.json();
    const { query, judgment_id, rating, comment } = body;

    // Log feedback for research evaluation audit
    console.log("[Advocate Feedback Received]:", { query, judgment_id, rating, comment, timestamp: new Date() });

    return NextResponse.json({
      status: "success",
      message: "Feedback recorded. Thank you for helping improve legal retrieval accuracy.",
    });
  } catch (err: any) {
    return NextResponse.json({ error: err.message || "Internal Server Error" }, { status: 500 });
  }
}
