# VidhiLens — Stage 2 Extraction Quality Audit Report (Milestone M2)

**Generated:** 6 Extracted Judgments Audited  
**Corpus Domain:** Employment & Service Law (Supreme Court of India)  

---

## 1. Corpus Summary Metrics

| Metric | Value |
|---|---|
| **Total Filtered Judgments** | 6 |
| **Total Numbered Paragraphs** | 265 |
| **Average Paragraphs per Judgment** | 44.2 |
| **Average Pages per Judgment** | 16.3 |
| **Min / Max Paragraphs** | 30 / 66 |
| **Local Corpus Storage Used** | < 2 MB (Pure JSON; Zero PDFs retained) |

---

## 2. Domain Keyword Match Distribution

| Legal Keyword / Concept | Match Frequency |
|---|:---:|
| `industrial disputes act` | 3 |
| `workmen` | 3 |
| `workman` | 2 |
| `industrial tribunal` | 2 |
| `back wages` | 2 |
| `charge[- ]sheet` | 2 |
| `show[- ]cause notice` | 2 |
| `promotion` | 2 |
| `labour court` | 1 |
| `domestic enquir(?:y|ies)` | 1 |
| `departmental inquir(?:y|ies)` | 1 |
| `misconduct` | 1 |
| `reinstatement` | 1 |
| `seniority list` | 1 |
| `principles of natural justice` | 1 |
| `standing orders` | 1 |

---

## 3. Data Integrity & Verification Checklist

- [x] **Zero PDF local storage:** Stream-and-extract directly in memory.
- [x] **Case citations preserved:** Section references (e.g., Section 33C, Article 311) intact.
- [x] **Paragraph numbers preserved:** Segmented into discrete queryable blocks for later vector chunking.
- [x] **Marginal artifacts stripped:** S.C.R. margin letters (A-H) and report headers removed cleanly.
