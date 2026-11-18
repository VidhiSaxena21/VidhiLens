# Supreme Court Judgment Structure & Layout Notes (Phase 2.1)

Audited against 5 real judgments sampled from the AWS Open Data corpus across 2018, 2020, 2022, and 2024:
- `2018/2018_3_177_195_EN.pdf` (19 pages)
- `2020/2020_10_791_856_EN.pdf` (66 pages)
- `2022/2022_7_490_492_EN.pdf` (3 pages)
- `2022/2022_12_246_256_EN.pdf` (11 pages)
- `2024/2024_9_770_773_EN.pdf` (4 pages)

---

## 1. Document Anatomy & Common Headers

1. **Marginal Alphabets (A to H):**
   - Official Supreme Court Reports (S.C.R.) publications contain margin guide letters `A`, `B`, `C`, `D`, `E`, `F`, `G`, `H` used by law reporters for indexing.
   - *Cleaner Action:* Strip isolated lines containing single uppercase letters A–H on the left margin.

2. **Citations & Bench Header:**
   - Usually follows the pattern:
     - `[2024] 9 S.C.R. 770 : 2024 INSC 762`
     - Case Title: `<Appellant> v. <Respondent>`
     - Appeal Identifier: `(Civil Appeal No. ...)` or `(Criminal Appeal No. ...)`
     - Bench: `[Surya Kant and Ujjal Bhuyan, JJ.]`
     - Decision Date: `27 September 2024` or `JULY 21, 2022`

3. **Headnotes / Subject Index:**
   - In S.C.R. editions, a headnote summary or "Issue for Consideration" precedes the main judgment body.

4. **Paragraph Numbering Conventions:**
   - Standard numbering follows: `1.`, `2.`, `3.` (or occasionally `[1]`, `(1)`).
   - Paragraphs start at the beginning of a line with the digit, followed by a period/closing bracket and whitespace.
   - Some procedural/preliminary orders lack paragraph numbers and use sequential narrative blocks.

5. **Final Order / Disposition:**
   - Located at the end of the text: "Appeal allowed", "Appeal dismissed", "Ordered accordingly", or "No order as to costs".

---

## 2. Rules for Clean Extraction Without Destroying Legal Meaning

- **Do NOT remove numbers, section symbols, or article numbers:** e.g., `Section 33C(2)`, `Article 311`, `Section 25F`.
- **Do NOT strip case citations:** e.g., `(2010) 3 SCC 514`, `AIR 1964 SC 477`.
- **Preserve legal negation keywords:** `not`, `no`, `never`, `quashed`, `set aside`, `dismissed`.
- **Remove only running publication artifacts:** S.C.R. running page headers, marginal letters `A`-`H`, and repeated page footers.
