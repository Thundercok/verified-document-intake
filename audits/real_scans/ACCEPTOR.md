# Learned acceptor with a calibrated 1% risk threshold (design, 2026-12-11)

Status: **DROPPED 2026-12-15. v13 stays the method. Kept as a negative result; not pre-registered, no new batch read.**

## Why

v3 to v13 each added a hand rule for the last batch's error. The next batch found a new one (v13
failed on batch 14). The rules also cost coverage: on batches 12 to 14 the vetoes (B, G, H, R)
removed 4 to 15 correct reads per batch and caught 1 error in total.

## What

One score per document replaces the veto chain; one threshold replaces the per-batch certificate.

1. **Candidate.** v11's read before any veto; else Vision's page-1 read when it passes the format
   checks (`acceptor.candidate`). No candidate: abstain.
2. **Features.** Binary signals the code already computes: which readers agree with the candidate
   (Qwen, Vision on the red-dropout image, Tesseract, text layer, Gemma), where it was read (page 1,
   authentication block, closing sentence, damaged date), scan or not, multi-page, type from the
   read's own tail, and which veto (B, G, H, R) would fire. **Never** the PDF file name or the
   listing: the file name nearly copies the answer key.
3. **Model.** L2 logistic regression, ~25 weights (no new dependency: `scipy.optimize`).
4. **Threshold.** Learn-then-Test on batches the model was not trained on: test accept sets from
   strict to loose with the repo's binomial test (H0: error ≥ 1%, p = P(Bin(n, 0.01) ≤ k)); keep the
   loosest set before the first failure. With probability ≥ 0.9 its error rate is ≤ 1%, provided
   the new batch is exchangeable with the calibration batches.
5. **Label.** The page as adjudicated on disk (`adjudication.json`), else the listing; same as
   `rescore.py`. Reproduces v13's counts on batches 13 and 14.

## Phase A: in-sample (this file's numbers are descriptive)

`acceptor.py lobo`: for each batch, train on the others minus the 3 latest, calibrate on those 3,
test on the batch. Compared with v13 on the same batch, **but v13 was developed on batches 1 to 12**,
so v13's numbers on 3 to 12 are in-sample too.

### Phase A result (2026-12-15, batches 3 to 14, l2 = 1, 3 calibration batches)

Certified on 5 of 12 batches (5, 6, 8, 10, 13); 18 wrong accepts in total (batch 12: 6; batches 9
and 14: 3 each). The threshold is unstable: batch 4 accepts 118 of 500 (v13: 405). On the batches it
passes it adds 1 to 3 points of coverage over v13. **Verdict: the guarantee does not hold on these
batches. Not ready for pre-registration.** Reproduce: `acceptor.py features 3..14`, then `lobo`.

### Phase A, second try (2026-12-15): boosted trees + disagreement features

`lobo --model gbm` (own numpy boosting, depth 2, 120 rounds) and 11 new features (how many of 4
readers give the same number, leading number or date; leading-number length; page count; red in
header). Boosted: certified on 3 of 12 batches, no accept at all on 3, 7 wrong on batch 14.
Logistic with the new features: certified on 2 of 12. **Worse than the first try.** The binding
limit is the calibration step plus too few errors to learn from (about 30 wrong reads in 4,900).

## Phase B: pre-registration (not pursued)

Not started and not planned: Phase A did not meet the bar, so no weights or threshold are frozen
and no fresh batch is read for this method. v13 stays the final method.

## Known limits

- **Gemma and the last-page Qwen read exist only where an earlier rule asked for them.** The features
  carry that selection. A fresh batch must run the readers with the same selection, or every
  reader on every document plus a re-fit on batches where that was done.
- **Coverage ceiling.** Candidates exist for 87 to 89% of documents; the rest have no read to accept.
- **Power.** On 500 documents one error needs ≥ 388 accepts to certify. A 1,000-document test batch
  allows 3 errors at ~800 accepts.
- **Batches are not exchangeable.** Batch 5 had 81 consolidated texts, batch 7 had 10. The guarantee
  holds for documents like the calibration batches.
