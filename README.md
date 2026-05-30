# Verified Document Intake

A research workbench for **selective verification of Vietnamese administrative documents**.

The project explores a specific safety problem: an OCR or extraction system should not silently accept a plausible-looking value when the evidence is weak. It combines deterministic field checks, explicit accept/abstain decisions, corpus exploration, and audit reporting.

> **Research software, not a production document-processing service.** The repository contains a local web workbench and research artifacts. It does not currently provide the Python `document_intake` package described in some older notes, nor an end-to-end OCR pipeline for arbitrary uploaded documents.

## What is in the workbench?

The app has four areas:

| Area | What it lets you inspect or do |
| --- | --- |
| **Verification Workbench** | Run deterministic checks for Vietnamese identity-number consistency, tax codes, amounts written in digits and words, dates, addresses, and copied PDF text. |
| **VBCP-NumDate Corpus** | Explore document metadata, portal labels, text-layer availability, and recorded gate decisions. |
| **OCR & Gate Audits** | Inspect real-scan risk/coverage results and the separate page-transcription OCR benchmark. |
| **Form Coverage & Reform** | Explore critical-field coverage across administrative form scenarios and the province-merger mapping represented in the research data. |

The server exposes a small JSON API for the workbench:

- `GET /api/health` — process and dataset-load status.
- `GET /api/overview` — corpus, audit, and coverage summaries.
- `GET /api/dataset` — paginated corpus records. Optional query parameters: `q` (searches document ID, type code or name such as `thông tư`, number and date; ignores case, diacritics and spaces; dates as `24/11/2026` or `2026-11-24`), `batch` (integer), `docType` (a type code listed in `/api/overview` `dataset.docTypes`, such as `QĐ` or `TT`; another value returns `400` with the list), `source` (`all`, `scan`, `digital`), `gate` (`all`, `accepted`, `abstained`), `page` (from 1) and `limit` (10 to 100, default 25). An unknown parameter or a malformed value returns `400` with an `error` message.
- `GET /api/benchmarks/ocr` — OCR benchmark metrics.
- `POST /api/verify` — run one of the deterministic verifier groups. The Verification Workbench runs the same form code (`src/lib/verify/forms.ts`) in the browser, so the page and the API give the same verdicts.

The verifier API accepts a JSON body (`Content-Type: application/json`) with a `kind` and a `payload`. The supported kinds and their payload fields (all strings, all optional except `text`):

| `kind` | `payload` fields |
| --- | --- |
| `cccd` | `number`, `secondNumber`, `birthDate`, `sex`, `birthPlace`, `nameA`, `nameB` |
| `mst_amount` | `mst`, `amountDigits`, `amountWords` |
| `date_address` | `dateA`, `dateB`, `addrA`, `addrB`, `toneText` |
| `pdf_text` | `text` (required) |

An unknown kind or field is answered with `400` and the list of valid ones. `pdf_text` returns `{cleaned, joins, ligaturesReplaced, softHyphensRemoved}`; the other kinds return `{parsed, checks, gate}`, where each check has a `verdict` (`match`, `mismatch`, `undetermined`) and `gate.action` is `ACCEPT` only when every check matched. Every error, including an unknown `/api` route, is returned as JSON `{"error": ...}`. A field left empty yields `undetermined` (no evidence), never `mismatch`; text that is present but cannot be parsed yields `mismatch`. A field label copied with the value (`Họ và tên / Full name:`, `Giới tính:`, `Nơi thường trú:`, `Địa chỉ:`, `Số / No.:`, `Mã số thuế:`, `Tổng cộng:`) is dropped before checking. Tax codes and CCCD numbers accept en dashes and other Unicode hyphens as separators. Addresses may be split by commas, semicolons or line breaks, and may end with `Việt Nam` or a postcode after the province. Amounts in digits may carry `VND`, `đ` or `₫` before or after the number, and amounts in words may keep the invoice label (`Số tiền viết bằng chữ:`). The PDF cleaner keeps legal-text structure on separate lines: `a)` … `đ)` items, nested points such as `1.1.`, `+` bullets, and headings `Điều 5.`, `Mục 2.`, `Chương IV`. Dates are read as dd/mm/yyyy or `ngày … tháng … năm …`; a year-first (`2024-03-05`) or two-digit-year date is refused with a message saying how to write it, and a 9-digit old CMND number is named as such.

## Audit summary

Updated after every audit run. Bad numbers go here first. Last update: 2026-12-15 (second acceptor row added).

