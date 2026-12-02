# Pre-registration: real scans with real seals

Written on 2026-11-25, after looking at one sample page and before any OCR of the set.

## Data

The first PDF of each of the 250 most recent documents listed on vanban.chinhphu.vn, if it is
at most 5 MB: 193 files. Public government documents. The listing gives each document's number
("2303/QĐ-TTg") and issue date; these are the ground truth. Nothing else is labelled.

Seen on the sample before writing this: the number and the day and month are filled in **by
hand** on a typed template, and the red seal sits on the signer block, not on the number or date.

## Fields and engines

- Page 1: the document number after "Số" and the issue date ("ngày .. tháng .. năm ..").
- Last page: the signer block under the seal (title such as "THỦ TƯỚNG", "KT. BỘ TRƯỞNG").
- Engines: Apple Vision and Tesseract `vie`, on the page as scanned and after red-ink dropout
  (R − max(G, B) > 40 set to white, the rule of `audits/ocr_pilot/dropout.py`).

## Thresholds (fixed now, not to be moved after the results)

1. **Printed scope.** Vision's exact-match rate on page 1, as scanned:
   GO if number ≥ 95% and date ≥ 95%; ITERATE if both ≥ 80%; RETHINK below 80% (then the number
   and date of real documents have to come from somewhere other than OCR).
2. **Red dropout on real seals.** On last pages that carry red ink (share > 0.2%), the share
   where a signer title from a closed list is read:
   GO for dropout if it does not fall and page-1 exact match drops by at most 1 point;
   KILL dropout if the title share falls or page-1 exact match drops by more than 2 points.
3. **Verifier.** Among Vision reads that pass the deterministic checks (well-formed number, a
   year inside the number equal to the year of the date, a valid date not after the listing
   date), the share that is still wrong, with its 95% upper bound. No GO bar: 193 documents
   cannot certify 1% (a zero-error certificate needs about 230 units).

## Confirmation batch (written 2026-11-26, before listing or downloading it)

The parser of RESULTS §4 ("v2": `read_number2`, `read_date2`, `checks_pass`) was written after
seeing the errors of the first 193 documents, so its 1-in-168 is optimistic. It is frozen as of
commit a0bdc77 and run unchanged on documents the project has not seen: listing positions 251–500
on vanban.chinhphu.vn as of 2026-11-26, minus any already in the first batch, first PDF at most
5 MB. Only input paths may change in the code; no parser or check.

1. **Primary.** Vision, as scanned, v2: wrong among accepted, with its 95% upper bound.
   GO (v2 becomes the parser) if the upper bound is ≤ 3%; KILL v2 (back to v1, and the §4 gain is
   reported as not replicated) if it is > 5%; ITERATE in between.
2. **Replication of §1.** Vision number and date exact match, same bars as §1 (≥ 95% each).
3. **Certificate.** Computed on this batch alone, never pooled with the first 193 (v2 was fitted
   to them). A zero-error certificate at α = 1%, δ = 0.1 needs at least 230 accepted documents;
   if fewer are accepted, say so and do not certify.

## Third batch (v3) (written 2026-11-26, before listing or downloading it)

The confirmation batch killed v2. v3 was then written on batches 1 and 2 (386 documents), so its
numbers there are in-sample:

- `read_number3` (v2 plus "&"), `read_date2`, and `checks_pass3`: `checks_pass` plus "TT, NĐ,
  VBHN, TTLT and QH numbers carry a /YYYY/ segment" (true for 496 of the 498 listed numbers of
  batches 1 and 2, the two exceptions being VBHN). This catches the slash read as "1".
- A second read: Qwen3.5-4B (MLX 4-bit, greedy, 96 tokens) on the header crop scaled to 1240 px
  wide, with `header_prompt.txt`. A document is accepted only if Qwen's number and date equal
  Vision's.

On batches 1 and 2 the rules alone accept 334, 2 wrong (both handwritten digits: "2223" read as
"2023", "1918" as "4948"). Adding the agreement accepts 296 (76.7%), 0 wrong. Qwen disagrees on
both errors, and also rejects 36 documents that Vision read correctly. Qwen is not independent of
Vision: at full resolution it made the same "2223" → "2023" error.

v3 is frozen as of the commit that adds this section: `run_scans.py`, `header_prompt.txt`,
`vlm_ocr.py`, the model and the 1240 px scale. Only input paths may change.

**Data.** Listing positions 501 onward on vanban.chinhphu.vn as listed on 2026-11-26, skipping
any document already in batch 1 or 2, first PDF at most 5 MB, in listing order, until 340 PDFs
are downloaded. 340 is set so that about 260 are expected to be accepted at the dev coverage (76.7%), and about
250 at the lower batch-1 coverage (73.6%), both above the 230 the certificate needs.

1. **Primary.** v3 (rules + agreement): wrong among accepted, with its 95% upper bound.
   GO if the upper bound is ≤ 3%; KILL v3 if it is > 5% (then two on-device engines that agree
   are not a second source, and the number and date need an exact side A such as the issuing
   register); ITERATE in between.
2. **Coverage.** Accepted share ≥ 70%. Below that, v3 sends too much to a person to be worth its
   cost, whatever its error rate.
3. **Certificate.** On this batch alone, never pooled with batches 1 and 2. At α = 1%, δ = 0.1 it
   needs at least 230 accepted and, in practice, no error (one error needs 388 accepted). If the
   batch falls short, say so and do not certify. A certificate covers central-government
   documents on this site in this period, not commune paperwork.
4. **Report only.** The rules alone, and how many correct Vision reads Qwen's disagreement costs.

## Fourth batch (v4) (written 2026-11-26, before listing or downloading it)

v3 passed its bar on the third batch (upper bound 2.9%), and its three errors against the listing
were listing faults. v4 was then written on all 726 documents of batches 1–3, so its numbers there
are in-sample: 574 accepted (79.1%), 0 wrong against the page, 3 listing faults (batch 3 alone:
247 of 340, 72.6%).

v4 (`read_v4`, stage 1 only): every number Vision's header text could stand for
(`read_numbers4`), Vision's date (`read_date2`), `checks_pass3`, the e-signature check
(`emblem_ok`: if the page prints an e-signature time, the issue date must be 0–14 days before
it), and agreement with Qwen3.5-4B's read of the 1240 px header (`agree4`: "Đ"/"D" and a
day-month swap tolerated in Qwen's read). Accepted only if exactly one candidate passes and
agrees. It is frozen as of the commit that adds this section; only input paths may change.

**Data.** Listing positions 1001 onward on vanban.chinhphu.vn as listed on 2026-11-26, skipping
any document already in batches 1–3, first PDF at most 5 MB, in listing order, until 500 PDFs
are downloaded. At the dev coverage (72.6–85.5% per batch) that is 360–430 accepted: enough for a
certificate with no error, and with one error if coverage is at least 78%.

**Truth: the page, adjudicated blind.** The listing is wrong about 1% of the time, so truth is
the listing except where it disagrees with an accepted read. For each such document
(`run_scans.py --to-adjudicate` prints the ids only), a reader opens the header image without
seeing any engine's read or the listing's value, writes the number and date the page shows into
`adjudication.json`, and that becomes the truth. If the page cannot be read with certainty, the
listing stands. Documents that agree with the listing are not looked at; a listing fault that
both engines reproduce exactly would be missed, which is reported as a limit.

1. **Primary.** v4, wrong against the page among accepted, 95% upper bound. GO if ≤ 3%;
   KILL v4 if > 5%; ITERATE in between.
2. **Coverage.** Accepted share ≥ 70%.
3. **Certificate.** On this batch alone, never pooled with batches 1–3. Binomial test at
   α = 1%, δ = 0.1 (`binom_cdf(k, n, α) ≤ δ`, n ≥ 230). If it passes, the claim is: on central
   government documents published on this site in this period, v4's accepted number-and-date
   pairs are wrong at most 1% of the time, with 90% confidence. Not commune paperwork, not phone
   photos.
4. **Report only.** Errors against the listing as published; the full-resolution Qwen re-read of
   rejections (it let a shared error through on dev); scans versus PDFs.

## Blind spot check of the fourth batch (written 2026-11-26, after scoring batch 4, before drawing the sample)

The batch-4 truth was the listing, except for the 2 accepted documents that disagreed with it. An
accepted document whose listing entry is wrong in exactly the way both engines read it would not
have been looked at. This check measures that blind spot. It cannot confirm the certificate: 0 of
100 still allows a hidden-error rate of up to 3.0% (one-sided 95%). What it can do is falsify the
certificate. One hidden error makes the count 2 of 395, and 2 errors need at least 531 accepted
documents.

