/**
 * Grounded empirical audit data transcribed directly from:
 * - README.md (Pre-registered real-scans batches 1–14, v3 through v13)
 * - audits/verifier_coverage/RESULTS.md (8 Vietnamese forms x 6 dossier scenarios)
 */

export interface RealScanBatchAudit {
  id: string;
  version: string;
  batch: number;
  docs: number;
  accepted: number;
  coveragePct: number;
  wrong: number;
  upperBoundPct: number;
  pValue: number | null;
  certified: 'certified' | 'narrow' | 'failed' | 'untested';
  verdict: string;
  ruleSummary: string;
  keyFinding: string;
}

/** Certified ("certified" or "narrow") out of the batches whose certificate was tested. */
export function certifiedCount(rows: RealScanBatchAudit[]): { certified: number; tested: number } {
  const tested = rows.filter((r) => r.certified !== 'untested');
  return {
    certified: tested.filter((r) => r.certified === 'certified' || r.certified === 'narrow').length,
    tested: tested.length,
  };
}

export const REAL_SCAN_BATCH_AUDITS: RealScanBatchAudit[] = [
  {
    id: 'v3-b3',
    version: 'v3',
    batch: 3,
    docs: 340,
    accepted: 264,
    coveragePct: 77.6,
    wrong: 3,
    upperBoundPct: 2.9,
    pValue: 0.728,
    // PREREG.md "Third batch (v3)" item 3 pre-registered the certificate for this batch; it failed
    // (records/SUMMARY.md: p = 0.728, certified: no).
    certified: 'failed',
    verdict: 'GO, narrowly; not certified',
    ruleSummary: 'Year rule + Qwen must agree with Apple Vision',
    keyFinding: 'Upper bound 2.9% (margin 0.1pp); Qwen rejects 30 correct Vision reads.',
  },
  {
    id: 'v4-b4',
    version: 'v4',
    batch: 4,
    docs: 500,
    accepted: 395,
    coveragePct: 79.0,
    wrong: 1,
    upperBoundPct: 1.2,
    pValue: 0.094,
    certified: 'narrow',
    verdict: 'GO (certified narrowly)',
    ruleSummary: 'All Vision candidate readings + Qwen + e-signature date',
    keyFinding: '1 error: "QĐ" output as "QD" due to Đ/D tolerance. Scans 72.4%, text PDFs 91.0%.',
  },
  {
    id: 'v5-b5',
    version: 'v5',
    batch: 5,
    docs: 500,
    accepted: 328,
    coveragePct: 65.6,
    wrong: 0,
    upperBoundPct: 0.9,
    pValue: 0.037,
    certified: 'certified',
    verdict: 'GO on risk, coverage missed',
    ruleSummary: 'v4 + preserve Đ via issuer code list',
    keyFinding: '0 errors; 81 consolidated texts (VBHN) lack page-1 number so v5 abstained on all.',
  },
  {
    id: 'v6-b6',
    version: 'v6',
    batch: 6,
    docs: 500,
    accepted: 355,
    coveragePct: 71.0,
    wrong: 0,
    upperBoundPct: 0.8,
    pValue: 0.028,
    certified: 'certified',
    verdict: 'GO, coverage narrowly',
    ruleSummary: 'v5 + VBHN authentication block reader',
    keyFinding: 'All 31 extra accepts came from authentication block; 0 wrong accepts.',
  },
  {
    id: 'v7-b7',
    version: 'v7',
    batch: 7,
    docs: 500,
    accepted: 350,
    coveragePct: 70.0,
    wrong: 2,
    upperBoundPct: 1.8,
    pValue: 0.319,
    certified: 'failed',
    verdict: 'Not certified',
    ruleSummary: 'v6 + looser VBHN authentication-block locator',
    keyFinding: '2 shared handwritten misreads ("2615"->2645, "2491"->249) by both Vision and Qwen.',
  },
  {
    id: 'v8-b8',
    version: 'v8',
    batch: 8,
    docs: 500,
    accepted: 313,
    coveragePct: 62.6,
    wrong: 0,
    upperBoundPct: 1.0,
    pValue: 0.043,
    certified: 'certified',
    verdict: 'Certified, coverage missed',
    ruleSummary: 'v7 + dual-candidate abstain + batch register-order check (Rule B)',
    keyFinding: '0 errors; Rule B dropped 5 correct provincial decisions grouped by shared tail.',
  },
  {
    id: 'v9-b9',
    version: 'v9',
    batch: 9,
    docs: 500,
    accepted: 362,
    coveragePct: 72.4,
    wrong: 1,
    upperBoundPct: 1.3,
    pValue: 0.122,
    certified: 'failed',
    verdict: 'Coverage met, not certified',
    ruleSummary: 'v8 + closing-sentence date on last page + scoped Rule B',
    keyFinding: '+35 accepts over v8; 1 handwritten error ("02/2025/TT-BTTTT" -> 62) by both engines.',
  },
  {
    id: 'v10-b10',
    version: 'v10',
    batch: 10,
    docs: 500,
    accepted: 324,
    coveragePct: 64.8,
    wrong: 0,
    upperBoundPct: 0.9,
    pValue: 0.039,
    certified: 'certified',
    verdict: 'Certified, coverage missed',
    ruleSummary: 'v9 + Gemma 4 E4B third reader on number-line crop (Rule G)',
    keyFinding: '0 errors; older Oct–Dec 2024 batch lowered v9/v10 coverage below 70%.',
  },
  {
    id: 'v11-b11',
    version: 'v11',
    batch: 11,
    docs: 500,
    accepted: 399,
    coveragePct: 79.8,
    wrong: 1,
    upperBoundPct: 1.2,
    pValue: 0.091,
    certified: 'narrow',
    verdict: 'GO, certified narrowly',
    ruleSummary: 'v10 + 5 extra date/number extraction paths (SỐ:, 45-day e-sig window)',
    keyFinding: 'Rule B caught its first real error (1221->122); 1 error ("BGDĐT"->"BGDDT").',
  },
  {
    id: 'v12-b12',
    version: 'v12',
    batch: 12,
    docs: 500,
    accepted: 387,
    coveragePct: 77.4,
    wrong: 1,
    upperBoundPct: 1.2,
    pValue: 0.100,
    certified: 'failed',
    verdict: 'Not certified (1 short of 388)',
    ruleSummary: 'v11 + Rule H (Gemma Đ check & issuer distance guard)',
    keyFinding: 'Handwritten "337/QĐ-BTC" read as 357 by Vision, Qwen, and Gemma alike.',
  },
  {
    id: 'v13-b13',
    version: 'v13',
    batch: 13,
    docs: 500,
    accepted: 359,
    coveragePct: 71.8,
    wrong: 0,
    upperBoundPct: 0.8,
    pValue: 0.027,
    certified: 'certified',
    verdict: 'GO, certified',
    ruleSummary: 'v12 + Rule R (cross-page appendix number consistency check)',
    keyFinding: '0 errors across 359 accepts; Rule R checked 71 accepts (19.7%), dropped 1 correct.',
  },
  {
    id: 'v13-b14',
    version: 'v13 (repeat)',
    batch: 14,
    docs: 500,
    accepted: 382,
    coveragePct: 76.4,
    wrong: 1,
    upperBoundPct: 1.2,
    pValue: 0.105,
    certified: 'failed',
    verdict: 'Not certified (multi-doc PDF)',
    ruleSummary: 'v13 unchanged on unseen batch 14 (Jun–Oct 2023)',
    keyFinding: '1 wrong accept: cover letter 3269/BNG-VP bundled ahead of 02/VBHN-BNG.',
  },
];

