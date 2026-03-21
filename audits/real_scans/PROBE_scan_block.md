# Probe: authentication block on scanned consolidated texts (VBHN)

Date: 2026-12-11. **Exploratory, in-sample, not pre-registered.** No pipeline rule changed.

## Question

v7 finds the "XÁC THỰC VĂN BẢN HỢP NHẤT" block through the PDF text layer, so scans get no path.
Can local OCR find the block on them?

## Set

174 VBHN PDFs from batches 1–14 with no block in the text layer and under 50 text characters on
the last three pages.

## Method

Render at 200 dpi, Tesseract `vie`, `--psm 6`, `AUTH7_RE` on folded text (the v7 pattern, unchanged).

| Step | Script | Found | Total found |
|---|---|---|---|
| Last page only | `probe_scan_last.py` | 46 | 46 of 174 (26%) |
| Backwards from the second-last page, stop at first match | `probe_scan_back.py` | 118 of 128 | **164 of 174 (94%)** |

- The block is usually not on the last page: appendices, forms, blank backs follow it.
- For the 118 backwards matches it sits a median 7 pages before the last page, at most 152.
- The backwards walk OCR'd 2,004 pages.

## The 10 unmatched

`probe_scan_unmatched.py` OCRs all their pages with `--psm 3`. All 10 have a signature block (seen by eye).

| Cause | n | Documents |
|---|---|---|
| Matches under `--psm 3`, not under `--psm 6` | 5 | vbcp3_329, vbcp5_24, vbcp8_86, vbcp11_34, vbcp13_1148 |
| OCR garbles "HỢP NHẤT" | 4 | vbcp3_312, vbcp3_317, vbcp3_339, vbcp13_1309 |
| Block says "XÁC NHẬN", not "XÁC THỰC" | 1 | vbcp11_403 |

## Limits

- Only 12 of the 164 matches were checked by eye (4 last-page, 8 backwards); all 12 were real blocks.
- Finding the block is not reading it. **No number or date was extracted or scored.**
- "All 174 have a block" is not shown: 152 matches were not looked at.
- A fix for the 10 would be fitted to these 10. Any change needs a fresh batch.
- The eyeball reader is the agent that wrote the probe.

Outputs (PNG, JSON) stay in `audits/real_scans/work/`, which git ignores.