**Population.** The 394 batch-4 documents that v4 accepts at stage 1 and that agree with the
listing (233 scans).

**Sample.** 100 ids drawn by `random.Random(20261126).sample(sorted(ids), 100)`, drawn after
this section is committed. The script prints the ids only.

**Reading.** For each id, the reader sees only that page's header image. The image is cropped
to a band from 30% to 65% of the header's height and is otherwise as rendered. If the number line
or the date line falls outside the band, the reader is shown the full header. The reader sees no
engine read and no listing value, and writes the number and date the page shows into
`data/private/vbcp4/spot_check.json`, or "?" for a field that cannot be read with certainty. This
is the same reader as the adjudication: the agent that built v4. That is a limit.

**Scoring.** The reader's reads are compared with the value both the listing and v4 give. The
comparison folds "Đ"/"D", ignores spacing and maps Cyrillic letters to Latin. If they differ, the
reader looks at that field again, zoomed in, knowing only that there is a mismatch and not the
value. The reader then keeps or corrects their read. A confirmed mismatch, where the reader is sure,
is a hidden error. A mismatch the reader withdraws is a reader error. Both counts are reported.

1. **Primary.** If there is at least 1 hidden error, the batch-4 certificate is withdrawn and the
   README says so. If there are 0, the certificate stands and the README reports the 3.0% bound
   that this check leaves.
2. **Report only.** The number of "?" fields, the reader-error count, and scans versus PDFs.

## Fifth batch (v5) (written 2026-11-26, before listing or downloading it)

v4 passed on batch 4 (1 wrong in 395 accepted, upper bound 1.2%, certificate p = 0.094). Its one
error was "QĐ" written as "QD": Vision dropped the stroke, the Đ/D tolerance let it agree with
Qwen, and v4 output Vision's spelling. v5 (`read_v5`) is `read_v4` plus `merge_d`. If Vision's
read and the agreeing Qwen read differ only in "Đ"/"D", then segment by segment Qwen's spelling
replaces Vision's only when Vision's segment is not a code in `issuer_codes.txt` and Qwen's is.
That file holds the 69 letter segments in the listings of batches 1–4. The rule is narrower than
"keep Đ if either engine saw it", which was tried first: Qwen also adds the stroke ("BGDĐT" read
as "BGĐĐT"), and that version broke 3 documents in-sample. In-sample on batches 1–4 (1,226
documents), v5 differs from v4 on 1 document, the batch-4 error, and accepts 969 with 0 wrong
against the page. v5 is frozen as of the commit that adds this section: `run_scans.py`,
`issuer_codes.txt`, `header_prompt.txt`, `vlm_ocr.py`, the model and the 1240 px scale. Only input
paths may change.

**Data.** Pages 37 onward of the listing on vanban.chinhphu.vn as of 2026-11-26, read with the
batch-4 lister (50 documents a page, older than batch 4). Any document whose number is in the
listings of batches 1–4 is skipped. First PDF at most 5 MB, in listing order, until 500 PDFs are
downloaded.

**Truth: the page, read blind, with no person involved.** All reads are by the agent that built
v5. It sees a header image and nothing else: no engine read and no listing value. This is the
same limit as batch 4.
- Every v5 accept that disagrees with the listing (`--to-adjudicate5`, ids only) is read from the
  full header and written to `adjudication.json`. If the page cannot be read with certainty, the
  listing stands.
- A spot check of the accepts that agree with the listing: 100 ids drawn by `--spot5`
  (`random.Random(20261127).sample`), each read from the 30–65% band of the header, or the full
  header if a field falls outside the band, into `spot_check.json`. If a read disagrees with the
  listing, the reader looks again, zoomed in, knowing only that there is a mismatch. A read the
  reader confirms goes into `adjudication.json` and counts as an error in the primary. A read the
  reader withdraws is reported as a reader error.
- Hidden errors among the roughly 290 agreeing documents that are not sampled stay unseen. This
  is reported as a limit.

1. **Primary.** v5, wrong against the page among accepted, with its 95% upper bound. GO if ≤ 3%;
   KILL v5 if > 5%; ITERATE in between.
2. **Coverage.** Accepted share ≥ 70%.
3. **Certificate.** On this batch alone, never pooled. Binomial test at α = 1%, δ = 0.1
   (n ≥ 230). The claim if it passes is the same as for batch 4: central government documents
   on this site, this period, accepted pairs wrong at most 1% of the time with 90% confidence. If
   the spot check finds a hidden error, it counts. If it finds none, the README restates that up
   to about 3% of the unsampled agreeing documents could still hide one.
4. **Report only.** v4 on the same documents; scans versus PDFs; errors against the listing as
   published; "?" fields and reader errors in the spot check. No full-resolution re-read this time.

## Sixth batch (v6) (written 2026-11-27, before listing or downloading it)

v5 passed risk on batch 5 (0 wrong in 328 accepted, upper bound 0.9%, certificate p = 0.037) but
missed coverage (65.6% against 70%). The misses were mostly consolidated texts (VBHN): 81 of the
500, and v5 accepted none. Two causes, both seen in batch 5 and therefore in-sample:
1. In 2026 VBHN numbers dropped the year ("37/VBHN-BXD"; no year in 0 of 42 listed VBHN in batch
   1, 48 of 86 in batch 4, 127 of 127 in batch 5). v3–v5 demanded a year for VBHN.
2. A VBHN page 1 has no "Số:" line. The number and date are printed in the authentication block
   ("XÁC THỰC VĂN BẢN HỢP NHẤT") at the end of the main text, laid out like a header.

v6 (`read_v6`) is v5 with two changes:
- `checks_pass6`: a VBHN number may have no year segment if its leading number has at most 4
  digits (so "712026/VBHN", a slash read as "1", still fails). Nothing else changes.
- If page 1 gives no accept, the authentication block is looked for in the PDF text layer
  (`auth_locate`: the last page holding the phrase, and its height). That page is rendered and a
  full-width band from 3% above to 8% below the phrase is cropped (`auth.png`, and `auth_small.png`
  at 1240 px for Qwen). Vision and Qwen read it with the same prompt as the header, and the same
  `accept` rule applies (date, emblem, format checks, exactly one candidate agreeing with Qwen,
  `merge_d`), except that only a VBHN number is accepted from it. Scans have no text layer, so v6
  never finds the block in a scan and abstains on a scanned VBHN with no number on page 1.

In-sample (batches 1–5, 1,726 documents, all reads already made; truth = listing except
`adjudication.json`): v6 accepts 1,362 (v5: 1,297), 0 wrong; every
v5 accept is kept. By batch: 162, 165, 248, 408 and 379 of 193, 193, 340, 500 and 500 (v5: 162, 165,
247, 395, 328). From the block: 6 in batch 4 and 51 in batch 5 (of 24 and 62 blocks found). All 553
VBHN numbers in the five listings pass checks_pass6. The 57 block accepts were not read blind, so
"0 wrong" for them is against the listing only. In batch 5 these numbers lift coverage from 65.6%
to 75.8%, but on the data v6 was built on. v6 is frozen as of the commit that adds this section:
`run_scans.py`, `issuer_codes.txt` (unchanged from v5), `header_prompt.txt`, `vlm_ocr.py`, the
model and the 1240 px scale. Only input paths may change.

**Data.** Pages 57 onward of the listing on vanban.chinhphu.vn as of 2026-11-27, read with the
batch-5 lister (older than batch 5). Any document whose number is in the listings of batches 1–5
is skipped. First PDF at most 5 MB, in listing order, until 500 PDFs are downloaded. These
documents are older, so fewer VBHN may lack the year; that is part of what is tested.

**Truth: the page, read blind, with no person involved.** As batch 5. All reads are by the agent
that built v6; it sees an image and nothing else: no engine read, no listing value.
- Every v6 accept that disagrees with the listing (`--to-adjudicate6`, ids only) is read from the
  image the accept came from (the full header, or `auth.png` for an accept from the block) and
  written to `adjudication.json`. If the image cannot be read with certainty, the listing stands.
- A spot check of the accepts that agree with the listing: 100 ids drawn by `--spot6`
  (`random.Random(20261128).sample`), each read from the 30–65% band of the header, or from
  `auth.png` for an accept from the block, into `spot_check.json`. A mismatch is looked at again,
  zoomed in, knowing only that there is a mismatch. A confirmed read goes into `adjudication.json`
  and counts as an error; a withdrawn read is reported as a reader error. Hidden errors among the
  unsampled agreeing accepts stay unseen; this is reported as a limit.

