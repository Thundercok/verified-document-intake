# Step 6: real scans with real seals

The stamp results in `../ocr_pilot` used a drawn stamp on single text lines. This step reads
real government documents, with real seals, signatures and the fields a clerk files them by:
the document number and the issue date. Thresholds were written down first: [PREREG.md](PREREG.md).
Numbers: [RESULTS.md](RESULTS.md).

## Data

The first PDF of each of the 250 most recent documents on vanban.chinhphu.vn (listing fetched on
2026-11-25), if at most 5 MB: 193 files, 257 MB, downloaded at one request per second. These are
public documents. The PDFs, page images and OCR text stay under `data/private/vbcp/`
(gitignored); this folder holds code and aggregates only. The listing's number and date are the
ground truth.

## Findings

1. **The number and date are not printed, even on printed documents.** They are filled in when
   the document is issued, after it is signed. On the 72 scans they are written by hand into a
   typed template ("Số: 2303 /QĐ-TTg", "ngày 21 tháng 11"). On the 121 PDFs that have a text
   layer, they are laid over the page; the text layer reads "Số:          /2026/TT-BYT ... ngày
   tháng    năm 2026" for 62% of them. Reading the text layer is safe (0 wrong values where it has
   any) but does not give the two fields. So the narrowed scope still needs OCR of handwritten
   digits, in exactly the fields that index a document.
2. **Vision reads them well, but not well enough for the bar.** Number 94.8%, date 93.8% exact,
   both 89.1% (scans 84.7%, text-layer PDFs 91.7%). The bar set before the run was 95% for each,
   so PREREG §1 gives **ITERATE**. Tesseract `vie` on the same header crops gets both right on 38%.
3. **Red dropout removes real seals cleanly and changes nothing that was scored.** 141 of 193
   last pages carry a seal. Dropout erases them, the mauve seals of the Government Office
   included, leaving a faint ghost. A signer title is read in 113 of 141 seal crops with and
   without dropout, and page-1 accuracy does not move. PREREG §2 gives **GO for dropout**, but the
   test was weak: on these pages the title sits above the seal. The seal covers the signature and
   sometimes the signer's name, which the listing does not give, so that was not scored. Some of
   the 28 misses are the crop cutting the title, not the OCR.
4. **The deterministic checks catch few of the parser's mistakes and none of the engine's.** With
   the pre-registered parser, 179 documents pass the checks and 7 of them are wrong (3.9%, upper
   bound 7.2%). Most of these are the parser: it took a date quoted in the title when the header
   date was unreadable. A stricter parser written after seeing this (RESULTS §4, post hoc) leaves 1
   wrong among 168 accepted (upper bound 2.8%). That one is the engine: a handwritten "2223" read
   as "2023", a valid number with a valid date, which no format check can catch. Only a second
   source would: the issuing office's register, or a second read.
5. **193 documents cannot certify 1%.** A zero-error certificate at α = 1% needs about 230
   accepted units. These numbers are estimates, not guarantees.
6. **The stricter parser did not replicate (confirmation batch, [RESULTS_confirm.md](RESULTS_confirm.md)).**
   v2 was frozen and run on 193 documents not seen before (listing positions 251–500, 30/09 to
   24/10/2026), with bars written first (PREREG.md). It accepts 168 and 4 are wrong: upper bound
   5.4%, above the 5% kill bar, so **KILL v2**. The 1-in-168 of the first batch was optimistic.
   v1 does worse on the same documents (13 wrong of 178, upper bound 11.4%), so the
   pre-registered fallback "back to v1" makes no sense. That was a flaw in how the bar was worded,
   not a reason to move it. The conclusion is that no parser plus format checks meets the bar.
   Of the 4 errors, two are Vision reading the slash as "1" ("7/2026" → "712026"), which hides
   the year from the year check. One is a handwritten "1918" read as "4948". One is an "&" the
   parser does not accept. Vision's exact match also drops on this batch: number 89.1%, date
   92.7%, both 85.5% (ITERATE again). Dropout now costs 1.6 points on page 1, which falls between
   the GO and KILL bars.