export type DossierScenarioId =
  | 'single_form'
  | 'archived_min'
  | 'archived_typical'
  | 'live_scan'
  | 'live_chip'
  | 'gov_db';

export interface ScenarioSummary {
  id: DossierScenarioId;
  label: string;
  description: string;
  conservative: number;
  combined: number;
  liberal: number;
  allTextCombined: number;
  withoutSigningDates: number;
  go: boolean;
}

export const DOSSIER_SCENARIOS: ScenarioSummary[] = [
  {
    id: 'single_form',
    label: 'Single Form Only',
    description: 'Form verified strictly in isolation without accompanying dossier documents.',
    conservative: 16.5,
    combined: 23.3,
    liberal: 69.9,
    allTextCombined: 14.2,
    withoutSigningDates: 26.7,
    go: false,
  },
  {
    id: 'archived_min',
    label: 'Archived (Minimal)',
    description: 'Paper backlog with legally mandated dossier parts and public MST registry.',
    conservative: 31.1,
    combined: 37.9,
    liberal: 73.8,
    allTextCombined: 24.7,
    withoutSigningDates: 43.3,
    go: false,
  },
  {
    id: 'archived_typical',
    label: 'Archived (Typical)',
    description: 'Paper backlog plus customary copies (CCCD / birth certificate in job dossiers).',
    conservative: 38.8,
    combined: 47.6,
    liberal: 76.7,
    allTextCombined: 31.1,
    withoutSigningDates: 54.4,
    go: true,
  },
  {
    id: 'live_scan',
    label: 'Live Counter Scan',
    description: 'Counter intake photographing presented ID card or tax payment notice.',
    conservative: 53.4,
    combined: 64.1,
    liberal: 77.7,
    allTextCombined: 42.9,
    withoutSigningDates: 73.3,
    go: true,
  },
  {
    id: 'live_chip',
    label: 'Live NFC Chip Read',
    description: 'Counter intake reading signed ICAO 9303 CCCD chip (DG13) over NFC.',
    conservative: 53.4,
    combined: 65.0,
    liberal: 77.7,
    allTextCombined: 45.2,
    withoutSigningDates: 74.4,
    go: true,
  },
  {
    id: 'gov_db',
    label: 'Government DB Lookup',
    description: 'Agency with CSDL quốc gia về dân cư or e-invoice XML portal access.',
    conservative: 69.9,
    combined: 76.7,
    liberal: 82.5,
    allTextCombined: 54.3,
    withoutSigningDates: 85.6,
    go: true,
  },
];