1. **Primary.** v6, wrong against the page among accepted, with its 95% upper bound. GO if ≤ 3%;
   KILL v6 if > 5%; ITERATE in between.
2. **Coverage.** Accepted share ≥ 70%.
3. **Certificate.** On this batch alone, never pooled. Binomial test at α = 1%, δ = 0.1
   (n ≥ 230). Same claim as for batches 4 and 5 if it passes.
4. **Report only.** v5 on the same documents; scans versus PDFs; VBHN versus the rest (by the
   listing's type); accepts from the authentication block, with their errors; errors against the
   listing as published; "?" fields and reader errors in the spot check.

## Seventh batch (v7) (written 2026-11-27, before listing or downloading it)

v6 passed both bars on batch 6 (0 wrong in 355 accepted, upper bound 0.8%, certificate p = 0.028;
coverage 71.0%, one point over the bar, 95% interval 66.9–74.8%). VBHN stayed the weak part: 31 of
107 accepted, all from the authentication block. Looked at after scoring, so in-sample: of the 98
VBHN with a text layer, `auth_locate` missed the block in 59. Two causes: the National Assembly
Office (VPQH) text layer is an OCR layer with a broken font ("xAc THl/C VAN BAN HQP NHA T"), so
`AUTH_RE` never matches; and in clean layers the phrase is split over text fragments in ways the
8-fragment window misses.

v7 (`auth_locate7`) changes only the locator. Each text fragment is folded (marks stripped, upper
case, A–Z and 0–9 only), the fragments are joined with an index map, and the pattern
`XACTH\w{0,3}VANBANH\w{0,3}PN(H|II|B)AT` is searched; the block is placed at the fragment where the
last match on the page starts. The page is the last page with a match. Crop, prompt, reading and
the accept rule are v6's (`read_v6`, VBHN numbers only from the block). Scans still have no path.

In-sample (batches 1–6, 2,226 documents, reads already made; truth = listing except
`adjudication.json`; the new accepts in batches 1–6 were not read blind): IN_SAMPLE.
- The v7 locator finds every block v6 found, on the same page, with a pixel-identical crop (125 of
  125 in batches 4–6), and 119 more, all in VBHN; it finds none in a document that is not a VBHN.
- Accepted, v6 → v7: batch 1 162 → 162, batch 2 165 → 165, batch 3 248 → 248, batch 4 408 → 409,
  batch 5 379 → 384, batch 6 355 → 396 (79.2%; VBHN 31 → 72 of 107). 0 wrong in all six. v7 cannot
  lose a v6 accept: page 1 is unchanged and every v6 block is a v7 block with the same crop.
- From batch 7 on, v6 (report only) reuses the v7 reads of a block v6 also finds (same image).

v7 is frozen as of the commit that adds this section: `run_scans.py`, `issuer_codes.txt`
(unchanged from v5), `header_prompt.txt`, `vlm_ocr.py`, the model and the 1240 px scale. Only
input paths may change.

**Data.** Pages 81 onward of the listing on vanban.chinhphu.vn as of 2026-11-27, read with the
batch-6 lister (older than batch 6). Any document whose number is in the listings of batches 1–6
(downloaded or not) is skipped. First PDF at most 5 MB, in listing order, until 500 PDFs are
downloaded. These documents are older again; how many VBHN they hold is part of what is tested.

**Truth: the page, read blind, with no person involved.** As batch 6, except the spot check. All
reads are by the agent that built v7; it sees an image and nothing else: no engine read, no
listing value.
- Every v7 accept that disagrees with the listing (`--to-adjudicate7`, ids only) is read from the
  image the accept came from (the full header, or `auth7.png`) and written to `adjudication.json`.
  If the image cannot be read with certainty, the listing stands.
- Spot check of the accepts that agree with the listing (`--spot7`): **every** accept from the
  authentication block, read from `auth7.png`, because the block is the path v7 widens; and 100
  accepts from page 1 drawn by `random.Random(20261129).sample`, read from the 30–65% band of the
  header. Into `spot_check.json`. A mismatch is looked at again, zoomed in, knowing only that there
  is a mismatch. A confirmed read goes into `adjudication.json` and counts as an error; a withdrawn
  read is reported as a reader error. Hidden errors among the unsampled page-1 accepts stay unseen;
  this is reported as a limit.

1. **Primary.** v7, wrong against the page among accepted, with its 95% upper bound. GO if ≤ 3%;
   KILL v7 if > 5%; ITERATE in between.
2. **Coverage.** Accepted share ≥ 70%.
3. **Certificate.** On this batch alone, never pooled. Binomial test at α = 1%, δ = 0.1
   (n ≥ 230).
4. **Report only.** v6 and v5 on the same documents; scans versus PDFs; VBHN versus the rest (by
   the listing's type); accepts from the block, with their errors; errors against the listing as
   published; "?" fields and reader errors in the spot check.

## Eighth batch (v8) (written 2026-11-27, before listing or downloading it)

v7 on batch 7: 350 of 500 accepted (70.0%, exactly at the bar), 2 wrong against the page, upper
bound 1.8%, certificate p = 0.319, not certified. Both errors were handwritten numbers on page 1
that Vision and Qwen read the same wrong way. Looked at after scoring, so in-sample:
- id 366: Vision read "2491QĐ-TTg" with no slash. `read_numbers4` turns that into two candidates
  that both pass the checks, 2491 and 249 (slash read as "1"). Qwen said 249; v7 took it.
- id 192: "2615/QĐ-TTg", read 2645 by both. On the same day the same register issued 2622 and
  2623; 2634 is dated three days later. The number does not fit the register's order.

v8 (`read_v8`, `register_drop`) is v7 with two abstentions:
- **A.** If more than one candidate passes the checks, abstain (on page 1 and in the block). Qwen
  sees the same pixels Vision found unclear, so it is not an independent tie-breaker.
- **B.** Within the batch, accepts are grouped by register (the part after the number, the number
  of "/" segments, the year of the date). Two accepts conflict when the higher number carries the
  earlier date. The accepts in the most conflicts are dropped, all of them on a tie, until none
  conflict. B uses only the batch's own reads, never the listing. With few documents from one
  register it does nothing; on a single document it does nothing.

In-sample (batches 1–7, 2,726 documents, reads already made; truth = listing except
`adjudication.json`; B's rule shape and the register key were chosen after seeing the two errors,
so this is tuned on n = 2): IN_SAMPLE.
- v7 → v8 accepted: batch 1 162 → 161, batch 2 165 → 162, batch 3 248 → 248, batch 4 409 → 404,
  batch 5 384 → 378, batch 6 396 → 394, batch 7 350 → 347. In all: 2,114 → 2,094; both errors
  dropped, 18 correct accepts lost (A: 4 correct and id 366; B: 14 correct and id 192). 0 wrong left.
- Keying registers without the "/" count (so "48/2025/QĐ-TTg" and "2336/QĐ-TTg" share one) put
  614 listing truths in conflicting pairs; with it, 53. Real registers are not strictly in order.
- **Coverage risk, stated before the run:** v8 on batch 7 is 69.4%, under the bar. v8 trades about
  one point of coverage for the two errors. If batch 8 is like batch 7, coverage can miss.

v8 is frozen as of the commit that adds this section: `run_scans.py`, `issuer_codes.txt`
(unchanged), `header_prompt.txt`, `vlm_ocr.py`, the model and the 1240 px scale. Only input paths
may change.

**Data.** Pages 111 onward of the listing on vanban.chinhphu.vn as of 2026-11-27, read with the
batch-7 lister (older than batch 7). Any document whose number is in the listings of batches 1–7
(downloaded or not) is skipped. First PDF at most 5 MB, in listing order, until 500 PDFs are
downloaded.

**Truth: the page, read blind, with no person involved.** As batch 7. All reads are by the agent
that built v8; it sees an image and nothing else: no engine read, no listing value.
- Every **v7** accept that disagrees with the listing (`--to-adjudicate7`; v8's accepts are a
  subset of v7's) is read from the image the accept came from (the full header, or `auth7.png`) and
  written to `adjudication.json`. If the image cannot be read with certainty, the listing stands.
- Spot check (`--spot8`): every v8 accept from the block that agrees with the listing, read from
  `auth7.png`, and 100 v8 accepts from page 1 that agree with it, drawn by
  `random.Random(20261130).sample`, read from the 30–65% band of the header. Into
  `spot_check.json`. A mismatch is looked at again, zoomed in, knowing only that there is a mismatch.
  A confirmed read goes into `adjudication.json` and counts as an error; a withdrawn read is
  reported as a reader error. Hidden errors among the unsampled accepts stay unseen.

1. **Primary.** v8, wrong against the page among accepted, with its 95% upper bound. GO if ≤ 3%;
   KILL v8 if > 5%; ITERATE in between.
2. **Coverage.** Accepted share ≥ 70%.
3. **Certificate.** On this batch alone, never pooled. Binomial test at α = 1%, δ = 0.1
   (n ≥ 230).
4. **Report only.** v7 on the same documents; v7 accepts dropped by A and by B, with how many were
   wrong against the page; scans versus PDFs; VBHN versus the rest; accepts from the block, with
   their errors; errors against the listing as published; reader errors in the spot check.

## Ninth batch (v9) (written 2026-11-27, before listing or downloading it)

v8 on batch 8: 313 of 500 accepted (62.6%, bar 70% missed), 0 wrong against the page, upper bound
1.0%, certificate p = 0.043, certified. Looked at after scoring, so in-sample: v8's rejections on
page 1 over batches 1–8 (3,226 documents) are mostly documents with no date on page 1 (486), and
among National Assembly documents all 111 laws and resolutions "…/QH15" have none: their date is in
the closing sentence "… thông qua ngày 25 tháng 6 năm 2025" on the last page. Of the 160
"NQ-UBTVQH" resolutions, 46 were lost because Vision and Qwen spelled the issuer part differently
("NQ-UBTVQH1S", "NO-UBTVQHIS" from Vision); finding 14 put this on the issuer-code check, which was
wrong: the two engines disagreed (`agree4`). Rule B dropped 5 correct accepts in batch 8 because
"48/2025/QĐ-UBND" and "53/2025/QĐ-UBND" from different provinces shared one register key.

v9 (`read_v9`, `accept9`, `merge9`, `register_drop9`) is v8 with three changes:
- **L.** If page 1 gives no date, Vision's read of the last page (`plast.png`) gives it: the last
  "thông qua ngày … tháng … năm …" sentence. Qwen reads `plast_small.png` (1240 px) with
  `passed_prompt.txt`, and must give the same date (day and month may be swapped, as `agree4`). The
  number comes from page 1 as before: exactly one candidate passing `checks_pass6` with that date
  (so its year must be the date's year), agreeing with Qwen's header read. The e-signature emblem on
  page 1 is checked with 0–45 days (`EMBLEM_DAYS_L`) instead of 0–14: on the 146 QH/UBTVQH
  documents of batches 1–8 that print an emblem, the listing date to the emblem is 0–45 days but
  for one (244). This window was set on batches 1–8.
- **T.** Vision's candidate and Qwen's number are compared on the part after the last "/" under
  OCR look-alikes (O Q → 0, I l | → 1, S → 5, Đ → D); everything before the last "/" must be
  identical. Where the two differ in a "-" segment, the segment is taken from the engine whose
  spelling is in `issuer_codes9.txt` (79 letter segments seen at least twice in the listings of
  batches 1–8; typos seen once, such as "UBTVVQH15" and "QD", are left out) when the other's is not.
  A Đ/D difference that the list does not settle keeps Vision's spelling, as `merge_d`. Anything
  else abstains.
- **B.** Rule B skips accepts whose part after the last "/" contains UBND or HĐND, or is a bare
  National Assembly code such as "QH15": laws (93–99/2025/QH15) and resolutions
  (205–207/2025/QH15) are numbered apart, and in-sample B dropped 7 correct rule-L accepts in
  batches 7–8 for that reason. "UBTVQH" tails stay in B. Set after seeing those 7: in-sample.
- Rule A and the authentication-block path are unchanged.

In-sample (batches 1–8, reads already made; truth = listing except `adjudication.json`; the rule-L
gains were never adjudicated, so their truth is the listing): IN_SAMPLE.
- On the 137 last pages of QH/UBTVQH documents with no date on page 1: Vision finds the sentence on
  98; its date equals the listing on 97 (the other: year 2023 for 2025). Qwen agrees with Vision on
  97; on none do both agree on a date the listing does not have.
- v8 → v9 accepted: batch 1 161 → 161, batch 2 162 → 165, batch 3 248 → 249, batch 4 397 → 418,
  batch 5 323 → 336, batch 6 322 → 326, batch 7 347 → 371, batch 8 313 → 358 (71.6%). In all:
  2,273 → 2,384; gains: L 76, T 19, the narrowed B 16; no v8 accept lost; 0 wrong against the page.
- The 98 sentences give 76 accepts. The rest: Vision's page-1 candidate is not Qwen's number,
  mostly a number cited in the preamble ("203/2025/QH15") (14); no candidate (5); rule A (2); the
  emblem, 244 days (1).
- **Coverage risk, stated before the run:** v9 is under 70% on batches 5 (67.2%) and 6 (65.2%). Its
  gains depend on how many laws and UBTVQH resolutions the batch holds. Batch 9 is older (pages
  146 onward, early 2025 and before); its mix is not known.

v9 is frozen as of the commit that adds this section: `run_scans.py`, `issuer_codes9.txt`,
`passed_prompt.txt`, `header_prompt.txt`, `vlm_ocr.py`, the model and the 1240 px scale. Only input
paths may change.

**Data.** Pages 146 onward of the listing on vanban.chinhphu.vn as of 2026-11-27, read with the
batch-8 lister. Any document whose number is in the listings of batches 1–8 (downloaded or not) is
skipped. First PDF at most 5 MB, in listing order, until 500 PDFs are downloaded. Qwen reads every
`head_small.png` (`header_prompt.txt`), every `auth7_small.png`, and the `plast_small.png` of every
document `--passed-paths` lists (page 1 has no date and Vision finds the sentence).

**Truth: the page, read blind, with no person involved.** As batch 8. All reads are by the agent
that built v9; it sees an image and nothing else: no engine read, no listing value.
- Every v9 or v8 accept that disagrees with the listing (`--to-adjudicate9`) is read from the
  image the accept came from (the full header; `auth7.png`; for rule L, the header for the number and
  `plast.png` for the date) and written to `adjudication.json`. If the image cannot be read with
  certainty, the listing stands.
- Spot check (`--spot9`): every v9 accept from the block or from the last page that agrees with the
  listing, and 100 v9 accepts from page 1 that agree with it, drawn by
  `random.Random(20261201).sample`. Read as batch 8; rule-L accepts are read from the header (number)
  and the last page (date). Into `spot_check.json`, with the negative control of batch 8 (the reads
  moved to the wrong ids must be flagged). A mismatch is looked at again, zoomed in, knowing only
  that there is a mismatch. A confirmed read goes into `adjudication.json` and counts as an error.

1. **Primary.** v9, wrong against the page among accepted, with its 95% upper bound. GO if ≤ 3%;
   KILL v9 if > 5%; ITERATE in between.
2. **Coverage.** Accepted share ≥ 70%.
3. **Certificate.** On this batch alone, never pooled. Binomial test at α = 1%, δ = 0.1
   (n ≥ 230).
4. **Report only.** v8 on the same documents; v9 gains over v8 and losses, with their errors;
   accepts by rule L and from the block, with their errors; rule B drops under v8 and v9; scans
   versus PDFs; VBHN, National Assembly documents, the rest; errors against the listing as
   published; reader errors in the spot check.

## Tenth batch (v10) (written 2026-11-28, before downloading it)

v9 on batch 9: 362 of 500 accepted (72.4%, bar met), 1 wrong against the page, upper bound 1.3%,
certificate p = 0.122, not certified. The error, and both errors of v7 on batch 7, are handwritten
page-1 numbers that Vision and Qwen misread the same way: "2615" → 2645 and "2491" → 249 (batch 7),
"02" → 62 (batch 9). v9's rule B drops the two of batch 7 (their dates break register order) but not
the one of batch 9 ("01/2025/TT-BTTTT" carries the same date).

v10 (`apply_g`, `third_reader.py`) is v9 with one change:
- **G.** A third reader from another model family: Gemma 4 E4B (`gemma4:e4b` in ollama, temperature
  0, thinking off, at most 32 tokens, the prompt in `third_reader.py`). It reads `num.png`, a crop of
  the "Số: …" line cut from the full-resolution header (`head.png`): the topmost Vision observation
  holding "Số" (else one shaped like a number), from 3% of the width left of it to 42% right of it,
  0.8 line heights above to 1.8 below (`vision_boxes.swift`, `numline_box`). Every v9 accept whose
  number comes from page 1 (`where` = "page1" or "passed") is kept only if the leading number of
  Gemma's read equals the accepted number's digits before the first "/" (`third_ok`: first run of
  digits before the first "/", spaces and hyphens inside it dropped, "†" "‡" "T" → 7, "H" → 4,
  "g" → 9, compared as integers). No crop, or no number in Gemma's read: v10 abstains. Accepts from
  the authentication block are kept as v9 (no error came from the block in batches 1–9). Rule B runs on
  v9's accepts first, unchanged; G only removes accepts.

In-sample (batches 1–9, 3,726 documents; reads already made; truth = listing except
`adjudication.json`): IN_SAMPLE. The crop rule was set on batch 1 (23 of 24 crops on a contact
sheet held the number line); the parsing and the digit folds were set after seeing Gemma's reads
of batches 1–9, so every number below is in-sample.
- On the three known errors, with the pipeline's own crops: "02" → Gemma gives no number (G
  abstains); "2491" → Gemma reads 2491 (G abstains); **"2615" → Gemma reads 2645, the same wrong
  value** (G keeps it; only rule B removes it). G alone would catch 2 of 3, B alone 2 of 3, both
  together 3 of 3.
- v9 → v10 accepted: batch 1 161 → 160, batch 2 165 → 164, batch 3 249 → 247, batch 4 418 → 414,
  batch 5 336 → 333, batch 6 326 → 321, batch 7 371 → 366, batch 8 358 → 353, batch 9 362 → 356
  (71.2%). In all 2,746 → 2,714 (32 removed); v9's one wrong accept (batch 9) is among them; 0 wrong
  remain. The correct accepts G removes: Gemma drops or adds a digit, reads 1 as 4, or misses the
  line (a wrong crop twice).
- **Coverage risk, stated before the run:** G costs 0.5–1.2 points per batch in-sample, and Gemma
  kept producing new spellings of handwritten digits up to the last batch read ("53f" for 537,
  "175Z" for 1752, 7 read as 4 in four UBTVQH numbers), so its cost out of sample may be higher. v9 met the
  bar on batch 9 by 2.4 points, so v10 can miss it on a batch with v9 near 70%. Batch 10 is older
  (listing dates September–December 2024); its mix is not known.

v10 is frozen as of the commit that adds this section: `run_scans.py`, `third_reader.py`,
`vision_boxes.swift`, `issuer_codes9.txt`, `passed_prompt.txt`, `header_prompt.txt`, `vlm_ocr.py`,
Qwen3.5-4B (MLX 4-bit) at 1240 px, and `gemma4:e4b` as served by the local ollama (model id
eb2177adf764). Only input paths may change.

**Data.** The batch-9 listing (vanban.chinhphu.vn pages 146–180 as of 2026-11-27, 1,362 documents
not in batches 1–8), entries after the last one downloaded for batch 9 (listing index > 575), in
listing order: first PDF at most 5 MB, until 500 PDFs are downloaded. Qwen reads every
`head_small.png`, every `auth7_small.png`, and the `plast_small.png` of every document
`--passed-paths` lists; Gemma reads the `num.png` of every document `--gemma-paths` lists (v9
page-1 or last-page accepts).

**Truth: the page, read blind, with no person involved.** As batch 9. All reads are by the agent
that built v10; it sees an image and nothing else: no engine read, no listing value.
- Every v9 accept that disagrees with the listing (`--to-adjudicate10`; v10's accepts are a subset
  of v9's) is read from the image the accept came from and written to `adjudication.json`. If the
  image cannot be read with certainty, the listing stands.
- Spot check (`--spot10`): every v10 accept from the block or from the last page that agrees with
  the listing, and 100 v10 accepts from page 1 that agree with it, drawn by
  `random.Random(20261202).sample`. Read and checked as batch 9, with the same negative control.

1. **Primary.** v10, wrong against the page among accepted, with its 95% upper bound. GO if ≤ 3%;
   KILL v10 if > 5%; ITERATE in between.
2. **Coverage.** Accepted share ≥ 70%.
3. **Certificate.** On this batch alone, never pooled. Binomial test at α = 1%, δ = 0.1
   (n ≥ 230).
4. **Report only.** v9 on the same documents; accepts removed by G, split by cause (no crop, no
   number read, another number read), with their errors; v9 errors G keeps; accepts by rule L and
   from the block, with their errors; scans versus PDFs; VBHN, National Assembly documents, the
   rest; errors against the listing as published; reader errors in the spot check.

## Eleventh batch (v11) (written 2026-11-28, before listing or downloading it)

v10 on batch 10: 324 of 500 accepted (64.8%, bar missed), 0 wrong against the page, upper bound
0.9%, certificate p = 0.039, certified. Of its 176 rejections, 90 have no page-1 date Vision can
parse, 26 a page-1 date Qwen reads otherwise, 25 no number candidate, 20 an e-signature more than
14 days after the date, 13 a number Qwen reads otherwise, 2 a veto by rule G.

v11 (`read_v11`, `accept11`) is v10 with five changes, each found in batch 10's rejections:
- **S.** "Số" read in capitals and followed by a colon ("SỐ: 1324/QĐ-TTg"), or with a comma-below S
  ("Șố"), starts a number too (`SO11_RE`). Capitals without a colon do not: "QUYẾT ĐỊNH SỐ 963/QĐ-TTg"
  in an issuer's name (batch 10, id 857) would be taken for the number.
- **Y.** The year segment is required for the types TT, NĐ, VBHN, TTLT and QHnn compared whole
  (`checks_pass11`); v6 compared prefixes, so the Prime Minister's letters ("884/TTg-CN") failed.
- **E.** The e-signature window is 45 days, not 14, when Vision reads the place-date line's day as
  two characters (`emblem_ok11`). In batches 1–10 the 14-day window caught 6 wrong dates; the 2 with
  a gap of 15–45 days are a two-digit day read as one ("21" → 2, "31" → 3), which E keeps at 14.
- **P.** Rule L also takes "thông qua tại phiên họp ngày …" (`passed_date11`), the closing sentence of
  the resolutions of the National Assembly Standing Committee (NQ-UBTVQH15), whose page 1 has no date.
  `--passed-paths` lists these last pages for Qwen with the unchanged `passed_prompt.txt`.
- **F.** When page 1's place-date line does not parse, it is read again with spaces dropped inside the
  day and month and "|" "/" "l" "I" "!" read as 1, "O" "o" as 0 (`read_date_f`: "ngày 0 5", "tháng1 1",
  "tháng |1", "ngày//"); the year must be four digits split only by spaces. This date is accepted only
  through `accept11`: Qwen's page-1 date must equal it, the window is 14 days. where = "fuzzy".
Rule B (`register_drop9`) and rule G (`apply_g`, Gemma on `num.png`) run on v11's accepts as in v10;
"fuzzy" accepts are page-1 accepts for G.

In-sample (batches 1–10, 4,226 documents; truth = listing except `adjudication.json`): IN_SAMPLE.
Every rule was written after reading batch 10's rejections, and S was narrowed after it cost one
accept on batch 10. Reads added for this check: Qwen on 25 last pages (rule P), Gemma on 206 crops
(new page-1 accepts), merged into each batch's `qwen_passed.jsonl` and `gemma_num.jsonl`. One new
accept disagreed with the listing (batch 10, id 774): the header reads "24/2024/NQ-HĐND", issuer
HĐND tỉnh Ninh Bình; the listing's "NQ-UBND" is wrong; added to batch 10's `adjudication.json`.

| batch | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | all |
|---|---|---|---|---|---|---|---|---|---|---|---|
| v10 accepted | 82.9% | 85.0% | 72.6% | 82.8% | 66.6% | 64.2% | 73.2% | 70.6% | 71.2% | 64.8% | 3,038 |
| v11 accepted | 86.5% | 87.6% | 80.6% | 85.2% | 70.0% | 66.2% | 78.4% | 72.6% | 76.4% | 76.6% | 3,237 |

- Wrong against the page: v10 0, v11 0. v10 accepts v11 rejects: 0.
- New accepts by rule alone (each added to v10 by itself): S 44, Y 27, E 63, P 25, F 38; together 199.
- **Coverage risk, stated before the run:** the in-sample gain is 11.8 points on batch 10, where the
  rules were found, and rests partly on one cluster there (22 Standing Committee resolutions passed
  at one session); the other nine batches gain 2.0–8.0 points. A batch with batch 6's mix would
  still miss the bar. Out of sample, coverage has swung 62.6% → 72.4% → 64.8% over batches 8–10.
- **Error risk:** E widens the guard that caught 6 wrong dates in-sample, and F reads a date that
  Vision could not parse; both still need Qwen's date to agree, and F keeps the 14-day window.

v11 is frozen as of the commit that adds this section: `run_scans.py`, `third_reader.py`,
`vision_boxes.swift`, `issuer_codes9.txt`, `passed_prompt.txt`, `header_prompt.txt`, `vlm_ocr.py`,
Qwen3.5-4B (MLX 4-bit) at 1240 px, and `gemma4:e4b` as served by the local ollama (model id
eb2177adf764). Only input paths may change.

**Data.** The batch-9 listing's entries after the last one downloaded for batch 10 (listing index
> 1139, 222 documents), then vanban.chinhphu.vn listing pages 181–215 fetched after this commit, in
listing order, without numbers already in batches 1–10: first PDF at most 5 MB, until 500 PDFs are
downloaded (`data/private/vbcp11`). Qwen reads every `head_small.png`, every `auth7_small.png` and
the `plast_small.png` of every document `--passed-paths` lists; Gemma reads the `num.png` of every
document `--gemma-paths11` lists (v9 or v11 page-1 accepts, before rule B).

**Truth: the page, read blind, with no person involved.** As batch 10. All reads are by the agent
that built v11; it sees an image and nothing else: no engine read, no listing value.
- Every v11 or v9 accept that disagrees with the listing (`--to-adjudicate11`) is read from the image
  the accept came from and written to `adjudication.json`. If the image cannot be read with
  certainty, the listing stands.
- Spot check (`--spot11`): every v11 accept from the block, the last page, or a damaged date line
  (where = "fuzzy") that agrees with the listing, and 100 v11 accepts from page 1 that agree with it,
  drawn by `random.Random(20261203).sample`. Read and checked as batch 10, with the same negative
  control (the reads rotated onto the wrong ids must all be flagged).

1. **Primary.** v11, wrong against the page among accepted, with its 95% upper bound. GO if ≤ 3%;
   KILL v11 if > 5%; ITERATE in between.
2. **Coverage.** Accepted share ≥ 70%, with its Wilson 95% interval.
3. **Certificate.** On this batch alone, never pooled. Binomial test at α = 1%, δ = 0.1
   (n ≥ 230).
4. **Report only.** v10 on the same documents; v11 accepts v10 rejected, and the reverse, with their
   errors; accepts by where (page1, fuzzy, auth, passed) with their errors; removals by rules B and
   G; scans versus PDFs; VBHN, National Assembly documents, Standing Committee resolutions, the
   rest; errors against the listing as published; reader errors in the spot check.

## Twelfth batch (v12) (written 2026-12-01, before downloading it)

v11 on batch 11: 399 of 500 accepted (79.8%, bar met), 1 wrong against the page, upper bound 1.2%,
certificate p = 0.091, certified with a margin of 11 accepts. The error (id 203): the page prints
"11/2024/TT-BGDĐT"; Vision and Qwen both read "BGDDT", so `merge9` had no second spelling to choose,
and rule G passed it because it compares the leading number only. Gemma read "BGDĐT".

v12 (`apply_h`, `third_reader.dstroke_ok`, `lexicon_d_ok`) is v11 with one rule, H, that only removes
accepts, run after rules B and G:
- **H1.** A page-1 accept (where ≠ "auth") is dropped when Gemma's read of `num.png`, after the first
  "/", equals the accept's once Đ is folded to D, and has Đ where the accept has D.
- **H2.** Any accept is dropped when one of its segments (split at "/" and "-") is not in
  `issuer_codes9.txt` but becomes a code there when one D is written Đ ("BGDDT" → "BGDĐT").
And one input check (`gemma_missing`): `run_scans.py` stops before rule G when a page-1 accept with a
crop has no Gemma read, instead of letting G turn the gap into a veto (batch 11's first scoring).

In-sample (batches 1–11, 4,726 documents; truth = listing except `adjudication.json`). H was written
after seeing id 203, so catching it is by construction and is not evidence; the cost is the evidence.
Every batch was rescored on 2026-11-30 with the inputs on disk:

| batch | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | all |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| v11 accepted | 86.5% | 87.6% | 80.3% | 81.4% | 68.4% | 65.8% | 74.0% | 67.8% | 76.4% | 76.6% | 79.8% | 3,560 |
| v12 accepted | 86.5% | 87.6% | 80.3% | 81.4% | 68.4% | 65.8% | 74.0% | 67.8% | 76.4% | 76.6% | 79.6% | 3,559 |

- Wrong against the page: v11 1, v12 0. Removed by H: 1 (id 203, wrong); H1 alone and H2 alone each
  remove it and nothing else. Correct accepts lost: 0 of 3,559.
- Gemma's tail against the accept's, accepts not from the block: equal 3,297; Gemma drops a stroke the accept has
  19 (all correct accepts, H1 keeps them); Gemma adds a stroke 1 (id 203); other differences 186 (H1
  cannot align them and keeps them); no tail 4.
- **The v11 in-sample table above does not reproduce v11's own pre-registration for batches 3–8**
  (80.6 / 85.2 / 70.0 / 66.2 / 78.4 / 72.6% there; 76 accepts fewer here). The script that produced it
  read the last-page and block reads of batches 1–8 from a session scratchpad that has since been
  cleared; PREREG v11 said they were merged into each batch's `qwen_passed.jsonl`, which is true only
  for batches 9–10. Batches 2–6 have no `qwen_auth7.jsonl` either. H2 applies to block accepts, so its
  cost on those 76 is unmeasured. Batch 11 (out of sample) has every input and is unaffected.
- **Coverage risk, stated before the run:** H costs nothing in-sample, so v12's coverage is v11's.
  Out of sample, coverage has gone 62.6% → 72.4% → 64.8% → 79.8% over batches 8–11; this batch comes
  from older listing entries (2023-12 to 2024-07), whose mix is unknown. Seen in batch 11's rejections,
  post hoc: all 22 rejected VBHN have no page-1 date; 13 are scans, where v12 does not look for the
  block, and 7 PDFs title the block "XÁC NHẬN VĂN BẢN HỢP NHẤT" or "XÁC THỰC HỢP NHẤT VĂN BẢN", which
  `AUTH7_RE` does not match (8 such documents in batches 1–11, 6 of them one Bộ GTVT cluster). Neither
  is changed in v12.
- **Error risk:** H removes the one shared misread seen in batch 11 and no other kind. A misread both
  engines and Gemma share (batch 7's "2645") still passes; one such error needs ≥ 388 accepts.

v12 is frozen as of the commit that adds this section: `run_scans.py`, `third_reader.py`,
`vision_boxes.swift`, `issuer_codes9.txt`, `passed_prompt.txt`, `header_prompt.txt`, `vlm_ocr.py`,
Qwen3.5-4B (MLX 4-bit) at 1240 px, and `gemma4:e4b` as served by the local ollama (model id
eb2177adf764). Only input paths may change.

**Data.** Batch 11's listing (`data/private/vbcp11/docs.json`, fetched for batch 11) from index 537
on, in listing order: the 704 entries `dl_list.tsv` kept (first PDF at most 5 MB, numbers not in
batches 1–10), without numbers already in batch 11, until 500 PDFs are downloaded
(`data/private/vbcp12`). Qwen reads every `head_small.png`, every `auth7_small.png` and the
`plast_small.png` of every document `--passed-paths` lists; Gemma reads the `num.png` of every
document `--gemma-paths11` lists. `run_scans.py` refuses to score if a Gemma read is missing.

**Truth: the page, read blind, with no person involved.** As batch 11. All reads are by the agent
that built v12; it sees an image and nothing else.
- Every v11 or v9 accept that disagrees with the listing (`--to-adjudicate11`; v12's accepts are a
  subset of v11's) is read from the image the accept came from and written to `adjudication.json`.
  If the image cannot be read with certainty, the listing stands.
- Spot check (`--spot12`): every v12 accept from the block, the last page or a damaged date line that
  agrees with the listing, and 100 v12 accepts from page 1 that agree with it, drawn by
  `random.Random(20261204).sample`; read and checked as batch 11, with the same negative control.

**Bars (unchanged).** Primary: v12. GO if the Clopper-Pearson 95% upper bound on wrong accepts is
≤ 3%, KILL if > 5%. Certificate at α = 1%, δ = 0.1, with at least 230 accepts. Coverage bar 70%, with
its Wilson interval. v11 is reported alongside (`--confirm12`). Batches are never pooled.

## Thirteenth batch (v13) (written 2026-12-01, before listing or downloading it)

v12 on batch 12: 387 of 500 accepted (77.4%, bar met), 1 wrong against the page, upper bound 1.2%,
certificate p = 0.100, **not certified, one accept short** (one error needs ≥ 388). Rule H fired 0
times; v12 = v11 on every document. The error (id 1042) is the risk PREREG v12 named: a handwritten
"337/QĐ-BTC" read as 357 by Vision, Qwen and Gemma alike. Page 2 writes the number again: "(Kèm theo
Quyết định số 337/QĐ-BTC ngày 27 tháng 02 năm 2024 của Bộ Tài chính)".

v13 (`mentions13`, `apply_r`, `fulltext_missing`) is v12 with one rule, R, that only removes accepts,
run after rule H:
- **R.** An accept is dropped when the full text of pages 2 to last has a mention "số N/<tail> ngày d
  tháng m năm y" whose tail (Đ folded to D, letters, digits and "/" only) and date equal the accept's,
  and no such mention has the accept's leading number. The date must follow the number; a mention
  with no number ("số /QĐ-BTP") or no date is ignored. The "/" may be missing when the tail starts with
  a letter.
- **Full text.** Each page's PDF text layer when it reads as Vietnamese, else Apple Vision at 200 dpi
  (`audits/pii_fulltext/fulltext.swift`, as used for the full-text screen of batches 1–8), in
  `<VBCP_DIR>/fulltext.jsonl`. `run_scans.py --fulltext-paths13` lists every multi-page v12 accept;
  `--confirm13` and `--spot13` stop if one of them has no full text (`fulltext_missing`).

**R was fitted twice to the error it targets, and says so.** The first version required "kèm theo"
before the number and a "/" after it. Vision read 1042's appendix line as "ơ:Ouyết định số 337QĐ-BTC
ngày 27 tháng 02 năm 2024", losing "(Kèm theo" at the margin and the slash, so that version **kept
1042**: it missed the one error it was written for. R as frozen drops "kèm theo", makes the slash
optional and requires the date instead. Catching 1042 is by construction, twice over. A date arm (same
number and tail, another date) was tried and left out: on batches 1–8 it removed 4 correct accepts and
no wrong read of any version.

In-sample (batches 1–8 and 12, 3,726 documents; truth = listing except `adjudication.json`), from
each batch's `scan_rows.json` and `fulltext.jsonl` by `audits/real_scans/insample13.py`, which is in
the repository so that this table can be rebuilt (PREREG v11's could not):

| batch | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 12 | all |
|---|---|---|---|---|---|---|---|---|---|---|
| v12 accepted | 86.5% | 87.6% | 80.3% | 81.4% | 68.4% | 65.8% | 74.0% | 67.8% | 77.4% | 2,783 |
| v13 accepted | 86.5% | 87.0% | 80.0% | 81.0% | 68.4% | 65.8% | 74.0% | 67.4% | 77.2% | 2,776 |
| accepts R can check (a dated mention with their tail and date) | 13% | 8% | 4% | 10% | 21% | 19% | 14% | 16% | 16% | 387 (13.9%) |

- Wrong against the page: v12 1 (id 1042), v13 0. Removed by R: 7, of which 1 wrong (1042) and **6
  correct** (0.2% of 2,783): 3 where Vision dropped or changed a digit of the mention ("84" for 2843,
  "171" for 1471, "32" for 321), 1 where the mention reads 1741 for the accepted 1743, and 2 where the
  mention is a **sibling issued the same day** by the same issuer (33/2026/TT-BCT beside 37; 158/2025/
  NĐ-CP beside 159). Siblings cost coverage, never an error.
- Wrong reads of earlier versions (v4–v11) with full text: 6; R removes 2. One is 1042. The other is
  **batch 7's "2491" read as 249 by both engines** (page 2: "Kèm theo Quyết định số 2491 /QĐ-TTg ngày 14
  tháng 11 năm 2025"), which R was not written for; it is still in-sample. The other four (2023, 1279,
  2673, 2645) have no dated mention to compare with.
- **Not measured: batches 9–11.** Their full text (Vision, about 7 hours) was still running when this
  section was frozen. It will be reported with batch 13's results as an in-sample addendum; R will not
  change because of it.
- **Error risk, stated before the run:** R checks only the **13.9% of accepts** whose later pages
  repeat their number and date (Prime Minister's documents 130 of 756, 17%; the rest 257 of 2,027,
  13%; 499 accepts are single-page). A misread all three readers share on any other document still
  passes, and one such error needs ≥ 388 accepts. R also trusts Vision's read of the mention: a mention misread into the
  accept's own wrong number would hide the error.
- **Coverage risk:** R costs 0.2 points in-sample. Batch 12 under v13 would have been 386 accepts, 0
  wrong, certified; with one error a batch needs ≥ 388, so R's cost makes that harder by about one
  accept. VBHN scans still have no block search, and `AUTH7_RE` still misses "XÁC NHẬN VĂN BẢN HỢP NHẤT"
  and "XÁC THỰC HỢP NHẤT VĂN BẢN" (8 documents in batches 1–11); neither is changed in v13.

v13 is frozen as of the commit that adds this section: `run_scans.py`, `third_reader.py`,
`vision_boxes.swift`, `issuer_codes9.txt`, `passed_prompt.txt`, `header_prompt.txt`, `vlm_ocr.py`,
`audits/pii_fulltext/fulltext.swift`, Qwen3.5-4B (MLX 4-bit) at 1240 px, and `gemma4:e4b` as served by
the local ollama (model id eb2177adf764). Only input paths may change.

**Data.** Batch 12's eligible list (`data/private/vbcp12/dl_list.tsv`) after the last entry
downloaded for batch 12 (listing index > 1084, 204 entries), then vanban.chinhphu.vn listing pages
216 onward, fetched after this commit, in listing order, without numbers already in batches 1–12:
first PDF at most 5 MB, until 500 PDFs are downloaded (`data/private/vbcp13`). Qwen reads every
`head_small.png`, every `auth7_small.png` and the `plast_small.png` of every document `--passed-paths`
lists; Gemma reads the `num.png` of every document `--gemma-paths11` lists; `fulltext.swift` reads
every document `--fulltext-paths13` lists. `run_scans.py` refuses to score if a Gemma read or a full
text is missing. The listing fetcher used for batches 11 and 12 is not in the repository; the one
written for batch 13 will be.

**Truth: the page, read blind, with no person involved.** As batch 12. All reads are by the agent
that built v13; it sees an image and nothing else.
- Every v11 or v9 accept that disagrees with the listing (`--to-adjudicate11`; v13's accepts are a
  subset of v12's, and v12's of v11's) is read from the image the accept came from and written to
  `adjudication.json`. If the image cannot be read with certainty, the listing stands.
- Spot check (`--spot13`): every v13 accept from the block, the last page or a damaged date line that
  agrees with the listing, and 100 v13 accepts from page 1 that agree with it, drawn by
  `random.Random(20261205).sample`; read and checked as batch 12, with the same negative control.
  Every handwritten number or day in the sample is re-read zoomed before it is compared (batch 12
  skipped this when the plain reads agreed).

**Bars (unchanged).** Primary: v13. GO if the Clopper-Pearson 95% upper bound on wrong accepts is
≤ 3%, KILL if > 5%. Certificate at α = 1%, δ = 0.1, with at least 230 accepts. Coverage bar 70%, with
its Wilson interval. v12 and v11 are reported alongside (`--confirm13`). Batches are never pooled.

## Second reader of the truth (written 2026-12-01, after scoring batch 13, before drawing the sample)

Every "wrong against the page" in batches 4–13 rests on reads by one reader, the agent that built the
version being scored: the adjudications (`adjudication.json`, 20 entries in batches 4–13) and the
blind spot checks (`spot_check.json`, 1,267 reads). No person is available to read again. This section
adds a second reader that shares none of that agent's context, and a check that reads no image.

**File names (in-sample, seen before this section was written).** The first PDF's file name on
datafiles.chinhphu.vn usually starts with the document's leading number ("337-btc.signed.pdf"); it
is typed by the publisher, apart from the listing and from any reader. Over the primary accepts of
batches 4–13 (v4 on batch 4, …, v13 on batch 13), `filename_check.py` compares the leading number of
the accept with the first digit run of the file name. These counts were looked at before this
section was written, so they are descriptive: of the 6 wrong accepts in batches 4–13, the file name
differs on the 4 whose leading digits are wrong (batch 7: 2645 vs "2615-ttg", 249 vs "2491-ttg";
batch 9: 62 vs "02-btttt"; batch 12: 357 vs "337-btc") and cannot see the other 2 ("QD" for "QĐ",
"BGDDT" for "BGDĐT"). It differs on 9 accepts scored right: 3 file names that start with a year or
fuse number and year ("2026-123-…", "1972026-ndcp"), and 6 others (batch 7 id 171, batch 10 id
1005, batch 11 ids 223, 369 and 473, batch 12 id 911). A first count, with a regex that needed a
separator after the digits, missed 473; the counts here are `filename_check.py`'s. Nothing is changed in any version because of this.

**Items (fixed before the sample is drawn).**
- A. Every adjudication entry of batches 2–13 (23; batches 2 and 3 were read "dev, not blind").
- B. Every wrong primary accept of batches 4–13 not already in A (batch 11 id 203, batch 12 id 1042).
- C. Every primary accept of batches 4–13 whose file-name number differs and that is scored right (9).
- D. From each of batches 4–13, 15 ids of `spot_check.json` not in A–C, drawn by
  `random.Random(20261206).sample` over the sorted ids: 150 reads of the agent that a second reader
  repeats.

**Images.** As the first reader had them: the header band of page 1 (`head.png`, rows 15–65%) at its
native resolution; for a block accept or an adjudication made from the block, `auth7.png` (batch 6:
`auth.png`) as well; for a last-page accept, `plast.png` as well. Each item is saved under an opaque
name (S001, S002, … in a shuffled order) in a folder holding nothing else.

**Second reader.** A Claude subagent started fresh (Sonnet, not the model that built v4–v13), given
the folder and a fixed instruction: write each document's own number ("Số: …") and issue date as
printed, "?" for a character it cannot read, nothing else. It is told not to open any other file;
it is not given the listing, the file names, the batch, the engines' reads or the first reader's
reads. **It is the same model family as the first reader, so it is independent in context, not in
kind**; this section does not claim a person's read.

**Comparison.** Number: NFC, spaces removed, Đ/Ð as `canon`, leading zeros significant (four
adjudications turn on them). Date: day, month, year as integers. Each item is compared with the
truth used in scoring (the adjudication if any, else the listing) and, for A, B and D, with the first
reader's read. A "?" counts as a disagreement. Negative control: the second reader's reads moved to
the next item must disagree with nearly all items.

**Resolution.** Every item where the second reader disagrees with the scoring truth goes to a third
read: a new fresh subagent (Opus) given only that item's images, enlarged 3×, with the same
instruction. Two of the three reads (first reader, second, third) decide the page. Where they
contradict the scoring truth, the batch is rescored with the corrected truth and both the original
and the corrected verdicts are reported; no version, rule or bar changes.

**Outcomes.** (1) The number of scoring-truth corrections, by batch, and any change of verdict.
(2) Agreement of the second reader with the first on A, B and D, and with the scoring truth on D,
with Wilson 95% intervals. (3) No bound is claimed for errors both readers miss: two readers of one family may share a
misread, as Vision, Qwen and Gemma shared 357.

### Second reader: the third read, redone (written 2026-12-02, after the first third read, before the second)

The first third read (2026-12-01) does not count. Its prompt gave "3?/2024/QĐ-UBND" as an example,
which is the second reader's read of batch 10 id 1060; its wording was not the second reader's; and
one Opus subagent read all three items. Its reads were 357/QĐ-BTC 27/02/2024 (batch 12 id 1042),
290/2026/NĐ-CP 21/07/2026 (batch 4 id 353) and 37/2024/QĐ-UBND 30/10/2024 (batch 10 id 1060).

The redo: three fresh Opus subagents, one item each, each given a folder holding only that item's
images (the same 12 tiles, 3×, under new opaque names) and the second reader's instruction word for
word, except the sentences that name the folder, the items, the image layout and the output file.
The second reader also had no shell; a reader that opens anything but its own tiles and its output
file is thrown out. One run only: whatever the three reads say is final, and the first run is never
used in a vote.

Fixed now, with the first run's reads known. The first reader's vote is its recorded read: 37 (id
1060), Latin "NĐ-CP" (id 353); on id 1042 it recorded the page-1 digit as uncertain and ruled 337
from page 2, so its vote counts as 337. If two of three say 357 on id 1042, the truth under the rule
becomes 357 and batch 12 is rescored; both verdicts are reported side by side, neither as the only
claim, with the note that the second and third readers saw page 1 only. If the third read has a "?"
in the disputed digit, no two reads agree and 337 stands. A glyph-only correction (id 353) is counted
as a truth correction even if no verdict moves.

## Fourteenth batch (v13 again) (written 2026-12-02, before downloading it)

v13 on batch 13: 359 of 500 accepted (71.8%), 0 wrong, upper bound 0.8%, certified (p = 0.027). Rule R
met no error there. This batch repeats v13 on new documents; **there is no v14**. A veto on the PDF
file name was planned and dropped before it was written: the file name's first number equals the
listing's on 4,855 of 4,869 documents of batches 4–13 (99.7%), and the listing is the truth used in
scoring, so the veto would use the answer key.

**System.** v13 as frozen in commit 594af42: `run_scans.py`, `third_reader.py`, prompts, models and
settings listed there, byte for byte. `run_scans.py` has not changed since that commit and will not
before scoring. `--confirm13` and `--spot13` are used as they are, so the report's heading says
"Thirteenth batch" and the spot check uses seed 20261205 again.

**Data.** Batch 13's eligible list after the last entry downloaded for it (index > 1662): 696
entries, none with a number scored in batches 1–13 (`build_dl14.py`), listing dates 31/10/2023 back
to 28/03/2023, in listing order, until 500 PDFs are downloaded (`data/private/vbcp14`). No PDF of it
has been opened. Listing metadata was seen: dates, sizes, and the counts by type of the first 560
entries (141 TT, 123 QĐ, 86 VPCP, 49 CĐ, 38 NĐ, 29 TB, 28 NQ, 25 VBHN, 19 TTg, 10 QH15, …). The
pipeline is batch 13's (Qwen, Gemma, full text, in that order).

**Truth, first reader.** As batch 13: the listing, except `adjudication.json` and hidden errors found
in the spot check, read blind by the agent that built v13; if the image cannot be read with certainty
the listing stands. Handwritten numbers and days in the sample are re-read zoomed before comparison.

**Second reader (new, fixed now).** Each v13 accept that (a) disagrees with the listing, or (b) has a
file name whose first digit run differs from its leading number, goes to a fresh Opus subagent, one
document each, with the prompt of `second_reader_prompt.txt` word for word. It gets the page-1 header
(`head.png` rows 15–65%), the block or last-page image if the accept came from there, and the top half
of every later page that holds a dated mention of the number with the accept's tail and date
(`mentions13`), as tiles enlarged 3×. It is not given the listing, the file name, the engines' reads
or the first reader's read. Its tool log is checked; a reader that opens another file is thrown out
and replaced, and that is reported. Where it disagrees with the truth, a second fresh Opus subagent
reads the same images and two of three reads decide. One run; nothing is re-run because of its result.

**When reads or mentions disagree (batch 12's gap).** The batch gets two verdicts only if a page is
left in doubt: (i) two of three reads contradict the truth, or (ii) the document writes its own
number twice with different leading numbers (the second reader's "other" field). **The primary verdict
is then the one with more wrong accepts**; the other is reported beside it. A change of truth that
removes an error can therefore never make the primary verdict better.

**Bars (unchanged).** Primary: v13. GO if the Clopper-Pearson 95% upper bound on wrong accepts is
≤ 3%, KILL if > 5%. Certificate at α = 1%, δ = 0.1, with at least 230 accepts. Coverage bar 70%, with
its Wilson interval. v12 and v11 alongside. Batches are never pooled.

**What counts as a repeat.** "v13 repeats" only if this batch is GO, certified and meets the coverage
bar. Any miss is reported as a failure to repeat, whatever batch 13 showed.

**Risks, stated before the run.**
- Coverage: batch 13's interval (67.7–75.6%) reaches below the bar, and these documents are older.
- Certificate: with 0 errors 230 accepts are enough; with one error it needs ≥ 388 (77.6%), more
  than batch 13 gave. One error means not certified unless coverage jumps.
- R will probably stay untested: batches 4–13 held 4 accepts with a wrong leading number in 3,572,
  so about 0.4 is expected here, and R could check 19.7% of accepts on batch 13. A batch
  with no error for R to catch says nothing about R; R's removals are reported, right and wrong.
- All readers of the truth are Claude. No bound is claimed for errors they share.
- The second reader's items are chosen by disagreement, so it cannot find errors hidden in accepts
  that agree with the listing; the spot check is the only check on those.