7. **v3 meets its bar on a third batch, and its only errors are in the ground truth
   ([RESULTS_v3.md](RESULTS_v3.md)).** v3 adds a rule ("TT, NĐ, VBHN, TTLT and QH numbers carry a
   /YYYY/ segment", which catches a slash read as "1") and a second read: Qwen3.5-4B reads the same
   header and the document is accepted only if both engines give the same number and date. It was
   frozen and pre-registered (PREREG.md) before 340 unseen documents were listed (positions
   501–1000, 27/08 to 30/09/2026). It accepts 264 (77.6%, bar 70%) and 3 are wrong against the
   listing: upper bound 2.9%, under the 3% bar, so **GO**, by a margin of 0.1 points. Three errors
   in 264 is not a 1% certificate (p = 0.73).
   Looked at **after** scoring, none of the three is a misread. In one, the first PDF is a
   correction letter, not the document listed, and both engines read the letter correctly. In
   one, the page says "ngày 18 tháng 9" and the listing 21/09. In one, the listing's number
   holds a Cyrillic "Т". Scored against the page, v3 would have 0 wrong in 264, which would pass
   the certificate test (p = 0.07). That count is post hoc and is **not** a certificate. What it
   does show is that the publication listing is not an exact side A either: 3 of the 264
   accepted entries (1.1%) disagree with the page they point to.
   The rules alone accept 296 with 5 wrong (upper bound 3.5%); Qwen's disagreement costs 30
   documents that Vision read correctly. Vision's exact match is 92.1% for the number and 92.6%
   for the date (ITERATE for the third time). v2, report only, has 7 wrong of 300 (upper bound
   4.3%). Dropout costs 1.4 points on page 1, between the bars again.

8. **v4, written on all 726 documents (in-sample, not a test).** Of the 169 documents v3
   rejected, 66 were Qwen dropping the stroke of "Đ" ("NĐ" → "ND"), swapping day and month, or
   misreading a digit; 64 were Vision losing the slash ("47 |2026", "472 NQ", "22321QĐ").
   v4 reads every number Vision's text could stand for and accepts only if exactly one passes
   the checks and equals Qwen's read, with "Đ"/"D" and a day-month swap tolerated in Qwen's.
   Two engine errors it then let in were fixed before freezing: a handwritten "142" read as "1H2"
   by both (now rejected, a symbol may not be followed by "/"), and "ngày21tháng" read as day 2 by
   both. For that one the page prints a second date, the e-signature time ("Thời gian ký:
   22.09.2026"); v4 abstains when the issue date is not 0–14 days before it (the gap is 0–14
   days for 90% of the 469 dev pages that print it). In-sample, v4 accepts 574 of 726 (79.1%; v3
   560) and is wrong on 0 against the page. Its 3 disagreements with the listing are listing
   faults, checked on the page image (not blind: the engines' reads had been seen). Re-reading
   rejections with Qwen at full resolution recovers 23 more but lets in "2223" read as "2023" by
   both engines, so it is report-only. Batch 3 alone would pass the certificate test (247
   accepted, 0 wrong, p = 0.08), but v4 was written on batch 3: **this is not a certificate.**
   The cost of the emblem rule falls on consolidated texts, which are published weeks after
   issue: on batch 3, v4 accepts 72.6%, close to the 70% bar.

9. **v4 passes on a fourth batch, and the certificate test passes by a small margin
   ([RESULTS_v4.md](RESULTS_v4.md)).** v4 was frozen and pre-registered (PREREG.md) before 500
   unseen documents were listed (positions 1001 onward, 16/06 to 27/08/2026). Truth was the page:
   the two accepted documents that disagreed with the listing were read from the header image alone,
   without the engines' reads or the listing's values. v4 accepts 395 of 500 (79.0%, bar 70%), and
   1 is wrong against the page: upper bound 1.2%, so **GO**. The certificate test passes (p = 0.094
   against δ = 0.1). One error needs at least 388 accepted documents, and 395 were accepted. As
   pre-registered, the claim is this: on central government documents published on this site in this period,
   v4's accepted number-and-date pairs are wrong at most 1% of the time, with 90% confidence.
   The one error is not a misread digit. Vision read "1279/QD-TTg" and Qwen read "1279/QĐ-TTg". v4
   tolerates "Đ"/"D" in Qwen's read, so the two agreed, and v4 output Vision's spelling without the
   stroke. A search for "QĐ" would miss the record. Taking the "Đ" from either engine fixes this,
   but the fix was written after scoring, so it needs another batch.
   Coverage splits by source: 72.4% on the 323 scans (the one error is a scan) and 91.0% on the 177
   PDFs with a text layer. The full-resolution re-read (report only) brings coverage to 409, with no new
   error. One of the documents it adds has a listing fault: the listing says 21/08 and the page says
   11/08. Vision's exact match is 91.8% for the number and 90.0% for the date (ITERATE for the
   fourth time), and the format checks alone let 15 of 423 wrong reads through (upper bound 5.4%).
   Dropout costs nothing on this batch (+0.4 points).
   **Limits of this result.** The reader who adjudicated is the same agent that built v4. That
   reader saw no reads or listing values, but it is not an independent person. The certificate holds
   for this site and period only, not for commune paperwork or phone photos.

10. **Blind spot check: 0 hidden errors in 100 (pre-registered, PREREG.md).** Batch-4 truth was the
    listing wherever v4 agreed with it, so a listing fault that both engines reproduce would go
    unseen. 100 of the 394 such documents (61 scans) were drawn with a fixed seed and read blind
    from a band of the header image. 100 of 100 match the listing and v4, with no field marked
    unreadable and no mismatch for the reader to withdraw. So the certificate stands. This check
    could only have falsified it: 0 of 100 still allows hidden errors in up to 3.0% of agreeing
    documents (one-sided 95%). The reader is the same agent as before.
    Seen after scoring: two of the 100 listing entries spell "NĐ-CP" with a Cyrillic "Р". Across all
    four listings, 15 of 1,792 entries (0.8%) contain a Cyrillic letter. A plain string match against the listing
    would count those as errors, and the scoring handles them by mapping the letters to Latin. In
    all 100, v4's output matches the page exactly, including "Đ".

11. **v5 on a fifth batch: risk passes, coverage misses (pre-registered, PREREG.md).** 500 documents
    not seen before (04–06/2026). No person took part: every read was done blind by the agent that
    built v5. v5 accepts 328 (**65.6%, below the 70% bar**), 0 wrong against the page, upper bound
    0.9% → **GO** on risk. The certificate passes on this batch alone (p = 0.037, n = 328 ≥ 230).
    The blind spot check read 100 random agreeing accepts from the page: 0 hidden errors, no field
    unreadable. Three negative controls (a changed digit, a changed day, rows shifted by one)
    were each flagged 100 of 100 by the comparison, so a match is not an artefact of the script.
    Up to 3.0% of the 227 unsampled agreeing accepts could still hide an error.
    **The Đ fix was not exercised.** v5 and v4 give the same output on all 500 documents: Vision
    kept the stroke in all 187 accepted numbers that contain "Đ", so `merge_d` never fired. This
    batch is evidence that v4/v5 holds, not evidence that the Đ rule works.
    **Why coverage fell (seen after scoring, not a test).** 81 of the 500 are consolidated texts
    (VBHN) whose page 1 has no "Số:" line and no place-date line. v5 abstains on all 81, which is
    the right behaviour, but the bar counts them. In batch 4, 34 of 52 consolidated texts were
    accepted, so this batch has a different consolidated template. Without them, coverage is
    78.3% (328 / 419). This number was computed after the result and does not rescue the bar.
    Scans: 73.9% accepted (batch 4: 72.4%). PDFs with a text layer: 45.1% (batch 4: 91.0%), which
    is the same consolidated-text effect, since 70 of the 81 are PDFs.
    **The listing.** The one adjudicated document is a listing fault: the listing writes "QD-UBND",
    and the page and v5 write "QĐ-UBND". This is the mirror image of v4's batch-4 error.
    Vision alone, all 500: number 77.0%, date 77.8% exact (scans 87.9% and 89.0%); the format
    checks let 78 of 439 wrong reads through (upper bound 21.0%), mostly consolidated texts where a
    date quoted in the title is taken as the header date. Dropout costs 0.4 points.
    **Scope.** 494 of the 500 are central government documents. 6 are provincial decisions
    (UBND), all 6 accepted, all correct. That is too few to say anything about provinces.

12. **v6 on a sixth batch: risk passes, coverage passes by one point (pre-registered, PREREG.md).**
    500 documents not seen before (02–03/2026). v6 is v5 plus two changes made after batch 5: a VBHN
    number may lack the year ("37/VBHN-BXD"), and when page 1 gives nothing, the VBHN
    authentication block ("XÁC THỰC VĂN BẢN HỢP NHẤT") is found in the text layer, cropped and
    read by Vision and Qwen like a header. No person took part. v6 accepts 355 (**71.0%**, bar
    70%), 0 wrong against the page, upper bound 0.8% → **GO**; certificate p = 0.028 → certified.
    v5 on the same documents: 324 (64.8%), 0 wrong; it would have missed coverage again.
    **The margin is thin.** The 95% interval for coverage is 66.9–74.8%, so the next batch can
    miss the bar with no change in the method. Of the 31 extra accepts, all 31 come from the
    authentication block; the relaxed year rule added none on page 1.
    **Consolidated texts are still mostly lost.** 107 of the 500 are VBHN; v6 accepts 31 (29.0%),
    all correct. The block was found in 39 of them; 8 of those 39 were rejected. 9 VBHN are scans,
    where v6 cannot look for the block. Seen after scoring, not a test: of the 59 text-layer VBHN
    where no block was found, 21 hold both "XÁC THỰC" and "HỢP NHẤT" somewhere in the text, but
    not in the order or spacing `auth_locate` looks for; 22 hold neither.
    Without VBHN, v6 accepts 82.4% (324 / 393). Scans 79.4%; PDFs with a text layer 46.5%.
    **Truth.** All 355 accepts agree with the listing, so nothing was adjudicated. The blind spot
    check read 100 random accepts (86 from the header band, 14 from the block crop): 0
    mismatches; reads paired with the wrong id were flagged 100 of 100. Up to 3.0% of the 255
    unsampled accepts could still hide an error. The reader is the agent that built v6.
    Vision alone, all 500: number 73.6%, date 75.0% (scans 91.2% and 92.8%). The format checks let
    116 of 470 wrong reads through (upper bound 28.2%), worse than batch 5, again mostly VBHN
    title dates. Dropout costs 0.6 points.

13. **v7 on a seventh batch: coverage exactly at the bar, 2 errors, certificate fails
    (pre-registered, PREREG.md).** 500 documents not seen before (listing dates 07–12/2025). v7 is
    v6 with a looser locator for the authentication block (`auth_locate7`: text folded to A–Z0–9,
    a pattern that allows garbled diacritics, block placed at the last match). No person took
    part. v7 accepts 350 (**70.0%**, bar 70%, 95% interval 65.8–74.0%), **2 wrong** against the
    page, upper bound 1.8% → **GO** on risk; certificate p = 0.319 → **not certified**. With 2
    errors the certificate needs at least 531 accepts, more than a batch of 500 can give; with 1,
    at least 388. v6 on the same documents: 348 (69.6%, would have missed), 2 wrong; v5: 346, 2
    wrong.
    **The two errors.** Both are handwritten numbers on page 1 that Vision and Qwen read the same
    wrong way: "2615/QĐ-TTg" read as 2645, and "2491/QĐ-TTg" read as 249 (the last digit touches the
    printed slash). Neither comes from the v7 change; v5 and v6 make the same two errors. This is
    the failure batch 3 and 4 already named: two engines agreeing is not independence. On batches
    5 and 6 it did not happen; here it happened twice in 295 accepted scans.
    **Batch 7 barely tests v7.** Only 10 of the 500 are VBHN (batch 6: 107), the block was found in
    5, and 4 were accepted from it, all correct. The v7 change added 2 accepts. Whether the looser
    locator holds up out of sample is still unknown; the in-sample gain on batch 6 (355 → 396) is
    not evidence.
    **The batch is mostly scans.** 436 of 500 have no text layer (batch 6: 373). Scans 67.7%
    accepted, PDFs with a text layer 85.9%. Without VBHN, 70.6%.
    **Truth.** 4 accepts disagreed with the listing and were read blind: 2 listing faults
    ("UBTVVQH15" for "UBTVQH15"; "01/VBHN-BNV" where the page prints "1"), and the 2 errors above.
    The blind spot check read 103 agreeing accepts (all 3 from the block, 100 random from page 1):
    0 mismatches; reads paired with the wrong id were flagged 103 of 103. One band (id 220) cut off
    the number line and was read from the full header instead. Up to 3.0% of the 244 unsampled
    accepts could still hide an error. The reader is the agent that built v7.
    Vision alone, all 500: number 90.2%, date 84.2% (no consolidated texts to drag it down). The
    format checks let 39 of 427 wrong reads through (upper bound 11.8%). Dropout costs 0 points.

14. **v8 on an eighth batch: certified, but coverage falls 7.4 points short, and neither new rule
    caught anything (pre-registered, PREREG.md).** 500 documents not seen before (listing dates
    26/02–27/07/2025). v8 is v7 with two abstentions aimed at the batch-7 errors: rule A abstains
    when more than one number candidate passes the checks (a slash read as "1"); rule B drops
    accepts that break register order within the batch (a higher number with an earlier date, in
    the same tail, slash count and year). No person took part. v8 accepts 313 (**62.6%**, bar 70%,
    95% interval 58.2–66.9%), 0 wrong against the page, upper bound 1.0% → **GO** on risk;
    certificate p = 0.043 → **certified**; coverage **missed**. v7 on the same documents: 318
    (63.6%), 0 wrong, p = 0.041, also certified.
    **The two rules cost and caught nothing here.** Rule A fired on 0 accepts. Rule B dropped 5,
    all correct: five provincial decisions "48–53/2025/QĐ-UBND" from **different provinces**,
    which rule B grouped as one register because they share the tail "QĐ-UBND". A tail does not
    name a register when many issuers use it; rule B as frozen is wrong for provincial documents
    (seen after scoring). In-sample on batches 1–7 the two rules removed both errors at a cost of
    18 correct accepts; out of sample they removed 0 errors and 5 correct accepts. With no
    handwritten-number error in this batch, v8's fix is untested, not confirmed.
    **Why coverage fell (post hoc, does not count).** The batch sits on the July 2025
    reorganisation: 44 laws ("…/2025/QH15") carry no date on page 1 and none was accepted; 54
    Standing Committee resolutions ("…/NQ-UBTVQH15") were mostly rejected, often because Vision
    reads the printed "15" as "1S" or "IS" where Qwen reads "15", so the two engines disagree
    (`agree4`; corrected 2026-11-27: an earlier version of this line blamed the issuer-code check,
    which plays no part) (7 of 54 accepted); 19 of 20 VBHN were missed (block found in 2). Without these 118, v8 accepts 305 of
    382 (79.8%).
    455 of 500 are scans (60.0% accepted); PDFs with a text layer 88.9%.
    **Truth.** 1 accept disagreed with the listing and was read blind: a listing fault (listing
    "TT-BNNMT", page "TT-BTNMT"). The blind spot check read 101 agreeing accepts (the 1 from the
    block, 100 random from page 1): 0 mismatches; reads paired with the wrong id were flagged 101
    of 101. Up to 2.9% of the 212 unsampled accepts could still hide an error. The reader is the
    agent that built v8.
    Vision alone, all 500: number 81.0%, date 82.8%. The format checks let 53 of 409 wrong reads
    through (upper bound 16.0%). Dropout costs 0.4 points.

15. **v9 on a ninth batch: coverage met (72.4%), but one handwritten number misread by both
    engines fails the certificate (pre-registered, PREREG.md).** 500 documents not seen before.
    v9 is v8 with three changes aimed at batch 8's coverage loss: rule L takes the date of a law
    or resolution from the last "thông qua ngày…" sentence on the last page when page 1 has none
    (Vision and Qwen must agree; emblem window 45 days); rule T folds look-alike characters in the
    tail ("1S" → "15") and resolves the tail against a list of issuer codes; rule B skips tails of
    local bodies (UBND, HĐND) and bare "QH" tails. No person took part. v9 accepts 362
    (**72.4%**, bar 70%, 95% interval 68.3–76.3%), **1 wrong** against the page, upper bound
    1.3% → **GO** on risk; certificate p = 0.122 → **not certified** (one error needs ≥ 388
    accepts). v8 on the same documents: 327 (65.4%, would have missed coverage), 1 wrong, p = 0.161.
    **The error.** Id 104: the handwritten number "02/2025/TT-BTTTT", read as "62" by both Vision
    and Qwen. Rule B could not catch it: "01/2025/TT-BTTTT" in the same batch carries the same
    date, so "62" breaks no register order. v5–v8 accept the same wrong value. Batches 7 and 9 now
    hold three such errors, each agreed by both engines; batch 8 had none.
    **Where the gain came from (post hoc, does not count).** v9 makes 35 accepts that v8 does not,
    all correct; v8 makes none that v9 lacks. Rule L: 21 accepts, 0 wrong (the closing sentence was
    found on 24 last pages where page 1 has no date). Block (VBHN): 19, 0 wrong. Rule B dropped 2
    accepts, both correct (v8's rule B would have dropped 5, all correct). National Assembly laws
    and resolutions: 20 of 30 accepted; VBHN 19 of 28. Scans 70.5% of 417; text-layer PDFs 81.9%
    of 83.
    **Truth.** 3 accepts disagreed with the listing and were read blind: 2 listing faults (listing
    "VPCP-VN", page "VPCP-CN"; listing 31/12, page 30/12) and the error above. The blind spot
    check read 140 agreeing accepts (all 21 from the last page, all 19 from the block, 100 random
    from page 1): 0 mismatches; reads paired with the wrong id were flagged 140 of 140. Up to 3.0%
    of the 219 unsampled page-1 accepts could still hide an error. The reader is the agent that
    built v9.
    Vision alone, all 500: number 82.0%, date 84.0%, both 73.4%; on page 1 the date of a law
    ("…/QH15") reads 0.0% and of a Standing Committee resolution 10.0%. The format checks let 61
    of 428 wrong reads through (upper bound 17.3%). Dropout costs 0 points.

16. **v10 on a tenth batch: certified with 0 wrong, but coverage misses at 64.8%, and the third
    reader met no error to catch (pre-registered, PREREG.md, [RESULTS_v10.md](RESULTS_v10.md)).**
    500 documents not seen before (listing dates October–December 2024, older than batches 1–9).
    v10 is v9 plus rule G: Gemma 4 E4B, a third model family, reads a crop of the "Số: …" line cut
    from the full-resolution header, and every page-1 or last-page accept is kept only if Gemma's
    leading number equals the accepted one. No person took part. v10 accepts 324 (**64.8%**, bar
    70%, 95% interval 60.5–68.9% → **missed**), **0 wrong** against the page, upper bound 0.9% →
    **GO** on risk; certificate p = 0.039 → **certified**. v9 on the same documents: 326 (65.2%),
    0 wrong, p = 0.038. The coverage miss was stated as a risk before the run and does not come
    from G: v9 itself is 4.8 points short, so no rule that only removes accepts could have met
    the bar.
    **Rule G.** It removed 2 accepts, both correct: Gemma read "165x" for 1652 and "15.16" for
    1576. It kept no wrong accept, because v9 made none: this batch had no handwritten number that
    Vision and Qwen misread the same way, so G was not tested where it matters, as rule B was not
    on batch 8. In-sample (batches 1–9, set after seeing Gemma's reads) G removes v9's one error
    and catches 2 of the 3 known shared misreads; on the third ("2615" → 2645, batch 7) Gemma makes
    the same misread, and only rule B removes it. Cost so far: 0.4 points here, 0.5–1.2 in-sample.
    **Where coverage went (post hoc, does not count).** National Assembly laws and resolutions: 13
    of 42 accepted; VBHN 4 of 10; everything else 307 of 448 (68.5%), so even without them the bar
    would be missed. Scans 60.1% of 371 (batch 9: 70.5% of 417); text-layer PDFs 78.3% of 129.
    Vision gets both fields right on 66.6% of scans (batch 9: 73.4% of all documents).
    **Truth.** No accept disagreed with the listing, so nothing was adjudicated. The blind spot
    check read 129 agreeing accepts (all 25 from the last page, all 4 from the block, 100 random
    from page 1): 0 mismatches; reads paired with the wrong id were flagged 129 of 129. Six
    handwritten numbers were re-read zoomed before comparing; one first read as 1555 was 1333.
    Up to 3.0% of the 195 unsampled page-1 accepts could still hide an error. The reader is the
    agent that built v10.
    Vision alone, all 500: number 83.2%, date 75.2%, both 68.6%; laws ("…/QH15") date 0.0% on page
    1. The format checks let 41 of 384 wrong reads through (upper bound 13.6%). Dropout gains 1.2
    points on both fields.
17. **v11 on an eleventh batch: coverage met at 79.8% and certified, narrowly, with one wrong
    accept, "BGDĐT" output as "BGDDT"; the first scoring was itself wrong and is reported below
    (pre-registered, PREREG.md, [RESULTS_v11.md](RESULTS_v11.md)).** 500 documents not seen
    before (listing dates July–October 2024). v11 is v10 plus rules S, Y, E, P and F, each found
    in batch 10's rejections. No person took part. v11 accepts 399 (**79.8%**, 95% interval
    76.1–83.1% → **met**), **1 wrong** against the page, upper bound 1.2% → **GO**; certificate
    p = 0.091 → **certified, narrowly**: with one error it needs ≥ 388 accepts and has 399. v10 on
    the same documents: 362 (72.4%), the same 1 wrong, p = 0.122, not certified. The coverage gain
    (+7.4 points over v10) is smaller than in-sample on batch 10 (+11.8), as the PREREG warned.
    **The error (id 203).** Circular 11/2024/TT-BGDĐT: page and listing both print "BGDĐT"; Vision
    and Qwen both output "BGDDT", so the Đ/D merge had no disagreement to act on. Gemma's read kept
    the stroke, but rule G compares only the leading number. v9 and v10 make the same error. It is
    batch 4's "QĐ" → "QD" again: a letter both engines drop, not a handwritten digit.
    **A scoring fault, found and fixed before this was written.** The first scoring gave v11
    exactly v10's 362 accepts, 0 gains, which the in-sample check made implausible. Cause: Gemma
    had read only the 344 crops of v9's reads. The lister of crops for Gemma (`--gemma-paths11`)
    and the guard in `confirm11` both run after rule G, which turns a read with no Gemma read into
    a veto, so 40 of v11's 41 new reads were removed for want of an input and neither the lister
    nor the guard saw them. Both now count vetoed reads (`veto_num`), with a test. Gemma then read
    the other 155 crops, and the spot sample was drawn again on the corrected accepts, as the
    PREREG defines it. No rule or threshold changed. The fault could only remove accepts, never
    add a wrong one; but the rerun was prompted by a number that looked wrong, and a fault that
    made the result look better might not have been looked for. Batch 10 is not affected: its
    guard checks v9's reads, which rule G never removes.
    **Rule B caught an error for the first time out of sample.** Id 6: v11 read "122/QĐ-TTg" for
    the handwritten 1221 (a digit lost), and rule B removed it from the register order. Gemma read
    no number on that crop, so G would have removed it too. Without both, v11 would have had 2
    errors and no certificate. G removed 9 other accepts, all correct.
    **Where the gains came from.** 37 accepts v10 rejected, 0 wrong; 0 losses. By where: page 1
    337 (1 wrong), damaged date line (F) 4, block 25, last page (L and P) 33. Post hoc: National
    Assembly laws and resolutions 17 of 17; Standing Committee resolutions 31 of 39; **VBHN 25 of
    47 (53.2%)**; everything else 81.9%. Scans 79.3% of 439; text-layer PDFs 83.6% of 61.
    **Truth.** Two accepts disagreed with the listing: 162 (listing 26/09, page 27/09, so the
    listing is wrong; adjudicated) and 203 (listing right). Blind spot check: the pre-registered
    sample of 162 (25 block, 33 last page, 4 damaged date line, 100 random page-1), plus the 65
    other page-1 ids of the first draw: 227 reads, 0 mismatches; reads paired with the wrong id
    were flagged 227 of 227. Fifteen handwritten numbers or days were re-read zoomed, four header
    bands re-cropped. 165 of the 335 agreeing page-1 accepts were read; up to 1.8% of them could
    still hide an error. The reader is the agent that built v11.
    Vision alone, all 500: number 84.0%, date 80.0%, both 75.0%; scans both 79.3%. The format
    checks let 68 of 443 wrong reads through (upper bound 18.5%). Dropout gains 1.8 points on page
    1, but the signer title under the seal is read less often after it (48 → 44 of 56): §2 KILL,
    as on batch 10 (83 → 80 of 97).

18. **v12 pre-registered: a Đ check from Gemma's letters and the issuer list; in-sample only, and
    v11's own in-sample table does not reproduce.** (2026-12-01; PREREG.md, "Twelfth batch".) Rule H
    drops an accept when Gemma writes Đ where the accept has D (H1), or when one D away from a known
    issuer code (H2). On batches 1–11, rescored with the inputs on disk, H removes 1 accept, id 203,
    and 0 of 3,559 correct ones; it was written for id 203, so that catch is not evidence. Gemma
    drops a stroke the accept has 19 times and added one only at id 203. `run_scans.py` now stops
    before rule G when a page-1 accept with a crop has no Gemma read (`gemma_missing`), so batch
    11's first-scoring fault cannot recur silently.
    **The rescore does not reproduce PREREG v11's in-sample table for batches 3–8**: 76 accepts
    fewer (batch 4: 81.4% vs 85.2%, batch 8: 67.8% vs 72.6%). That script read the last-page and
    block reads of batches 1–8 from a session scratchpad that is gone; PREREG v11 says they were
    merged into each batch's `qwen_passed.jsonl`, which holds only for batches 9–10, and batches
    2–6 have no `qwen_auth7.jsonl`. The out-of-sample results (batches 9–11) are unaffected.
    Batch 11's 22 rejected VBHN, post hoc: every one has no page-1 date. 13 are scans, where the
    block is never looked for; 7 are PDFs whose block is titled "XÁC NHẬN VĂN BẢN HỢP NHẤT" (6, one
    Bộ GTVT cluster) or "XÁC THỰC HỢP NHẤT VĂN BẢN" (1), which `AUTH7_RE` misses (8 in batches
    1–11); 2 had the block and were rejected. Neither is changed in v12.

19. **v12 on a twelfth batch: coverage met at 77.4%, but not certified, one accept short, with one
    wrong accept that all three readers share (pre-registered, PREREG.md,
    [RESULTS_v12.md](RESULTS_v12.md)).** 500 documents not seen before (listing dates December
    2023 to July 2024). No person took part. v12 accepts 387 (**77.4%**, 95% interval 73.5–80.8% →
    **met**), **1 wrong** against the page, upper bound 1.2% → **GO**; certificate p = 0.100 →
    **not certified**: with one error it needs ≥ 388 accepts and has 387. v11 on the same documents
    is identical, document for document: **rule H fired 0 times**, since the batch had no dropped
    Đ, so H is still untested out of sample. Rule G removed 3 correct accepts and caught 0; rule B
    removed 0.
    **The error (id 1042)** is the one PREREG v12 named in advance. The handwritten "337/QĐ-BTC"
    has a middle digit with a closed lower bowl; Vision, Qwen and Gemma all read 357. The page-2
    appendix line "Kèm theo Quyết định số 337/QĐ-BTC ngày 27 tháng 02 năm 2024", the listing and
    the PDF's file name all say 337. A fourth reader of the same pixels would face the same loop;
    the appendix line is a second writing of the number, which is what v13 uses.
    **Where the accepts came from.** Page 1 355 (1 wrong), damaged date line 3, block 16, last
    page 13. **VBHN 16 of 30 (53.3%)**; everything else 78.9%. Scans 75.6% of 418; text-layer PDFs
    86.6% of 82.
    **Truth.** Five accepts disagreed with the listing; four are listing faults (three leading
    zeros the page does not print, one underscore for a hyphen) and 1042 is the error. Blind spot
    check of 132 (16 block, 13 last page, 3 damaged date line, 100 random page-1): 0 mismatches,
    negative control 132 of 132. Unlike batch 11, the handwritten numbers in the sample were not
    re-read zoomed, because the plain reads agreed. The reader is the agent that built v12.
    Vision alone: number 84.8%, date 84.4%, both 77.6%. The format checks let 58 of 446 wrong reads
    through (upper bound 15.9%). The signer title under the seal is read less often after dropout
    (38 → 37 of 59): §2 KILL for the third batch in a row.

20. **v13 pre-registered: the document's own number, written again on a later page, as a veto;
    in-sample only, fitted twice to one error, and it can check one accept in seven.** (2026-12-01;
    PREREG.md, "Thirteenth batch".) Rule R reads the full text of pages 2 to last (text layer, or
    Vision at 200 dpi) and drops an accept when a mention "số N/<tail> ngày …" has its tail and date
    but another leading number, and none has its own. **The first version of R missed 1042**, the
    error it was written for: Vision read the appendix line as "ơ:Ouyết định số 337QĐ-BTC ngày 27 …",
    losing "(Kèm theo" and the slash. The frozen version needs neither, and needs the date instead.
    On batches 1–8 and 12 (2,783 v12 accepts) R removes 1042 and 6 correct accepts (0.2%): four
    mentions Vision misread ("84" for 2843) and two same-day siblings (TT 33 beside 37). Of six wrong
    reads of earlier versions that have full text it removes two, 1042 and batch 7's 2491 → 249.
    **Only 387 of 2,783 accepts (13.9%) have a dated self-mention**, so R leaves 86% of accepts as
    exposed to a shared misread as before. Batches 9–11 were not measured when v13 was frozen.
    `insample13.py` rebuilds the table from the files on disk.

21. **v13 on a thirteenth batch: coverage met at 71.8% and certified with 0 wrong, but rule R met
    no error to catch and removed one correct accept (pre-registered, PREREG.md,
    [RESULTS_v13.md](RESULTS_v13.md)).** 500 documents not seen before (listing dates October 2023
    to February 2024). No person took part. v13 accepts 359 (**71.8%**, 95% interval 67.7–75.6% →
    **met**, but the interval reaches below the bar), **0 wrong** against the page, upper bound
    0.8% → **GO**; certificate p = 0.027 → **certified**. v12 and v11 on the same documents: 360,
    0 wrong, certified. **The batch held no misread shared by the readers, so R is still untested
    out of sample on the error it was written for.**
    **R's one removal (id 1335, 1676/QĐ-TTg) is correct.** The 89-page decision repeats its
    handwritten number on the appendix pages; Vision read those mentions as 116, 67, 18, 17 and 167,
    never 1676, so no mention carried the accept's own number. This is the risk PREREG v13 named
    from the other side: R trusts Vision's read of the mention, and a handwritten mention costs
    coverage. R had a dated self-mention to check for 71 of 360 accepts (19.7%). Rule G removed 6
    correct accepts and caught 0; rule B removed 1 correct; **rule H fired 0 times**, the second batch
    in a row, so H is still untested out of sample.
    **Where the accepts came from.** Page 1 322, damaged date line 7, block 21, last page 9, all
    correct. **VBHN 21 of 46 (45.7%)**; everything else 74.4%. Scans 71.8% of 415; text-layer PDFs
    71.8% of 85.
    **Truth.** Three accepts disagreed with the listing, all listing faults: "30/2024/TT-BGDĐT" where
    the page prints 2023, "9/VBHN-BTNMT" where it prints 09 (written the other way round here until 2026-12-02), and 08/11 where the printed day is 09.
    Blind spot check of 135 (19 block, 9 last page, 7 damaged date line, 100 random page-1, seed
    20261205): 0 mismatches, negative control 135 of 135. Every handwritten number or day in the
    sample (37) was re-read zoomed at native resolution before the listing was opened, as in batch 11
    and unlike batch 12. The reader is the agent that built v13.
    Vision alone: number 80.2%, date 79.2%, both 72.0%. The format checks let 72 of 432 wrong reads
    through (upper bound 19.9%). Red dropout costs 0 points and the signer title is read as often
    after dropout as before (34 of 46): §2 GO, after three KILLs.
    **In-sample addendum, batches 9–11** (promised by PREREG v13; R unchanged). With their full text
    (3,161 of 3,161 multi-page accepts over batches 1–12) R removes 2 more accepts, both correct
    (batch 10 id 859, 14/2024/TT-BTP; batch 11 id 173, 11/2024/TT-BTP), and catches 0 errors: it
    removes neither batch 9's "02" → 62 nor batch 11's BGDDT (R folds Đ to D, so it cannot see the
    second). Over batches 1–12: 9
    removed, 1 wrong (1042), **8 correct (0.2% of 3,946)**; of 8 earlier wrong reads with full text,
    R removes 2 (1042 and batch 7's 2491).

22. **A second reader of the truth: one page, batch 12 id 1042, gives batch 12 two verdicts
    (pre-registered, PREREG.md, "Second reader of the truth").** Every "wrong against the page" in
    batches 4–13 rested on one reader, the agent that built each version. Two fresh Sonnet
    subagents (92 pages each), given only opaque images, re-read 184 pages: all 23 adjudications,
    the 2 wrong accepts not adjudicated, the 9 accepts whose file name differs, and 15 random
    spot-check pages per batch. 181 of 184 equal the scoring truth (spot checks 148 of 150, Wilson
    95% 95.3–99.6%); 172 of 173 equal the first reader (96.8–99.9%); negative control 0 of 184.
    **Third read.** The first one was thrown out: its prompt gave "3?/2024/QĐ-UBND" as an example,
    the second reader's own read of batch 10 id 1060, and one Opus subagent read all three items.
    The redo was written into PREREG first, with the first run's reads known: three fresh Opus
    subagents, one item each. Their logs show 12 image reads and one write each, no other file.
    It dropped two instruction lines about block and last-page images, which these items do not
    have; PREREG did not list that change. The redo gave the same three reads as the first run.
    **Result.** Batch 10 id 1060: 37, truth stands. Batch 4 id 353: the listing's Cyrillic "Р" is
    corrected to Latin; scoring already counted the page's reading as right, so no verdict moves.
    **Batch 12 id 1042: 357 in both the second and the third read.** The first reader had called the
    handwritten middle digit uncertain and took 337 from the appendix line on page 2, which the
    listing and the file name ("337-btc") match; the new readers saw page 1 only. **By the rule: 0
    wrong in 387, upper bound 0.8%, p = 0.020, certified (8 of 10 batches). By the original truth:
    1 wrong, upper bound 1.2%, p = 0.100, not certified (7 of 10).** Both are GO. Neither verdict is
    claimed alone: the rule removes an error in the system's favour, and it did not foresee a
    document whose two mentions of its number disagree. All readers are Claude, so a misread they
    share is not bounded.
    **The git history does not prove the order.** This section of PREREG, its redo rules and these
    results were committed together, so that the rules came first rests on the session log only.
    **File names.** Over 3,517 primary accepts in batches 4–13 whose PDF file name starts with
    digits, the file name differs from the accept on 13: all 4 wrong accepts with a wrong leading
    number and 9 accepts scored right (3 of them file names that start with a year). It cannot see
    the 2 Đ/D errors. Seen in-sample, and not usable as a veto in a certified version: on 4,855 of 4,869
    documents of batches 4–13 (99.7%) the file name's first number equals the listing's, which is the
    truth used in scoring, so such a veto would use the answer key. For the same reason the listing and
    the file name are one witness for 337 on id 1042, not two; the appendix line on page 2 is the other.
    (Counted with 1042 = 337; with 357 it is 3 wrong and 10 right.)

23. **v13 on a fourteenth batch: it did not repeat. One accept is wrong and the certificate fails
    (pre-registered before download, PREREG.md, "Fourteenth batch",
    [RESULTS_v13_b14.md](RESULTS_v13_b14.md); the heading in that file says "Thirteenth batch"
    because the script was not touched).** 500 documents not seen before (listing dates June to October 2023).
    v13 accepts 382 (**76.4%**, 95% interval 72.5–79.9% → **met**), 1 wrong, upper bound 1.2% →
    **GO**; certificate p = 0.105 → **not certified** (one error needs 388 accepts, so six short).
    v12 and v11: 383 accepted, 1 wrong, p = 0.104, not certified. No person took part.
    **The error is a file with two documents, not a misread.** Id 2038: page 1 is a cover letter,
    3269/BNG-VP, 11/07/2023, read correctly by the engines, by the agent and by a second reader.
    Pages 2–6 are the consolidated text it forwards, and the block on the last page prints
    02/VBHN-BNG, as do the listing and the file name. The system takes the letter's number. Rule R
    cannot help: the two numbers have different tails. The accept came from the damaged date line
    (v11), that path's first error.
    **The call.** PREREG did not foresee this. In batches 12 and 13 only listing faults changed the
    truth, and this listing is right, so the listing stands and the accept is wrong. PREREG's first
    sentence on truth ("the page") read literally would make it right: 0 wrong of 382, p = 0.022,
    certified, "v13 repeats". The agent that built v13 made the call, so the worse scoring is the
    result and the better one is reported beside it. Neither pre-registered trigger for two
    verdicts fired.
    **Second readers.** Two items: id 1731 (listing "NQ-HDND", page "NQ-HĐND") and id 2038. One
    fresh Opus subagent each, fixed prompt, tiles enlarged 3×; the tool logs show only those images
    opened and one line written. Both agreed with the first read. In 1731 the text layer also gives
    "12/2023/NQ-HĐND" of the same day on page 4: a different resolution, so no doubt remains.
    **Rule R** again met no shared misread. It removed 1 accept, a correct one: id 2166,
    39/2023/TT-BTC: page 1 and the listing say 39, but the appendix on page 4 prints "Ban hành kèm
    theo Thông tư số 38/2023/TT-BTC" with the same day. The document contradicts itself (a slip by
    the issuer), so R did what it was written to do and the accept was still correct. R could check 51 of 383 accepts (13.3%). Rule G
    removed 10 correct accepts and caught 0; B removed 4 correct and caught 0; H fired 0 times, the
    third batch in a row.
    **Where the accepts came from.** Page 1 363 (0 wrong), damaged date line 4 (1 wrong), block 10,
    last page 5 (0 wrong). Scans 76.1% of 444; text-layer PDFs 78.6% of 56; VBHN 11 of 25 (44.0%).
    **Spot check** (118: 10 block, 5 last page, 3 damaged date line, 100 page-1, seed 20261205): 0
    mismatches; negative control 120 of 120 (all reads). Reads were hashed before the listing was
    opened and the 37 handwritten numbers and days re-read zoomed first. The reader is the agent
    that built v13, and the second readers are also Claude.
    **What it suggests (not tested, not in any version).** When the last page has an authentication
    block whose number differs from page 1, abstain. That needs the block to be found: the scanned
    block was not, in this file. This is the only such accept found so far (the agreeing accepts were only sampled), too few to fix a rule on.
    Vision alone: number 88.4%, date 88.4%, both 83.6%. The format checks let 43 of 461 wrong reads
    through (upper bound 11.9%). Red dropout: +0.4 points on page 1, but the signer title is read
    less often (31 → 27 of 37): §2 KILL.

**What this means for the plan.** Printed administrative documents are within reach of Apple
Vision, but their key fields carry handwriting or an overlay, and Vision's misreads there are
plausible numbers. The design that holds up is the one the verifier already assumes: compare
against an exact side A (here the issuing register or the publication listing, for a CCCD the QR
code) rather than trust a single read. Red dropout can stay in the pipeline; it costs nothing
measurable. On the third batch, two engines that agree reached an upper bound of 2.9% on their
own, and their remaining disagreements with the listing were the listing's fault. The open
problem moves from reading to checking: a side A that is itself wrong about 1% of the time cannot
certify 1%. On the fourth batch, scored against the page, v4 passed the 1% certificate test,
pre-registered, with one error, which came from writing "Đ" as "D" rather than from a misread digit.
The test passes for documents from the central government, and only 72% of scans are accepted.
On the fifth batch, v5 passed the certificate again (0 wrong in 328) but missed the coverage bar,
because consolidated texts carry no number on page 1. Reading their number from elsewhere is the
next coverage gain; the risk side has now held on two batches in a row. On the sixth batch, v6
read that number from the authentication block and passed both bars, coverage by one point: the
risk side has held on three batches, coverage only just. On the seventh batch the risk side
broke for the first time since batch 4: two handwritten numbers misread the same way by both
engines. The upper bound (1.8%) still passes the 3% bar, but the 1% certificate does not, and no
batch of 500 can earn it back with two errors. The bottleneck is now handwritten numbers on
scans, where agreement between Vision and Qwen is not enough. On the eighth batch v8 was certified
again (0 wrong in 313) but coverage fell to 62.6%, and v7 would have done the same with 5 more
accepts: this batch had no handwritten-number error for v8's two rules to catch, and rule B's
only effect was to drop five correct provincial decisions. Coverage, not risk, is now the binding
bar, and it depends on the document mix: laws, Standing Committee resolutions and consolidated
texts make up 118 of 500 here and v8 accepts 8 of them. On the ninth batch v9 won coverage back
(72.4%) by reading the date of a law from its closing sentence and the number of a consolidated
text from its block, 35 extra accepts, all correct. But one handwritten number was again misread
the same way by both engines, and the certificate failed for the second time in three batches.
Coverage is now a matter of where to read; risk is still a matter of handwriting, and a third
reader that does not share Vision's and Qwen's misreads is the missing piece. On the tenth batch
v10 added that reader (Gemma 4) and was certified with 0 wrong in 324, but the batch held no
shared misread, so the reader's value out of sample is still unmeasured; in-sample it shares one
of the three known misreads. Coverage fell to 64.8% with v9 itself at 65.2% on these older
documents: the binding bar is coverage again, and it moves with the batch (62.6%, 72.4%, 64.8% on
batches 8–10). On the eleventh batch v11 read the date in four more places and met both bars:
79.8% accepted, certified with one error. The margin is 11 accepts. The error is a letter, not a
digit: both engines dropped the stroke of "Đ", and the one reader that kept it is consulted only
for the number's leading integer. Risk now has two sources, handwritten digits and dropped
diacritics, and the third reader is the cheapest check left for both.

## Not tested here

- **The signer's name under the seal.** No ground truth.
- **Phone photos.** These are flatbed scans and rendered PDFs.
- **Commune-level documents.** Of 3,226 documents, all but a handful of provincial ones come from
  central government; commune paperwork may be older, fainter and more often handwritten.
- **The number of a scanned consolidated text (VBHN).** v6 and v7 find the authentication block
  only through the text layer; in a scan they abstain. Batch 6 had 9 such scans.
- **The v7 locator out of sample.** Batch 7 held only 10 VBHN; the looser locator added 2 accepts.
  Batch 8 held 20, the block was found in 2.
- **v8's rule A and rule B against a real error out of sample.** Batch 8 had no handwritten-number
  error, so neither rule was tested where it matters; rule B is known to misfire on provincial
  "QĐ-UBND" numbers from different provinces. Batch 9 had one, and rule B could not catch it: a
  neighbour in the same register carries the same date, so the wrong number breaks no order.
- **Rule L and rule T at scale.** Batch 9 held 24 last pages with a closing sentence where page 1
  has no date, and 30 National Assembly texts; the new rule B scope dropped 2 accepts. That is
  little out-of-sample evidence for any of the three. Batch 10 added 25 rule-L accepts, 0 wrong.
- **Rule G against a real error out of sample.** Batch 10 had no shared handwritten misread for
  Gemma to catch. Its digit folds ("†", "‡", "T" → 7, "H" → 4, "g" → 9) were set on batches 1–9;
  Gemma's other spellings ("165x", "15.16" on batch 10) make G abstain, which costs coverage but
  not risk.
- **Rule H and rule R against a real error out of sample.** Batches 12 and 13 had no dropped Đ for
  H; batch 13 had no shared misread for R, whose only out-of-sample removal was a correct accept. Batch 14 gave the same: no dropped Đ, no shared misread,
  and R's one removal was correct.
- **The body text.** Only the header and the signer block were read.

## Reproduce

**The pipeline code is not on `main`.** `run_scans.py`, `render_pages.swift`, `vision_boxes.swift`,
`third_reader.py`, `fetch_listing.py`, `build_dl13.py`, `build_dl14.py`, `insample13.py`,
`filename_check.py` and the `src/document_intake` package were left out when the TypeScript
workbench was merged into this history (merge `cba186f`). The commands below, and the
`probe_scan_*.py` scripts that import `run_scans`, need that tree. Check it out next to this one:

```bash
git worktree add ../vdi-scans fd9e934   # last commit with the full Python pipeline
cd ../vdi-scans
```

`rescore.py` does not need this: it extracts each version's frozen code from git by the commits in
`frozen.json` (so a shallow clone must include those commits; `rescore.py verify` checks).

```bash
swiftc -O audits/real_scans/render_pages.swift -o audits/real_scans/work/render_pages
# PDFs in data/private/vbcp/pdf/<listing index>.pdf, listing in data/private/vbcp/docs.json
# Tesseract needs data/tessdata/vie.traineddata (tessdata_best), as for the pilot
uv run python audits/real_scans/run_scans.py --md audits/real_scans/RESULTS.md
# confirmation batch: PDFs in data/private/vbcp2/pdf/, listing in data/private/vbcp2/docs.json
VBCP_DIR=data/private/vbcp2 uv run python audits/real_scans/run_scans.py --confirm --md audits/real_scans/RESULTS_confirm.md
# third batch (v3): render, then Qwen on the 1240 px header crops, then score
#   paths file = one data/private/vbcp3/pages/NNN/head_small.png per line
HF_HUB_OFFLINE=1 uv run --group vlm python audits/ocr_pilot/vlm_ocr.py paths.txt data/private/vbcp3/qwen.jsonl \
    --prompt-file audits/real_scans/header_prompt.txt --max-tokens 96
VBCP_DIR=data/private/vbcp3 uv run python audits/real_scans/run_scans.py --confirm3 --md audits/real_scans/RESULTS_v3.md
# fourth batch (v4): Qwen as above into data/private/vbcp4/qwen.jsonl, then OCR and the ids to adjudicate
VBCP_DIR=data/private/vbcp4 uv run python audits/real_scans/run_scans.py --to-adjudicate
#   report-only stage 2: same Qwen command on the full-resolution head.png of rejections whose
#   date reads, passes the e-signature check and has a candidate passing the checks -> qwen_full.jsonl
#   then rerun --skip-ocr --to-adjudicate; read each listed head.png blind into adjudication.json
VBCP_DIR=data/private/vbcp4 uv run python audits/real_scans/run_scans.py --skip-ocr --confirm4 --md audits/real_scans/RESULTS_v4.md
# fifth batch (v5): Qwen as above into data/private/vbcp5/qwen.jsonl, then OCR and the ids to adjudicate
VBCP_DIR=data/private/vbcp5 uv run python audits/real_scans/run_scans.py --to-adjudicate5
#   read each listed head.png blind into adjudication.json; then the spot-check ids:
VBCP_DIR=data/private/vbcp5 uv run python audits/real_scans/run_scans.py --skip-ocr --spot5
#   read the 30-65% header band of each blind into spot_check.json {"id": {number, date}}
VBCP_DIR=data/private/vbcp5 uv run python audits/real_scans/run_scans.py --skip-ocr --confirm5 --md audits/real_scans/RESULTS_v5.md
# sixth batch (v6): run_scans renders and crops the authentication block (auth_small.png) too;
#   Qwen as above on head_small.png -> qwen.jsonl and on auth_small.png -> qwen_auth.jsonl
VBCP_DIR=data/private/vbcp6 uv run python audits/real_scans/run_scans.py --to-adjudicate6
VBCP_DIR=data/private/vbcp6 uv run python audits/real_scans/run_scans.py --skip-ocr --spot6
#   prints id:where; read the header band, or auth.png when where = auth, blind into spot_check.json
VBCP_DIR=data/private/vbcp6 uv run python audits/real_scans/run_scans.py --skip-ocr --confirm6 --md audits/real_scans/RESULTS_v6.md
# seventh batch (v7): run_scans also crops the block found by auth_locate7 (auth7_small.png);
#   Qwen as above on head_small.png -> qwen.jsonl and on auth7_small.png -> qwen_auth7.jsonl
VBCP_DIR=data/private/vbcp7 uv run python audits/real_scans/run_scans.py --to-adjudicate7
VBCP_DIR=data/private/vbcp7 uv run python audits/real_scans/run_scans.py --skip-ocr --spot7
#   prints id:where; read the header band, or auth7.png when where = auth, blind into spot_check.json
VBCP_DIR=data/private/vbcp7 uv run python audits/real_scans/run_scans.py --skip-ocr --confirm7 --md audits/real_scans/RESULTS_v7.md
# eighth batch (v8): Qwen as for batch 7; v8's accepts are a subset of v7's, so adjudicate v7's
VBCP_DIR=data/private/vbcp8 uv run python audits/real_scans/run_scans.py --to-adjudicate7
VBCP_DIR=data/private/vbcp8 uv run python audits/real_scans/run_scans.py --skip-ocr --spot8
VBCP_DIR=data/private/vbcp8 uv run python audits/real_scans/run_scans.py --skip-ocr --confirm8 --md audits/real_scans/RESULTS_v8.md
# ninth batch (v9): Qwen as for batch 7, plus the last page: --passed-paths lists plast_small.png
VBCP_DIR=data/private/vbcp9 uv run python audits/real_scans/run_scans.py --skip-ocr --passed-paths
#   Qwen with --prompt-file audits/real_scans/passed_prompt.txt --max-tokens 32 -> qwen_passed.jsonl
VBCP_DIR=data/private/vbcp9 uv run python audits/real_scans/run_scans.py --skip-ocr --to-adjudicate9
VBCP_DIR=data/private/vbcp9 uv run python audits/real_scans/run_scans.py --skip-ocr --spot9
#   prints id:where; read the header band, auth7.png, or the whole last page (where = passed) blind
VBCP_DIR=data/private/vbcp9 uv run python audits/real_scans/run_scans.py --skip-ocr --confirm9 --md audits/real_scans/RESULTS_v9.md
# tenth batch (v10): as for batch 9, then the third reader on the number line
swiftc -O audits/real_scans/vision_boxes.swift -o audits/real_scans/work/vision_boxes
#   vision_boxes on every pages/NNN/head.png -> data/private/vbcp10/boxes.jsonl
VBCP_DIR=data/private/vbcp10 uv run python audits/real_scans/third_reader.py crop
VBCP_DIR=data/private/vbcp10 uv run python audits/real_scans/run_scans.py --skip-ocr --gemma-paths > gemma_paths.txt
#   ollama serving gemma4:e4b (id eb2177adf764) on localhost:11434
VBCP_DIR=data/private/vbcp10 uv run python audits/real_scans/third_reader.py read gemma_paths.txt
VBCP_DIR=data/private/vbcp10 uv run python audits/real_scans/run_scans.py --skip-ocr --to-adjudicate10
VBCP_DIR=data/private/vbcp10 uv run python audits/real_scans/run_scans.py --skip-ocr --spot10
VBCP_DIR=data/private/vbcp10 uv run python audits/real_scans/run_scans.py --skip-ocr --confirm10 --md audits/real_scans/RESULTS_v10.md
# eleventh batch (v11): as for batch 10; Qwen also reads the last pages --passed-paths lists
VBCP_DIR=data/private/vbcp11 uv run python audits/real_scans/third_reader.py crop
#   Gemma on every crop (a superset of --gemma-paths11; rule G only consults the accepts' crops)
VBCP_DIR=data/private/vbcp11 uv run python audits/real_scans/third_reader.py read
VBCP_DIR=data/private/vbcp11 uv run python audits/real_scans/run_scans.py --skip-ocr --to-adjudicate11
VBCP_DIR=data/private/vbcp11 uv run python audits/real_scans/run_scans.py --skip-ocr --spot11
#   prints id:where; read the header band, auth7.png, or the header band and last page blind
VBCP_DIR=data/private/vbcp11 uv run python audits/real_scans/run_scans.py --skip-ocr --confirm11 --md audits/real_scans/RESULTS_v11.md
# twelfth batch (v12): as for batch 11; run_scans.py stops if a page-1 accept lacks a Gemma read
VBCP_DIR=data/private/vbcp12 uv run python audits/real_scans/run_scans.py --skip-ocr --to-adjudicate11
VBCP_DIR=data/private/vbcp12 uv run python audits/real_scans/run_scans.py --skip-ocr --spot12
VBCP_DIR=data/private/vbcp12 uv run python audits/real_scans/run_scans.py --skip-ocr --confirm12 --md audits/real_scans/RESULTS_v12.md
# thirteenth batch (v13): as for batch 12, then the full text of every multi-page v12 accept
#   listing: pages 216-250 walked by postback (1 req/s), numbers in batches 1-12 dropped; then the list
uv run python audits/real_scans/fetch_listing.py 216 250 data/private/vbcp13/new_docs.json --exclude data/private/vbcp data/private/vbcp{2,3,4,5,6,7,8,9,10,11,12}
uv run python audits/real_scans/build_dl13.py   # docs.json and dl_list.tsv; download the first 500 at 1 req/s
swiftc -O audits/pii_fulltext/fulltext.swift -o audits/pii_fulltext/work/fulltext
VBCP_DIR=data/private/vbcp13 uv run python audits/real_scans/run_scans.py --skip-ocr --fulltext-paths13 > ft_jobs.tsv
audits/pii_fulltext/work/fulltext --dpi 200 --jobs 6 < ft_jobs.tsv > data/private/vbcp13/fulltext.jsonl
VBCP_DIR=data/private/vbcp13 uv run python audits/real_scans/run_scans.py --skip-ocr --to-adjudicate11
VBCP_DIR=data/private/vbcp13 uv run python audits/real_scans/run_scans.py --skip-ocr --spot13
VBCP_DIR=data/private/vbcp13 uv run python audits/real_scans/run_scans.py --skip-ocr --confirm13 --md audits/real_scans/RESULTS_v13.md
# fourteenth batch (v13 again, unchanged): steps as for batch 13 from data/private/vbcp14, plus
#   audits/real_scans/build_dl14.py, the second readers (second_reader_prompt.txt), and
VBCP_DIR=data/private/vbcp14 uv run python audits/real_scans/run_scans.py --skip-ocr --confirm13 --md audits/real_scans/RESULTS_v13_b14.md
# rule R's in-sample table, from each batch's scan_rows.json and fulltext.jsonl
uv run python audits/real_scans/insample13.py 1 2 3 4 5 6 7 8 9 10 11 12
```
