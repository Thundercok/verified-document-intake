# Preregistration: unflagged-page miss audit

Frozen before drawing or inspecting the sample.

- **Question:** how often does the full-text screen leave an in-scope personal-data signal on a
  page it did not flag?
- **Sampling unit:** one PDF page. Population: readable pages with no category/page hit in
  `dataset/pii_fulltext.json`. Current population size: 52,731 pages.
- **Selection:** simple random sample without replacement, `n = 100`, Python
  `random.Random(20261129).sample` over the sorted `(doc_id, page)` population. The selected
  records are kept privately in `data/private/fulltext/unflagged_sample.tsv`.
- **Review:** inspect the rendered page without opening the screen's OCR text or flags. Record only
  whether it contains an in-scope identity number, birth date, residence value, or a person-specific
  legal outcome that the screen should have signaled. Keep any notes containing names or values in
  `data/private/`.
- **Decision and estimate:** every such finding is a miss. Report misses divided by 100 and the
  one-sided exact 95% binomial upper confidence bound. Do not replace unreadable sample pages; list
  them separately. A zero-miss result would still allow a miss rate of about 2.95%, so this sample
  cannot establish a ≤1% miss rate.
- **Limitation:** the reviewer is the same agent that implemented the screen. This is a blinded
  page-level check against the detector's output, not an independent external review.