| What | Measured | Bar (set before the run) | Verdict | Source |
|---|---|---|---|---|
| Real handwritten addresses, Apple Vision | 83.7% of parsed values wrong (1,838 lines) | — | Out of scope | `audits/real_handwriting` |
| Real handwritten addresses, Tesseract `vie` | 100% wrong | — | Out of scope | `audits/real_handwriting` |
| Real handwritten addresses, Qwen3.5-4B | 23.5% match an exact card (200 lines), 5.1 s per line | ≥ 50% | Missed | `audits/real_handwriting` |
| Raw engine confidence (H1) | Vision gives 1.0 to 99.3% of real lines, right or wrong | — | H1 holds | `audits/real_handwriting` |
| Number + date on real government documents, Vision | Batch 1: number 94.8%, date 93.8%, both 89.1% (193 docs). Batch 2: 89.1%, 92.7%, both 85.5%. Batch 3: 92.1%, 92.6%, both 87.6% (340 docs). Batch 4: 91.8%, 90.0%, both 84.4% (500 docs; scans 81.1%). Batch 5: **77.0%, 77.8%**, both 72.2% (500 docs; scans 87.9%, 89.0%; 81 consolidated texts have no number on page 1). Batch 6: **73.6%, 75.0%**, both 70.8% (500 docs; scans 91.2%, 92.8%; 107 consolidated texts). Batch 7: 90.2%, **84.2%**, both 77.6% (500 docs, 436 scans, only 10 consolidated texts). Batch 8: **81.0%, 82.8%**, both 71.2% (500 docs, 455 scans; 44 laws, 54 Standing Committee resolutions, 20 consolidated texts). Batch 9: **82.0%, 84.0%**, both 73.4% (500 docs, 417 scans; 28 consolidated texts, 30 laws and resolutions). Batch 10: 83.2%, **75.2%**, both **68.6%** (500 docs, 371 scans, both right on 66.6% of scans; 42 laws and resolutions, 10 consolidated texts; older documents, Oct–Dec 2024). Batch 11: 84.0%, **80.0%**, both **75.0%** (500 docs, 439 scans; 47 consolidated texts, number 0.0% on page 1). Batch 12: **84.8%, 84.4%**, both **77.6%** (500 docs, 418 scans; 30 consolidated texts, number 0.0% on page 1; 22 laws and resolutions, date 0.0% on page 1; Feb–Jul 2024). Batch 13: **80.2%, 79.2%**, both **72.0%** (500 docs, 415 scans; 46 consolidated texts, number 0.0% on page 1; 18 laws and resolutions, date 0.0% on page 1; Oct 2023–Feb 2024). Batch 14: **88.4%, 88.4%**, both **83.6%** (500 docs, 444 scans; 25 consolidated texts, number 0.0% on page 1; Jun–Oct 2023) | ≥ 95% each | RETHINK on batches 10, 11, 12 and 13; ITERATE on batch 14; ITERATE on batches 7 and 8 (RETHINK on 5 and 6, ITERATE four times before) | `audits/real_scans` |
| Same, Tesseract `vie` | Both right on 38.3% | — | Not usable alone | `audits/real_scans` |
| Wrong values that pass the format checks | Batch 1: 7 of 179 (upper bound 7.2%). Batch 2: 13 of 178 (upper bound 11.4%). Batch 3: 25 of 323 (upper bound 10.6%). Batch 4: 15 of 423 (upper bound 5.4%). Batch 5: **78 of 439 (upper bound 21.0%)**. Batch 6: **116 of 470 (upper bound 28.2%)**. Batch 7: 39 of 427 (upper bound 11.8%). Batch 8: **53 of 409 (upper bound 16.0%)**. Batch 9: **61 of 428 (upper bound 17.3%)**. Batch 10: **41 of 384 (upper bound 13.6%)**. Batch 11: **68 of 443 (upper bound 18.5%)**. Batch 12: **58 of 446 (upper bound 15.9%)**. Batch 13: **72 of 432 (upper bound 19.9%)**. Batch 14: 43 of 461 (upper bound 11.9%). Mostly title dates in consolidated texts | — | Format checks are not enough | `audits/real_scans` |
| Stricter parser v2 on batch 2 | 4 wrong of 168 accepted, upper bound 5.4% (batch 1 post hoc: 1 of 168 did not replicate) | upper bound ≤ 3% GO, > 5% KILL | **KILL** | `audits/real_scans` |
| v3: year rule + Qwen must agree with Vision (third batch, 340 unseen docs) | 3 wrong of 264 accepted, upper bound **2.9%** (bar 3%, margin 0.1 points); coverage 77.6%; Qwen rejects 30 correct Vision reads | upper bound ≤ 3% GO, > 5% KILL; coverage ≥ 70% | GO, narrowly | `audits/real_scans` |
| v4 (all of Vision's possible readings + Qwen + e-signature date), fourth batch, 500 unseen docs, truth = page (blind adjudication) | 395 accepted (79.0%), **1 wrong**, upper bound 1.2%. The error: "QĐ" output as "QD" (Vision dropped the stroke, the Đ/D tolerance let it agree with Qwen). Scans only 72.4% accepted (PDFs 91.0%). Adjudicator = the agent that built v4, not an independent person | upper bound ≤ 3% GO, > 5% KILL; coverage ≥ 70% | GO | `audits/real_scans` |
| v5 (v4 + keep Đ by code list), fifth batch, 500 unseen docs, no person involved | 328 accepted (**65.6%, coverage bar missed**), 0 wrong, upper bound 0.9%. v5 = v4 on all 500: the Đ rule never fired, so it is still untested out of sample. 81 consolidated texts (VBHN) have no number on page 1; v5 abstains on all. Without them 78.3% (post hoc, does not count). Text-layer PDFs 45.1% accepted | upper bound ≤ 3% GO, > 5% KILL; coverage ≥ 70% | GO on risk, **coverage missed** | `audits/real_scans` |
| v6 (v5 + VBHN number without year + number read from the VBHN authentication block), sixth batch, 500 unseen docs, no person involved | 355 accepted (**71.0%: bar met by 1 point**; 95% interval 66.9–74.8%, so the next batch can miss), 0 wrong, upper bound 0.8%. All 31 extra accepts come from the block; the year rule added none. **Consolidated texts: 31 of 107 accepted (29.0%)**; block not found in 59 text-layer VBHN (21 of them hold the phrase in another layout, seen post hoc), 9 VBHN are scans with no path. Text-layer PDFs 46.5%. Reader = the agent that built v6 | upper bound ≤ 3% GO, > 5% KILL; coverage ≥ 70% | GO, coverage narrowly | `audits/real_scans` |
| v7 (v6 + looser authentication-block locator), seventh batch, 500 unseen docs, no person involved | 350 accepted (**70.0%: exactly at the bar**; 95% interval 65.8–74.0%), **2 wrong**, upper bound 1.8%; **certificate fails** (p = 0.319). Both errors are handwritten page-1 numbers that Vision and Qwen misread the same way; v5 and v6 make them too. **Only 10 VBHN in the batch** (block found in 5, 4 accepted), so the v7 change (+2 accepts) is barely tested. 436 of 500 are scans, 67.7% accepted. Reader = the agent that built v7 | upper bound ≤ 3% GO, > 5% KILL; coverage ≥ 70% | GO on risk bar, coverage at the bar, **not certified** | `audits/real_scans` |
| v8 (v7 + abstain when two number candidates pass + register-order check within the batch), eighth batch, 500 unseen docs, no person involved | 313 accepted (**62.6%: coverage bar missed by 7.4 points**; 95% interval 58.2–66.9%), 0 wrong, upper bound 1.0%, certified (p = 0.043). **v7 on the same batch: 318, 0 wrong**: the two new rules caught 0 errors and cost 5 correct accepts. Rule A never fired. **Rule B dropped 5 correct provincial decisions** ("48–53/2025/QĐ-UBND" from different provinces, grouped as one register by their shared tail): a design fault. Post hoc: 44 laws (0 accepted), 54 NQ-UBTVQH15 (7; Vision reads "15" as "1S"/"IS"), 20 VBHN (1). Scans 60.0% accepted. Reader = the agent that built v8 | upper bound ≤ 3% GO, > 5% KILL; coverage ≥ 70% | GO on risk, certified, **coverage missed** | `audits/real_scans` |
| v9 (v8 + date from the law's closing sentence on the last page + look-alike tail merge + rule B scoped away from local and "QH" tails), ninth batch, 500 unseen docs, no person involved | 362 accepted (72.4%, bar met; 95% interval 68.3–76.3%), **1 wrong**, upper bound 1.3%; **certificate fails** (p = 0.122; one error needs ≥ 388 accepts). The error: handwritten "02/2025/TT-BTTTT" read as "62" by both engines; rule B cannot catch it (its neighbour "01" carries the same date); v5–v8 make it too. **v8 on the same batch: 327 (65.4%, would have missed)**. Post hoc: 35 gains, 0 wrong (closing sentence 21, block 19); 0 losses. Laws and resolutions 20 of 30, VBHN 19 of 28. Scans 70.5%. Reader = the agent that built v9 | upper bound ≤ 3% GO, > 5% KILL; coverage ≥ 70% | GO on risk, coverage met, **not certified** | `audits/real_scans` |
| v10 (v9 + a third reader: Gemma 4 E4B reads a crop of the number line; page-1 and last-page accepts kept only if its leading number agrees), tenth batch, 500 unseen docs, no person involved | 324 accepted (**64.8%: coverage bar missed by 5.2 points**; 95% interval 60.5–68.9%), 0 wrong, upper bound 0.9%, certified (p = 0.039). **v9 on the same batch: 326 (65.2%), also missed**: the miss was pre-registered as a risk and is v9's, not the new rule's. **Rule G removed 2 correct accepts and caught 0 errors: the batch had no shared handwritten misread, so the third reader is still untested out of sample.** In-sample Gemma makes one of the three known misreads ("2615" → 2645). Post hoc: laws and resolutions 13 of 42, VBHN 4 of 10, everything else 68.5%; scans 60.1%. Gemma takes 6–9 s per crop and 9.7 GB on a 16 GB machine. Reader = the agent that built v10 | upper bound ≤ 3% GO, > 5% KILL; coverage ≥ 70% | GO on risk, certified, **coverage missed** | `audits/real_scans` |
| v11 (v10 + five places to read the date or number: capital "SỐ:", Prime Minister's letters without a year, 45-day e-signature window for two-digit days, Standing Committee closing sentence, damaged date line checked by Qwen), eleventh batch, 500 unseen docs, no person involved | 399 accepted (79.8%, bar met; 95% interval 76.1–83.1%), **1 wrong**, upper bound 1.2%, **certified only narrowly** (p = 0.091; one error needs ≥ 388 accepts, margin 11). The error: "TT-BGDĐT" output as "BGDDT", **both engines dropped the stroke**; Gemma kept it, but rule G compares only the leading number; v9 and v10 make it too. **The first scoring was wrong** (v11 = v10, 362, 0 gains): Gemma had read only v9's crops, and both the crop lister and the guard missed reads that rule G had vetoed for want of a Gemma read; fixed and rescored, no rule changed, but the rerun was prompted by an implausible number. Rule B caught its first error out of sample (handwritten 1221 read as 122). Gains 37, 0 wrong; losses 0. **VBHN 25 of 47 (53.2%)**. In-sample the gain was 11.8 points, here 7.4. Reader = the agent that built v11 | upper bound ≤ 3% GO, > 5% KILL; coverage ≥ 70% | GO on risk, coverage met, certified narrowly | `audits/real_scans` |
| v12 (v11 + rule H: drop an accept when Gemma writes Đ where the accept has D, or when one D away from a known issuer code; and a check that every page-1 accept has a Gemma read before rule G), twelfth batch, 500 unseen docs, no person involved | 387 accepted (77.4%, bar met; 95% interval 73.5–80.8%), **1 wrong**, upper bound 1.2%, **not certified** (p = 0.100; one error needs ≥ 388 accepts: **short by one accept**). The error is the kind PREREG v12 named in advance: handwritten "337/QĐ-BTC" **read as 357 by Vision, Qwen and Gemma alike**, a misread all three readers share; the page-2 appendix line, the listing and the file name say 337. **Rule H fired 0 times**: the batch had no dropped Đ, so H is still untested out of sample. **v12 = v11 on every document** (387, the same error). Rule G removed 3 correct accepts and caught 0; rule B removed 0. **VBHN 16 of 30 (53.3%)**. Adjudication found 4 listing faults and no misread besides 337. In-sample (batches 1–11) H cost 0 of 3,559 correct accepts. Reader = the agent that built v12 | upper bound ≤ 3% GO, > 5% KILL; coverage ≥ 70%; certificate α = 1%, δ = 0.1 | GO on risk, coverage met, **not certified** | `audits/real_scans` |
| v13 (v12 + rule R: drop an accept when a later page writes the document's own number with the same tail and date but another leading number, e.g. the appendix line "Kèm theo Quyết định số …"), thirteenth batch, 500 unseen docs, no person involved | 359 accepted (71.8%, bar met; 95% interval 67.7–75.6%, **so the next batch can miss**), 0 wrong, upper bound 0.8%, certified (p = 0.027). **The batch had no misread shared by the readers, so R caught nothing: it is still untested out of sample on the error it was written for.** **R removed 1 accept, a correct one**: id 1335 (1676/QĐ-TTg, 89 pages), whose handwritten number is repeated on the appendix pages, where Vision read it as 116, 67, 18, 17 and 167, never 1676; R trusts Vision's read of the mention. R checked 71 of 360 accepts (19.7%). v12 and v11 on the same batch: 360 accepted, 0 wrong, certified. Rule G removed 6 correct accepts and caught 0; rule B removed 1 correct; **rule H fired 0 times again** (still untested). **VBHN 21 of 46 (45.7%)**. Scans 71.8%. Adjudication found 3 listing faults and no misread. In-sample, all 12 earlier batches (9–11 added after the freeze, as PREREG v13 promised; R unchanged): R removes 9 accepts, 1 wrong (1042) and **8 correct (0.2% of 3,946)**; on batches 9–11 alone it removed 2 correct (ids 859 and 173) and caught 0 errors; of 8 earlier wrong reads with full text it removes 2. R was fitted twice to 1042. Reader = the agent that built v13 | upper bound ≤ 3% GO, > 5% KILL; coverage ≥ 70%; certificate α = 1%, δ = 0.1 | GO on risk, coverage met, certified; **R untested on a real error out of sample and cost 1 correct accept** | `audits/real_scans` |
| v13 again, unchanged, on a fourteenth batch (500 unseen docs, pre-registered before download; git shows the order) | **v13 did not repeat: 1 wrong accept, not certified.** 382 accepted (76.4%, bar met; 95% interval 72.5–79.9%), upper bound 1.2%; certificate p = 0.105 against 0.1 (**one error needs ≥ 388 accepts: six short**). **The error is not a misread**: id 2038 is a file holding two documents. Page 1 is a cover letter, 3269/BNG-VP, read correctly by everyone; pages 2–6 are the consolidated text it forwards, whose block on the last page prints **02/VBHN-BNG**, the number in the listing and the file name. The system files the letter's number (rule R sees no conflict, because the letter never gives 02). The accept came through the damaged-date-line path added in v11, its first error; v11 and v12 make it too (383 accepted, 1 wrong, p = 0.104). **A call by the agent that built v13:** PREREG did not foresee a file with two documents. Batches 12–13 changed the truth only for listing faults, and this listing is right, so the accept is scored wrong. Read literally ("what the page shows becomes the truth"), it would be right: **0 wrong of 382, p = 0.022, certified, "v13 repeats".** The worse scoring is the headline; the other is reported here. Neither pre-registered trigger for two verdicts fired: both second readers agreed with the first read. **R again met no shared misread and removed 1 accept, a correct one** (id 2166, 39/2023/TT-BTC: the appendix on page 4 prints "kèm theo Thông tư số 38/2023/TT-BTC" with the same day: the document contradicts itself, a slip by the issuer; page 1 and the listing say 39). R could check 51 of 383 accepts. Rule G removed 10 correct accepts and caught 0; B removed 4 correct; **H fired 0 times, the third batch in a row.** VBHN 11 of 25 (44.0%). Reader = the agent that built v13; second readers are Claude too | upper bound ≤ 3% GO, > 5% KILL; coverage ≥ 70%; certificate α = 1%, δ = 0.1 | GO on risk, coverage met, **not certified; failure to repeat** | `audits/real_scans` |
| Second reader of the truth (pre-registered: 184 pages re-read blind by two fresh Sonnet subagents; each disagreement read by a fresh Opus subagent; two of three reads decide) | **Batch 12 has two verdicts because of one page (id 1042).** Second and third reads give 357 from page 1; the appendix line on page 2, the listing and the file name say 337. **By the pre-registered rule: 0 wrong of 387, p = 0.020, certified. By the original truth: 1 wrong, p = 0.100, not certified.** Both new readers saw page 1 only, and the rule favours the system here, so neither verdict is claimed alone. **All readers are Claude**: no bound for a misread they share. **The first third read was thrown out** (its prompt leaked the second reader's answer for batch 10 id 1060); the redo was written into PREREG before it ran, used three separate readers, and gave the same three reads. The redo dropped two instruction lines about block and last-page images, which these items do not have; PREREG did not list that change. **Rules and results were committed together, so git does not prove the rules came first.** Second read: 181 of 184 equal to the scoring truth (spot checks 148 of 150, Wilson 95% 95.3–99.6%); equal to the first reader on 172 of 173 (96.8–99.9%). Truth corrections under the rule: 2 (1042; batch 4 id 353, a Cyrillic "Р" in the listing, no verdict moves). Batch 10 id 1060 stays 37. Negative control 0 of 184 | two of three reads decide the page; rescore, report both verdicts | **Batch 12 verdict depends on the rule: certified or not**; all others unchanged | `audits/real_scans/PREREG.md` |
| PDF file name as a check that reads no image (descriptive, in-sample) | **The file name is close to a copy of the answer key**: its first number equals the listing's on 4,855 of 4,869 documents of batches 4–13 (99.7%), and the listing is the truth used in scoring. A rule that rejects reads that differ from it would use the answer key, so a certificate for that rule would say little about reading the page. Over 3,517 primary accepts of batches 4–13 whose file name starts with digits, the file name differs from the accept on 13: **all 4 wrong accepts with a wrong leading number** (2645, 249, 62, 357) and **9 accepts scored right** (3 file names start with a year, 6 others). It cannot see the 2 Đ/D errors. Counted with batch 12 id 1042 = 337; with 357 it is 3 and 10 | — | **Not used as a rule for a certified version**; useful only to flag pages for checking | `audits/real_scans/filename_check.py` |
| In-sample tables reproduce from disk | **No, for v11 on batches 3–8**: rescored on 2026-11-30, v11 accepts 76 fewer than its own pre-registration claims (batch 4: 81.4% vs 85.2%; batch 7: 74.0% vs 78.4%; batch 8: 67.8% vs 72.6%). The last-page and block reads that script used lived in a session scratchpad, since cleared; PREREG v11 says they were merged into each batch's files, true only for batches 9–10. Batches 2–6 also lack `qwen_auth7.jsonl`. Out-of-sample results (batches 9–12) have all their inputs | every in-sample number reproducible | **Not met**; batch 11 and 12 results unaffected | `audits/real_scans/PREREG.md` |
| Pre-registered results reproduce from frozen code (`rescore.py run all`: each version's code at its pre-registration commit, incl. `src/document_intake`, on a copy-on-write clone of the batch) | **Yes, 12 of 12 batches (3–14)**: accepted and wrong counts equal the RESULTS claims, and an independent recount of the per-document records agrees. Batches 1–2 not covered (scoring written after the run). Truth = adjudication on disk today, so batch 12 is scored by the original truth (1 wrong), not the second reader's rule. Does not fix the v11 in-sample gap above: those inputs are gone | claim = frozen code = recount | **Met** | `audits/real_scans/records/SUMMARY.md` |
| Learned acceptor (logistic score + Learn-then-Test threshold, leave-one-batch-out, batches 3–14; descriptive, **in-sample**: features were chosen after seeing these batches) | **Does not hold 1%: certified on 5 of 12 batches (5, 6, 8, 10, 13), 18 wrong accepts in total.** Worst: batch 12, 417 accepted, **6 wrong**; batch 9, 3 wrong; batch 14, 3 wrong (v13: 1). Batch 4: threshold too strict, 118 of 500 accepted (v13: 405). Coverage when it works is +1 to +3 points over v13 (batch 13: 75.2% vs 71.8%). v13's 0-wrong rows on batches 3–12 are in-sample too | wrong rate ≤ 1% with p ≤ 0.1 on held-out batches | **Not met**; scores do not separate right from wrong reads well enough; **dropped 2026-12-15, v13 kept** | `audits/real_scans/ACCEPTOR.md` |
| Learned acceptor v2: boosted trees (depth 2, 120 rounds) + 11 reader-disagreement features, same leave-one-batch-out, batches 3–14; descriptive, in-sample | **Worse.** Boosted trees: certified on 3 of 12 (3, 5, 13); **abstain on every document in 3 batches (4, 6, 8)**; 7 wrong on batch 14, 5 on batch 12. Logistic with the new features: certified on 2 of 12 (10, 13); 0 accepts on batches 4 and 8; 7 wrong on batch 14. Batch 14 got worse with more features (3 → 7 wrong). The calibration step cannot find a safe threshold on most batches | wrong rate ≤ 1%, p ≤ 0.1, on held-out batches | **Not met**; a stronger model and disagreement features do not fix it; **dropped, v13 kept** | `audits/real_scans/ACCEPTOR.md` |
| Two engines making the same error | "2223"→"2023" (Vision and full-resolution Qwen), "142"→"1H2", "ngày21" → day 2 (both); batch 4: "QĐ" → "QD" let through by the Đ/D tolerance; **batch 7: handwritten "2615" → 2645 and "2491" → 249, both engines, both accepted**; **batch 9: handwritten "02" → "62" (TT-BTTTT), both engines, accepted**: agreement is not independence. A third model family does not fully fix it: **in-sample, Gemma 4 reads "2615" as 2645 too**; batch 10 had no shared misread to test it on. **Batch 11: "BGDĐT" → "BGDDT" by both engines, accepted**: the Đ/D merge only acts when the engines disagree. **Batch 12: handwritten "337" → 357 by Vision, Qwen and Gemma, accepted**: the first out-of-sample misread shared by all three readers, so the third reader does not remove this risk. Batch 13: no shared misread among the accepts. Batch 14: none either (its one wrong accept is not a misread) | — | **Still the main risk** (2 accepted errors in batch 7, 0 in batch 8, 1 in batch 9, 0 in batch 10, 1 in batch 11, 1 in batch 12, 0 in batch 13, 0 in batch 14; v8's register check could not catch the batch-9 one) | `audits/real_scans` |
| The listing as ground truth | All 3 v3 "errors" are listing faults (wrong PDF, a date that differs from the page, a Cyrillic letter): 3 of 264 accepted (1.1%). Found after scoring. Batch 4: 1 more (listing 21/08, page 11/08) among 409 report-only accepts; 2 of 100 spot-checked entries carry a Cyrillic "Р". Batch 5: 1 of 328 accepts (listing "QD-UBND", page "QĐ-UBND"). Batch 6: 0 of 355. Batch 7: 2 of 350 ("UBTVVQH15" for "UBTVQH15"; "01/VBHN" where the page prints "1"). Batch 8: 1 of 313 (listing "TT-BNNMT", page "TT-BTNMT"). Batch 9: 2 of 362 (listing "VPCP-VN", page "VPCP-CN"; listing 31/12, page 30/12). Batch 10: 0 of 324. Batch 11: 1 of 399 (listing 26/09, page 27/09). Batch 12: 4 of 387 (three leading zeros the page does not print: "08", "05", "01" for "8", "5", "1"; one "TB_VPCP" with an underscore). Batch 13: 3 of 359 (listing "30/2024/TT-BGDĐT", page 2023; listing "9/VBHN-BTNMT", page "09", written the other way round here until 2026-12-02; listing 08/11, page 09/11). Batch 14: 1 of 382 (listing "NQ-HDND", page "NQ-HĐND"); a second difference (id 2038) is not a listing fault but a wrong accept | — | Side A is not exact | `audits/real_scans` |
| Red dropout, cost on page 1 | Batch 1: 0 points. Batch 2: −1.6. Batch 3: −1.4. Batch 4: +0.4. Batch 5: −0.4. Batch 6: −0.6. Batch 7: 0. Batch 8: −0.4. Batch 9: 0. Batch 10: +1.2. Batch 11: +1.8. Batch 12: −0.2. Batch 13: 0 (title 34 → 34 of 46). Batch 14: +0.4. **But the signer title under the seal is read less often after dropout on batch 10 (83 → 80 of 97), batch 11 (48 → 44 of 56) batch 12 (38 → 37 of 59) and batch 14 (31 → 27 of 37)**, which §2 counts as KILL | ≤ 1 GO, > 2 KILL; title read must not fall | Mixed: GO on 8 of 14 batches, between bars on 2 and 3, **KILL on 10, 11, 12 and 14** (this row said "GO on 8 of 10" before: it counted batch 10 by the page-1 cost only) | `audits/real_scans` |
| PDF text layer for number and date | Blank in 62% of signed PDFs (filled in after signing); batch 3: blank in 69%, and 1 wrong (the parser cut "VPCP-V.I"); batch 4: no number and date in 57%, 2 wrong; batch 5: both found in only 6.9% (0 wrong); batch 6: 0.8%; batch 7: 18.8% of 64 text-layer PDFs (0 wrong); batch 8: 24.4% of 45 (1 wrong); batch 9: 4.8% of 83 (0 wrong); batch 10: 13.2% of 129 (0 wrong); batch 11: 16.4% of 61 (0 wrong); batch 12: 4.9% of 82 (0 wrong); batch 13: 7.1% of 85 (0 wrong); batch 14: 14.3% of 56 (0 wrong) | — | OCR still needed | `audits/real_scans` |
| Public dataset VBCP-NumDate (tier 1, `dataset/`) | 3,226 documents, metadata and OCR text only. Labels = portal listing for 3,215 (11 adjudicated); full-text PII screen covers 53,068/53,068 pages (4 sparse pages manually reviewed), flags 119 documents; **0 misses in 300-page blinded second-agent review, one-sided 95% upper bound 0.994%; reviewer was AI**; 300-page OCR pilot: 299 readable, 248 genuinely cross-engine, 164 pages prioritized for human review; PP-OCRv6 added as an optional candidate, not benchmarked; human corrections pending; full pass not run; no images released; copyright: Luật SHTT Art. 15(2) excludes normative and administrative documents, checked against the 2026 consolidated text, **no lawyer review**; VBHN not named | — | Tier 1 built locally, not published | `dataset/README.md` |
| Certified risk ≤ 1% | v4 on batch 4 (pre-registered): 395 accepted, 1 wrong, p = 0.094, **narrowly** (one error needs ≥ 388 accepted). Only central-government documents on vanban.chinhphu.vn, 06–08/2026; truth from the listing plus 2 adjudicated pages. Blind spot check (pre-registered): 100 random agreeing docs read from the page, 0 hidden errors, which cannot rule out up to 3.0% hidden. Same agent as reader. v5 on batch 5 (pre-registered, no person involved): 328 accepted, 0 wrong, p = 0.037; spot check 0 of 100 hidden (up to 3.0% possible); 6 of 500 are provincial. v6 on batch 6 (pre-registered, no person involved): 355 accepted, 0 wrong, p = 0.028; spot check 0 of 100 hidden (up to 3.0% possible). **v7 on batch 7 (pre-registered, no person involved): 350 accepted, 2 wrong, p = 0.319, not certified**; with 2 errors certification needs ≥ 531 accepts, so no batch of 500 can pass. v8 on batch 8 (pre-registered, no person involved): 313 accepted, 0 wrong, p = 0.043, certified, but coverage 62.6%; spot check 0 of 101 hidden (up to 2.9% possible). **v9 on batch 9 (pre-registered, no person involved): 362 accepted, 1 wrong, p = 0.122, not certified** (one error needs ≥ 388 accepts); spot check 0 of 140 hidden, every last-page and block accept read (up to 3.0% possible among page-1 accepts). v10 on batch 10 (pre-registered, no person involved): 324 accepted, 0 wrong, p = 0.039, certified, but coverage 64.8%; spot check 0 of 129 hidden, every last-page and block accept read (up to 3.0% possible among page-1 accepts). **v11 on batch 11 (pre-registered, no person involved): 399 accepted, 1 wrong, p = 0.091, certified narrowly**; spot check 0 of 227 hidden (up to 1.8% possible among page-1 accepts). **v12 on batch 12 (pre-registered, no person involved): 387 accepted, 1 wrong, p = 0.100, not certified, one accept short of 388**; spot check 0 of 132 hidden, every last-page, block and damaged-line accept read (up to 3.0% possible among page-1 accepts; handwritten reads were not zoomed because all agreed, batch 11 zoomed them). v13 on batch 13 (pre-registered, no person involved): 359 accepted, 0 wrong, p = 0.027, certified; spot check 0 of 135 hidden, every last-page, block and damaged-line accept read, all 37 handwritten numbers and days re-read zoomed before the listing was opened (up to 3.0% possible among page-1 accepts). **v13 on batch 14 (pre-registered, no person involved): 382 accepted, 1 wrong, p = 0.105, not certified, six accepts short of 388**; spot check 0 of 118 hidden (same limits, all 37 handwritten reads zoomed first). Not commune paperwork, not phone photos, not CCCD | α = 1%, δ = 0.1 | Certified on 7 of 11 batches tested; **failed on batches 7, 9, 12 and 14** (batch 12 passes if id 1042 is 357 as the second-reader rule says; batch 14 passes if its cover letter counts as the document, see its row); batch 11 passed with one error and a margin of 11 accepts, batch 12 failed with one error and a deficit of 1 | `audits/real_scans` |
| Authentication block on scanned consolidated texts (probe, in-sample, not pre-registered) | **Last page only: 46 of 174 (26%)**, because appendices and blank backs follow the block. Walking backwards: 164 of 174 (94%). The 10 unmatched all have a block: 5 depend on Tesseract's layout mode, 4 garbled words, 1 says "XÁC NHẬN". Only 12 of 164 matches checked by eye. **No number or date read or scored; no pipeline change** | — | Locating looks feasible; accuracy unknown | `audits/real_scans/PROBE_scan_block.md` |
| CCCD QR silent errors | 0 of 2,526 decodes, but **synthetic codes only**; decode rate 69.8% under blur | 0 errors | GO (upper bound) | `audits/cccd_qr` |

## Run locally

### Requirements

- Node.js 22 or newer
- npm

### Install and start

```bash
git clone https://github.com/Thundercok/verified-document-intake.git
cd verified-document-intake
npm ci
npm run dev
```

Open [http://localhost:3000](http://localhost:3000).

The development command starts the Express server and mounts Vite middleware. The server listens on `127.0.0.1` by default and uses port `3000`; set `PORT` to change the port. Set `HOST` explicitly only when you intend to expose the workbench to another device on a trusted network. The API has no authentication.

### Verify the build

```bash
npm run lint
npm run build
```

- `npm run lint` runs the TypeScript compiler without emitting files.
- `npm run build` creates the production frontend in `dist/`.
- `npm start` serves the production build after it has been built.

Run `npm test` to execute the verifier and API contract tests. The CI workflow runs type-checking, these tests and a production build on Node.js 22, plus two Python test jobs (see [Development checks](#development-checks)).

### API smoke checks

With the server running:

```bash
curl http://localhost:3000/api/health
curl http://localhost:3000/api/overview
```

Example deterministic text-cleanup request:

```bash
curl -X POST http://localhost:3000/api/verify \
  -H 'Content-Type: application/json' \
  -d '{"kind":"pdf_text","payload":{"text":"Example copied PDF text"}}'
```

## How the repository is organized

```text
.
├── .github/workflows/       # CI: type-check, tests and build; training and audit-script pytest
├── audits/                  # Pre-registered protocols, results, and benchmark artifacts
├── dataset/                 # VBCP-NumDate metadata and OCR-text artifacts
├── docs/                    # Research plan and developer/privacy guide
├── research_notes/          # Supporting research notes
├── reports/                 # Research reports
├── training/                # Python KIE data prep: CORD/FUNSD → LayoutLMv3 (see training/README.md)
├── src/
│   ├── components/          # Verification, corpus, audit, and coverage UI
│   ├── data/                # Audit and coverage data used by the UI
│   └── lib/verify/          # Deterministic Vietnamese field verifiers
├── server.ts                # Express API and Vite/production server
├── package.json             # Node scripts and dependencies
└── vite.config.ts           # Vite configuration
```

Most audit READMEs give commands for Python and Swift scripts (`run_scans.py`, `screen.py`, `run.py`, `dataset/download.py`, …) that are **not on `main`**: they were left out when the workbench was merged into this history (merge `cba186f`). They are at commit `fd9e934`; each README says so where its commands start. `audits/real_scans/rescore.py` and `acceptor.py` are on `main`.

## Research status and limitations

The research record is intentionally not presented as a clean success story. The real-scan evaluations include both successful and failed certification attempts, coverage shortfalls, shared OCR errors, ground-truth/listing disagreements, and reproducibility limitations.

A few important boundaries:

- The latest real-scan evaluation recorded in the audit summary (batch 14, 2026-12-02) **did not meet the pre-registered certification criterion**. Earlier batches also contain failures; do not generalize a passing batch to all documents.
- Agreement between OCR engines is not proof of correctness: multiple engines have made the same digit or character error.
- Handwriting remains outside the supported target scope after poor measured results.
- Real CCCD QR-card evaluation has not been completed; the reported QR pilot used synthetic payloads.
- The VBCP-NumDate release described by the dataset documentation contains metadata and OCR text, not a validated end-to-end intake dataset with human-corrected labels for every field.
- Results are bounded by the sampled sources, document types, and audit protocols. They are not a production safety or legal-compliance certification.

Start with the source records rather than relying on a headline metric:

- [Real-scan audit overview](audits/real_scans/README.md)
- [Real-scan results](audits/real_scans/RESULTS.md)
- [Real-scan preregistration and protocol](audits/real_scans/PREREG.md)
- [Public dataset documentation](dataset/README.md)
- [OCR benchmark protocol](audits/pii_fulltext/OCR_BENCHMARK_PROTOCOL.md)
- [Research plan](docs/RESEARCH_PLAN.md)

## Privacy and deployment notes

- Do not commit real citizen records, CCCD numbers, birth certificates, or unredacted scans.
- Keep private scans and raw outputs outside version control. The repository's `.gitignore` includes common private-data paths, but **a gitignore rule is not a privacy review**; inspect every file before committing.
- The current app is a local research workbench, not a hardened multi-user service. It binds to loopback by default. Setting `HOST=0.0.0.0` exposes it on all network interfaces; do not do this on an untrusted network because the API has no authentication or authorization.
- The HTML entry point currently loads fonts from Google Fonts, so the browser may make an external request even though the verifier logic runs in the local app.

## Development checks

The GitHub Actions workflow has three jobs. The `build` job runs:

```bash
npm ci --no-audit --no-fund
npm run lint
npm test
npm run build
```

The `training` job runs the KIE data-preparation tests (Python 3.13):

```bash
cd training
pip install -r requirements.txt
python -m pytest -rs
```

The `audit-scripts` job runs the Python tests in `tests/` for `audits/real_scans/acceptor.py` and
`rescore.py`, from the repository root:

```bash
pip install -r audits/real_scans/requirements.txt
python -m pytest -rs tests
```

The `tests/` directory covers core selective-gate, Vietnamese text, amount, date, CCCD, tax-code, and copied-PDF-text contracts. Add regression tests alongside changes to verifier behavior.

## License

MIT. See [LICENSE](LICENSE).
