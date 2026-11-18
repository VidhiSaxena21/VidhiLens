"""
pipeline/chunking.py
====================
Deterministic, paragraph-aligned legal text chunking algorithm.

Why paragraph alignment matters in Legal Precedents:
- A legal reasoning or proposition is stated across one or a few numbered paragraphs.
- Arbitrary token-split boundaries cut legal tests (e.g. Wednesbury unreasonableness,
  rules of natural justice) in half.
- We group 2 to 4 consecutive paragraphs into a chunk (approx 300 to 500 words),
  with a 1-paragraph overlap to preserve continuity.
"""

from typing import Any


def estimate_tokens(text: str) -> int:
    """Rough token approximation (avg 1.3 words per token)."""
    return int(len(text.split()) * 1.3)


def chunk_judgment_paragraphs(
    paragraphs: list[dict[str, Any]],
    target_words: int = 350,
    max_words: int = 600,
    para_overlap: int = 1,
) -> list[dict[str, Any]]:
    """
    Groups paragraphs into retrievable chunks respecting paragraph boundaries.
    """
    if not paragraphs:
        return []

    chunks = []
    i = 0
    chunk_index = 0

    while i < len(paragraphs):
        current_paras = []
        word_count = 0
        start_idx = i

        while i < len(paragraphs):
            p = paragraphs[i]
            p_text = p.get("text", "").strip()
            p_words = len(p_text.split())

            # If adding this paragraph exceeds max_words and we already have at least 1 paragraph, break
            if current_paras and (word_count + p_words > max_words):
                break

            current_paras.append(p)
            word_count += p_words
            i += 1

            # If we met target_words, stop grouping
            if word_count >= target_words:
                break

        if not current_paras:
            break

        chunk_text = "\n\n".join(
            f"[{p.get('para_number', '?')}] {p.get('text', '')}"
            if p.get("para_number", 0) > 0
            else p.get("text", "")
            for p in current_paras
        )

        p_start = current_paras[0].get("para_number", 0)
        p_end = current_paras[-1].get("para_number", 0)

        chunks.append({
            "chunk_index": chunk_index,
            "para_start": p_start,
            "para_end": p_end,
            "chunk_text": chunk_text,
            "token_count": estimate_tokens(chunk_text),
            "word_count": word_count,
        })
        chunk_index += 1

        # Advance with overlap: step back by `para_overlap` paragraphs if possible
        if i < len(paragraphs) and para_overlap > 0:
            step_back = min(para_overlap, len(current_paras) - 1)
            i -= step_back

    return chunks
