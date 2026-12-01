Documents screened: 3226 of 3226; pages: 53068 (text layer 23670, Vision OCR 20862, Tesseract fallback 8532, manual review 4, unreadable 0).
Documents with at least one flag: 119.

## Unflagged-page miss audit

A pre-registered simple random sample of 100 readable pages was visually reviewed by the agent
that implemented the screen: **0 in-scope misses**, one-sided exact 95% binomial upper bound
**2.95%**.

A second pre-registered sample of 300 pages, drawn without replacement from 52,631 eligible
unflagged readable pages after excluding the first sample, was reviewed blind by a separate agent
that saw page images only: **0 in-scope misses**, no ambiguous pages, one-sided exact 95% binomial
upper bound **0.994%** (no finite-population correction). This is a separate AI review, not an
external human or domain-expert audit. The binomial bound does not establish zero risk or generalize
beyond this central-government document collection. Both selections, mappings, images, and review
logs are retained under ignored `data/private/fulltext/` paths.

The release builder now quarantines whole documents automatically if any full-text category fires,
any page required manual review, or any header/seal OCR contains an identity marker. Their OCR
records are removed too. False positives reduce coverage; they do not require a human override.
This conservative gate does not prove that unflagged pages are free of personal data.

### Two-engine OCR pilot

On the same 300 randomly selected unflagged pages, local Tesseract produced readable text on 299;
one page was unreadable. Only 248 were genuinely cross-engine reads: 51 primary pages had already
come from Tesseract, so the second pass used the same engine on those pages. Median normalized
character agreement was **95.47%**; 112 pages fell below the exploratory 90% threshold, 51 need
human attention because they are same-engine comparisons, and one was unreadable (**164 pages
prioritized total**). Agreement is not an accuracy estimate and the median is inflated by repeated
same-engine reads. A human must compare each private review record with its source PDF, then select
or correct the text. This exploratory pilot does not cover flagged documents or all 53,068 pages;
the full second pass has not been run.

| Category | Documents | Most common types |
|---|---:|---|
| `id_number` | 9 | NĐ 5, VBHN 2, QĐ 1, TT 1 |
| `birth_date` | 4 | TT 2, CĐ 1, CT 1 |
| `residence` | 16 | TT 5, NĐ 5, QH16 2, QĐ 2, VBHN 1 |
| `person_status` | 95 | VBHN 39, NĐ 22, QH15 12, TT 6, QĐ 5 |