export interface FormCoverageRow {
  formId: string;
  title: string;
  procedure: string;
  legalBasis: string;
  textFields: number;
  criticalFields: number;
  coverageByScenario: Record<DossierScenarioId, number>;
}

export const FORM_COVERAGE_ROWS: FormCoverageRow[] = [
  {
    formId: 'cc01_can_cuoc',
    title: 'Mẫu CC01 — Phiếu thu nhận thông tin căn cước',
    procedure: 'Cấp đổi / cấp lại thẻ căn cước',
    legalBasis: 'Luật Căn cước 2023; TT 118/2026/TT-BCA',
    textFields: 30,
    criticalFields: 10,
    coverageByScenario: {
      single_form: 10.0,
      archived_min: 10.0,
      archived_typical: 10.0,
      live_scan: 40.0,
      live_chip: 50.0,
      gov_db: 70.0,
    },
  },
  {
    formId: 'ct01_cu_tru',
    title: 'Mẫu CT01 — Tờ khai thay đổi thông tin cư trú',
    procedure: 'Đăng ký thường trú',
    legalBasis: 'Luật Cư trú 2020; TT 66/2023/TT-BCA',
    textFields: 24,
    criticalFields: 16,
    coverageByScenario: {
      single_form: 0.0,
      archived_min: 6.2,
      archived_typical: 6.2,
      live_scan: 25.0,
      live_chip: 25.0,
      gov_db: 75.0,
    },
  },
  {
    formId: 'giay_nop_tien_nsnn',
    title: 'Mẫu C1-02/NS — Giấy nộp tiền vào NSNN',
    procedure: 'Nộp tiền vào NSNN tại ngân hàng / KBNN',
    legalBasis: 'TT 84/2016/TT-BTC',
    textFields: 35,
    criticalFields: 9,
    coverageByScenario: {
      single_form: 55.6,
      archived_min: 66.7,
      archived_typical: 66.7,
      live_scan: 66.7,
      live_chip: 66.7,
      gov_db: 66.7,
    },
  },
  {
    formId: 'giay_uy_quyen',
    title: 'Giấy / Hợp đồng ủy quyền công chứng',
    procedure: 'Công chứng giấy ủy quyền',
    legalBasis: 'Luật Công chứng 2024 (46/2024/QH15)',
    textFields: 31,
    criticalFields: 22,
    coverageByScenario: {
      single_form: 40.9,
      archived_min: 90.9,
      archived_typical: 90.9,
      live_scan: 90.9,
      live_chip: 90.9,
      gov_db: 90.9,
    },
  },
  {
    formId: 'hoa_don_gtgt',
    title: 'Hóa đơn giá trị gia tăng (GTGT)',
    procedure: 'Lưu trữ / nhập liệu hóa đơn đầu vào',
    legalBasis: 'NĐ 123/2020/NĐ-CP',
    textFields: 22,
    criticalFields: 13,
    coverageByScenario: {
      single_form: 69.2,
      archived_min: 84.6,
      archived_typical: 84.6,
      live_scan: 84.6,
      live_chip: 84.6,
      gov_db: 100.0,
    },
  },
  {
    formId: 'so_yeu_ly_lich',
    title: 'Sơ yếu lý lịch tự thuật',
    procedure: 'Hồ sơ xin việc / tuyển dụng',
    legalBasis: 'Customary hiring dossier',
    textFields: 43,
    criticalFields: 19,
    coverageByScenario: {
      single_form: 0.0,
      archived_min: 0.0,
      archived_typical: 52.6,
      live_scan: 52.6,
      live_chip: 52.6,
      gov_db: 52.6,
    },
  },
  {
    formId: 'tk1_ts_bhxh',
    title: 'Mẫu TK1-TS — Tờ khai tham gia BHXH / BHYT',
    procedure: 'Đăng ký BHXH tự nguyện / BHYT',
    legalBasis: 'QĐ 366/QĐ-BHXH 2026',
    textFields: 19,
    criticalFields: 6,
    coverageByScenario: {
      single_form: 0.0,
      archived_min: 0.0,
      archived_typical: 0.0,
      live_scan: 66.7,
      live_chip: 66.7,
      gov_db: 66.7,
    },
  },
  {
    formId: 'to_khai_xac_nhan_hon_nhan',
    title: 'Tờ khai cấp Giấy xác nhận tình trạng hôn nhân',
    procedure: 'Cấp Giấy xác nhận tình trạng hôn nhân',
    legalBasis: 'NĐ 123/2015/NĐ-CP; TT 04/2020/TT-BTP',
    textFields: 15,
    criticalFields: 8,
    coverageByScenario: {
      single_form: 0.0,
      archived_min: 0.0,
      archived_typical: 0.0,
      live_scan: 87.5,
      live_chip: 87.5,
      gov_db: 87.5,
    },
  },
];

export interface FieldTypeCoverage {
  fieldType: string;
  fields: number;
  coverageByScenario: Record<DossierScenarioId, number>;
}

export const FIELD_TYPE_COVERAGE: FieldTypeCoverage[] = [
  {
    fieldType: 'tax_code',
    fields: 3,
    coverageByScenario: { single_form: 100, archived_min: 100, archived_typical: 100, live_scan: 100, live_chip: 100, gov_db: 100 },
  },
  {
    fieldType: 'money_words',
    fields: 2,
    coverageByScenario: { single_form: 100, archived_min: 100, archived_typical: 100, live_scan: 100, live_chip: 100, gov_db: 100 },
  },
  {
    fieldType: 'money_number',
    fields: 11,
    coverageByScenario: { single_form: 81.8, archived_min: 81.8, archived_typical: 81.8, live_scan: 81.8, live_chip: 81.8, gov_db: 81.8 },
  },
  {
    fieldType: 'year',
    fields: 6,
    coverageByScenario: { single_form: 50.0, archived_min: 50.0, archived_typical: 83.3, live_scan: 83.3, live_chip: 83.3, gov_db: 83.3 },
  },
  {
    fieldType: 'person_name',
    fields: 23,
    coverageByScenario: { single_form: 26.1, archived_min: 39.1, archived_typical: 52.2, live_scan: 73.9, live_chip: 78.3, gov_db: 91.3 },
  },
  {
    fieldType: 'id_number',
    fields: 14,
    coverageByScenario: { single_form: 7.1, archived_min: 28.6, archived_typical: 35.7, live_scan: 64.3, live_chip: 64.3, gov_db: 100.0 },
  },
  {
    fieldType: 'address',
    fields: 17,
    coverageByScenario: { single_form: 0.0, archived_min: 35.3, archived_typical: 47.1, live_scan: 70.6, live_chip: 70.6, gov_db: 76.5 },
  },
  {
    fieldType: 'date',
    fields: 27,
    coverageByScenario: { single_form: 0.0, archived_min: 11.1, archived_typical: 18.5, live_scan: 33.3, live_chip: 33.3, gov_db: 44.4 },
  },
];

export const VERIFIER_CONTRIBUTIONS = [
  { verifier: 'V_ARITHMETIC', fields: 10, role: 'Invoice line-item & tax subtotal sum checks' },
  { verifier: 'V_CCCD_CROSS', fields: 9, role: 'CCCD prefix cross-check with birth year, sex & province' },
  { verifier: 'V_REPEAT', fields: 6, role: 'Exact repetition across clauses on the same form' },
  { verifier: 'V_SURNAME', fields: 6, role: 'Vietnamese surname & given-name diacritic near-miss guard' },
  { verifier: 'V_CLOSED_SET', fields: 5, role: 'Closed vocabulary fields (sex, nationality, tax rate)' },
  { verifier: 'V_DIGITS_WORDS', fields: 4, role: 'Digits vs Vietnamese "bằng chữ" currency equivalence' },
  { verifier: 'V_MST_CHECKSUM', fields: 3, role: 'Mod-11 weighted checksum on 10/13-digit tax codes' },
  { verifier: 'V_CCCD_PROVINCE', fields: 2, role: 'Pre-2025 CCCD code mapped to 34 post-2025 provinces' },
  { verifier: 'V_NUMBER_GRAMMAR', fields: 2, role: 'Strict Vietnamese number-word grammar validation' },
  { verifier: 'V_GAZETTEER', fields: 1, role: 'Administrative province & era classification' },
];
