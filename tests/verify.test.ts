import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { parseVbcpJsonl } from '../src/lib/dataset/vbcpJsonl';

import {
  Verdict,
  checkAmount,
  checkMst,
  clean,
  cleanCopiedText,
  compareAddresses,
  compareDates,
  compareNames,
  evaluateSelectiveGate,
  match,
  mismatch,
  parseAmountDigits,
  parseCccd,
  parseDate,
  parseNumberWords,
  undetermined,
} from '../src/lib/verify/index';

test('selective gate accepts only when every executed check matches', () => {
  assert.equal(evaluateSelectiveGate([]).action, 'ABSTAIN');
  assert.equal(evaluateSelectiveGate([match('A'), match('B')]).action, 'ACCEPT');
  assert.equal(evaluateSelectiveGate([match('A'), mismatch('B')]).action, 'ABSTAIN');
  assert.equal(evaluateSelectiveGate([match('A'), undetermined('B')]).action, 'ABSTAIN');
});

test('text normalization preserves Vietnamese tone distinctions', () => {
  assert.equal(clean('  NGUYỄN   Văn Hòa! '), 'nguyễn văn hòa');
  assert.equal(compareNames('Nguyễn Văn Hòa', 'NGUYỄN VĂN HÒA').verdict, Verdict.MATCH);
  assert.equal(compareNames('Trần Thị Thúy', 'Trân Thị Thúy').verdict, Verdict.MISMATCH);
});

test('Vietnamese number words and grouped VND amounts agree', () => {
  const words = 'Mười hai triệu bốn trăm năm mươi nghìn đồng chẵn';
  assert.equal(parseAmountDigits('12.450.000 đ'), 12_450_000);
  assert.equal(parseNumberWords(words), 12_450_000);
  assert.equal(checkAmount('12.450.000 đ', words).verdict, Verdict.MATCH);
});

test('date parser compares complete dates and abstains on partial dates', () => {
  assert.deepEqual(parseDate('15/05/2026'), {
    year: 2026,
    month: 5,
    day: 15,
    formatted: '15/05/2026',
  });
  assert.equal(compareDates('15/05/2026', '15/05/2026').verdict, Verdict.MATCH);
  assert.equal(compareDates('15/05/2026', '05/15/2026').verdict, Verdict.MISMATCH);
  assert.equal(compareDates('05/2026', '2026').verdict, Verdict.UNDETERMINED);
});

test('CCCD parsing derives province and birth year from a valid 12-digit number', () => {
  const parsed = parseCccd('074092004812');
  assert.equal(parsed.provinceCode, '074');
  assert.equal(parsed.birthYear, 1992);
  assert.equal(parsed.sex, 'nam');
  assert.equal(parsed.post2025Province, 'hồ chí minh');
});

test('tax-code checksum validation recognizes the documented example', () => {
  assert.equal(checkMst('0100109106').check.verdict, Verdict.MATCH);
  assert.equal(checkMst('0100109107').check.verdict, Verdict.MISMATCH);
});

test('copied PDF text cleanup joins wrapped words and expands ligatures', () => {
  const result = cleanCopiedText('inter-\nnational\n\n1. ofﬁce');
  assert.equal(result.cleaned, 'international\n\n1. office');
  assert.equal(result.joins, 1);
  assert.equal(result.ligaturesReplaced, 1);
});

test('copied legal text keeps đ) items, nested points, + bullets and article headings on their own lines', () => {
  const items = cleanCopiedText('Gồm:\na) Một;\nđ) Năm;\n+ Ý phụ\n1.1. Mục con\n1.2. Mục con hai');
  assert.equal(items.cleaned, 'Gồm:\na) Một;\nđ) Năm;\n+ Ý phụ\n1.1. Mục con\n1.2. Mục con hai');
  const articles = cleanCopiedText(
    'Chương I\nĐiều 1. Phạm vi điều chỉnh\nNghị định này quy định\nchi tiết theo quy định tại\nĐiều 5 Luật này.\nĐiều 2. Đối tượng',
  );
  assert.equal(
    articles.cleaned,
    'Chương I\nĐiều 1. Phạm vi điều chỉnh Nghị định này quy định chi tiết theo quy định tại Điều 5 Luật này.\nĐiều 2. Đối tượng',
  );
});

test('an unreadable date says how to write it', () => {
  const iso = compareDates('2024-03-05', '05/03/2024');
  assert.equal(iso.verdict, 'mismatch');
  assert.match(iso.detail, /year-first.*dd\/mm\/yyyy/);
  assert.match(compareDates('05/03/24', '05/03/2024').detail, /two-digit year/);
  assert.match(compareDates('hôm qua', '05/03/2024').detail, /dd\/mm\/yyyy or 'ngày … tháng … năm …'/);
  assert.equal(compareDates('Số 12/3/45 ngày 5 tháng 3 năm 2024', '05/03/2024').verdict, 'match');
});

test('a 9-digit CMND typed as CCCD is named as such', () => {
  assert.throws(() => parseCccd('025 123 456'), /old CMND/);
});


const validVbcpDocument = {
  doc_id: 'vbcp-test-0001',
  batch: 1,
  doc_type: 'NQ',
  pages: 2,
  pdf_bytes: 12345,
  pdf_sha256: 'a'.repeat(64),
  scan: false,
  seal_on_last_page: true,
  header_red_share: 0.01,
  last_page_red_share: 0.02,
  label: { date: '2026-11-24', number: '406/NQ-CP', source: 'listing' },
  listing: { date: '2026-11-24', number: '406/NQ-CP' },
  listing_number_normalized: '406/NQ-CP',
  text_layer: { date: '2026-11-24', number: '406/NQ-CP' },
  gates: {
    v4: { date: '2026-11-24', number: '406/NQ-CP', stage: 1, ok_page: true, ok_listing: true },
  },
  url: 'https://example.gov.vn/document.pdf',
};

test('number-word parser rejects inherited JavaScript object properties', () => {
  for (const token of ['constructor', 'toString', 'valueOf', '__proto__']) {
    assert.throws(() => parseNumberWords(token), /not number words/);
  }
  assert.throws(() => parseNumberWords('mười constructor'), /not number words/);
});

test('VBCP JSONL parser accepts valid records and CRLF line endings', () => {
  const second = { ...validVbcpDocument, doc_id: 'vbcp-test-0002' };
  const parsed = parseVbcpJsonl(
    [validVbcpDocument, second].map((doc) => JSON.stringify(doc)).join('\r\n'),
    'fixture.jsonl',
  );
  assert.deepEqual(parsed.map((doc) => doc.doc_id), ['vbcp-test-0001', 'vbcp-test-0002']);
});

test('VBCP JSONL parser reports malformed JSON with source and line number', () => {
  const input = [JSON.stringify(validVbcpDocument), '{bad json'].join('\n');
  assert.throws(
    () => parseVbcpJsonl(input, 'fixture.jsonl'),
    /fixture\.jsonl:2: invalid JSON/,
  );
});

test('VBCP JSONL parser rejects invalid records and duplicate document IDs', () => {
  const invalid = { ...validVbcpDocument, pdf_sha256: 'not-a-hash' };
  assert.throws(
    () => parseVbcpJsonl(JSON.stringify(invalid), 'fixture.jsonl'),
    /fixture\.jsonl:1: invalid VBCP-NumDate record: pdf_sha256/,
  );

  const duplicate = [validVbcpDocument, validVbcpDocument]
    .map((doc) => JSON.stringify(doc))
    .join('\n');
  assert.throws(
    () => parseVbcpJsonl(duplicate, 'fixture.jsonl'),
    /fixture\.jsonl:2: duplicate doc_id "vbcp-test-0001" \(first seen on line 1\)/,
  );
});


test('committed VBCP-NumDate corpus passes strict schema and uniqueness validation', () => {
  const raw = readFileSync('dataset/vbcp-numdate/documents.jsonl', 'utf8');
  const documents = parseVbcpJsonl(raw, 'dataset/vbcp-numdate/documents.jsonl');
  const uniqueIds = new Set(documents.map((document) => document.doc_id));

  assert.ok(documents.length > 0, 'the committed corpus should not be empty');
  assert.equal(uniqueIds.size, documents.length, 'every document ID should be unique');
});

test('amounts beyond exact float range are rejected, never matched after rounding', async () => {
  const { numberToWords } = await import('../src/lib/verify/index');
  // 9007199254740993 rounds to 9007199254740992; the two used to compare equal.
  const words2pow53 =
    'chín triệu không trăm linh bảy nghìn một trăm chín mươi chín tỷ hai trăm năm mươi tư triệu bảy trăm bốn mươi nghìn chín trăm chín mươi hai';
  const check = checkAmount('9007199254740993', words2pow53);
  assert.equal(check.verdict, Verdict.MISMATCH);
  assert.throws(() => parseAmountDigits('9.007.199.254.740.993'), /too large/);
  assert.throws(() => parseNumberWords('mười triệu tỷ'), /too large/);
  assert.throws(() => numberToWords(2 ** 53), /safe integer/);
  assert.equal(numberToWords(Number.MAX_SAFE_INTEGER).split(' ')[0], 'chín');
  assert.equal(parseAmountDigits('9007199254740991'), Number.MAX_SAFE_INTEGER);
});

test('object prototype keys are not provinces', async () => {
  const { compareAddresses, parseAddress, resolveProvince } = await import('../src/lib/verify/index');
  for (const name of ['constructor', '__proto__', 'Tỉnh constructor', 'toString']) {
    assert.equal(resolveProvince(name), null, name);
  }
  const fake = 'số 12 Lê Lợi, phường 1, constructor';
  assert.equal(parseAddress(fake).province, null);
  assert.equal(compareAddresses(fake, fake).verdict, Verdict.UNDETERMINED);
  assert.equal(resolveProvince('Thanh Hoá'), 'thanh hóa');
});

test('placeTone moves tone marks in words followed or preceded by punctuation', async () => {
  const { placeTone } = await import('../src/lib/verify/index');
  assert.equal(placeTone('Thanh Hoá, Khánh Hoà.', 'old'), 'Thanh Hóa, Khánh Hòa.');
  assert.equal(placeTone('(Thúy)', 'new'), '(Thuý)');
  assert.equal(placeTone('"hòa"', 'new'), '"hoà"');
});

test('a missing date is UNDETERMINED, not a MISMATCH', async () => {
  const { compareDates, Verdict, parseDate } = await import('../src/lib/verify/index');
  assert.equal(compareDates('15/01/2025', '').verdict, Verdict.UNDETERMINED);
  assert.equal(compareDates('', 'ngày 15 tháng 01 năm 2025').verdict, Verdict.UNDETERMINED);
  assert.equal(compareDates('  ', '  ').verdict, Verdict.UNDETERMINED);
  // Text that is present but unreadable still counts against the document.
  assert.equal(compareDates('15/01/2025', 'không rõ').verdict, Verdict.MISMATCH);
  assert.throws(() => parseDate('ngày 31 tháng 4'), /'tháng' without 'năm'/);
});

test('tax codes and CCCD numbers accept Unicode dashes', async () => {
  const { checkMst, checkCccdFormat, Verdict } = await import('../src/lib/verify/index');
  for (const dash of ['-', '–', '—', '−', '‑', '－']) {
    const res = checkMst(`0100109106${dash}001`);
    assert.equal(res.check.verdict, Verdict.MATCH, `MST with U+${dash.codePointAt(0)!.toString(16)}`);
    assert.equal(res.parsed?.normalized, '0100109106-001');
    assert.equal(checkCccdFormat(`074${dash}092${dash}004812`).verdict, Verdict.MATCH);
  }
  assert.equal(checkMst('0100109106–000').check.verdict, Verdict.MISMATCH);
});

test('OCR metrics: a candidate with a missing metric is skipped, never shown as 0', async () => {
  const { parseOcrMetrics } = await import('../src/lib/api/ocrMetrics');
  const committed = JSON.parse(readFileSync('audits/pii_fulltext/public_ocr_metrics.json', 'utf-8'));
  const ok = parseOcrMetrics(committed);
  assert.deepEqual(ok.warnings, []);
  assert.equal(ok.metrics?.candidates.length, Object.keys(committed.candidates).length);
  const cers = ok.metrics!.candidates.map((c) => c.cer);
  assert.deepEqual(cers, [...cers].sort((a, b) => a - b));

  const broken = structuredClone(committed);
  const first = Object.keys(broken.candidates)[0];
  delete broken.candidates[first].cer_whitespace_normalized;
  const res = parseOcrMetrics(broken);
  assert.equal(res.metrics?.candidates.some((c) => c.name === first), false);
  assert.match(res.warnings[0], new RegExp(`${first} skipped: cer_whitespace_normalized`));
  assert.ok(res.metrics!.candidates.every((c) => c.cer > 0));

  assert.equal(parseOcrMetrics({}).metrics, null);
  assert.equal(parseOcrMetrics({ candidates: { a: {} } }).metrics, null);
});

test('an empty CCCD number is UNDETERMINED in both CCCD checks', async () => {
  const { checkCccdConsistency, checkCccdFormat, Verdict } = await import('../src/lib/verify/index');
  assert.equal(checkCccdFormat(' ').verdict, Verdict.UNDETERMINED);
  const { card, checks } = checkCccdConsistency(' ', { birthDate: '15/08/1992' });
  assert.equal(card, null);
  assert.deepEqual(checks.map((c) => c.verdict), [Verdict.UNDETERMINED]);
  assert.equal(checkCccdConsistency('12', {}).checks[0].verdict, Verdict.MISMATCH);
});

test('addresses ending in the country, a postcode, or written one part per line', async () => {
  const { compareAddresses, parseAddress, Verdict } = await import('../src/lib/verify/index');
  const base = 'Số 12 Nguyễn Huệ, Phường Bến Nghé, Quận 1, Thành phố Hồ Chí Minh';
  for (const variant of [
    `${base}, Việt Nam`,
    `${base}, VIETNAM`,
    `${base} - Việt Nam`,
    '12 Nguyễn Huệ, Phường Bến Nghé, Quận 1, Hồ Chí Minh 700000',
    '12 Nguyễn Huệ\nPhường Bến Nghé\nQuận 1\nTP. Hồ Chí Minh',
    '12 Nguyễn Huệ\r\nP. Bến Nghé\r\nQ.1\r\nTP.HCM\r\nViệt Nam',
  ]) {
    assert.equal(compareAddresses(base, variant).verdict, Verdict.MATCH, JSON.stringify(variant));
  }
  assert.equal(parseAddress('Việt Nam').province, null);
  assert.equal(parseAddress('12 Lê Lợi, Quận 1, Việt Nam').province, null);
  assert.equal(compareAddresses(base, '12 Nguyễn Huệ, Phường Bến Nghé, Quận 1, Hà Nội, Việt Nam').verdict, Verdict.MISMATCH);
});

test('VBCP JSONL parser rejects fractional or non-positive counts and shares outside 0..1', () => {
  for (const [key, value, message] of [
    ['batch', 1.5, /batch must be a positive integer/],
    ['batch', 0, /batch must be a positive integer/],
    ['pages', -2, /pages must be a positive integer/],
    ['pdf_bytes', 12.5, /pdf_bytes must be a positive integer/],
    ['header_red_share', 1.2, /header_red_share must be a number from 0 to 1/],
    ['last_page_red_share', -0.1, /last_page_red_share must be a number from 0 to 1/],
  ] as const) {
    const record = { ...validVbcpDocument, [key]: value };
    assert.throws(() => parseVbcpJsonl(JSON.stringify(record), 'fixture.jsonl'), message, `${key}=${value}`);
  }
});

test('amounts with the invoice label in the words, or the currency before or as ₫', async () => {
  const { checkAmount, Verdict } = await import('../src/lib/verify/index');
  const words = 'Mười hai triệu bốn trăm năm mươi nghìn đồng';
  for (const [digits, w] of [
    ['12.450.000 đ', `(Bằng chữ: ${words})`],
    ['12.450.000 đ', `Số tiền viết bằng chữ: ${words}`],
    ['12.450.000 đ', `Tổng cộng tiền thanh toán bằng chữ: ${words}.`],
    ['VND 12,450,000', words],
    ['12.450.000₫', words],
    ['₫ 12.450.000', words],
  ]) {
    assert.equal(checkAmount(digits, w).verdict, Verdict.MATCH, `${digits} | ${w}`);
  }
  assert.equal(checkAmount('12.450.000', `Bằng chữ: mười hai triệu`).verdict, Verdict.MISMATCH);
  assert.equal(checkAmount('100', 'Bằng chữ:').verdict, Verdict.UNDETERMINED);
  // Only a label made of these words is dropped; anything else is still not a number.
  assert.equal(checkAmount('100', 'Ghi bằng chữ: một trăm').verdict, Verdict.MISMATCH);
});

test('field labels copied with the value are dropped: name, sex, places, CCCD, MST, amount digits', async () => {
  const { runCccdForm, runMstAmountForm, runDateAddressForm } = await import('../src/lib/verify/forms');
  const { Verdict } = await import('../src/lib/verify/index');
  const verdicts = (checks: { verifier: string; verdict: string }[]) =>
    Object.fromEntries(checks.map((c) => [c.verifier, c.verdict]));

  const empty = { number: '', secondNumber: '', birthDate: '', sex: '', birthPlace: '', nameA: '', nameB: '' };
  const card = runCccdForm({
    number: 'Số / No.: 074092004812',
    secondNumber: '',
    birthDate: 'Ngày sinh: 15/08/1992',
    sex: 'Giới tính / Sex: Nam',
    birthPlace: 'Nơi đăng ký khai sinh: Thành phố Hồ Chí Minh',
    nameA: 'Họ và tên / Full name: NGUYỄN VĂN HÒA',
    nameB: 'Nguyễn Văn Hoà',
  });
  assert.deepEqual(verdicts(card.checks), {
    V_CCCD_FORMAT: Verdict.MATCH,
    V_CCCD_YEAR: Verdict.MATCH,
    V_CCCD_SEX: Verdict.MATCH,
    V_CCCD_PROVINCE: Verdict.MATCH,
    V_NAME_COMPARE: Verdict.MATCH,
    V_NAME_LEX: Verdict.MATCH,
  });
  // The label is only dropped, never read as the value: the sex still has to agree.
  const wrongSex = runCccdForm({ ...empty, number: 'CCCD: 074092004812', sex: 'Giới tính: Nữ' });
  assert.equal(verdicts(wrongSex.checks).V_CCCD_SEX, Verdict.MISMATCH);

  const invoice = runMstAmountForm({
    mst: 'Mã số thuế / Tax code: 0100109106',
    amountDigits: 'Tổng cộng tiền thanh toán: 12.450.000 đ',
    amountWords: 'Mười hai triệu bốn trăm năm mươi nghìn đồng',
  });
  assert.deepEqual(verdicts(invoice.checks), { V_MST: Verdict.MATCH, V_MONEY_WORDS: Verdict.MATCH });
  assert.equal(runMstAmountForm({ mst: 'MST:', amountDigits: 'Tổng cộng:', amountWords: 'một trăm' }).gate.undeterminedCount, 2);

  const addr = runDateAddressForm({
    dateA: '', dateB: '', toneText: '',
    addrA: 'Địa chỉ thường trú: 12 Nguyễn Huệ, Phường Bến Nghé, Quận 1, TP.HCM',
    addrB: '12 Nguyễn Huệ, Phường Bến Nghé, Quận 1, Thành phố Hồ Chí Minh',
  });
  assert.equal(verdicts(addr.checks).V_ADDR, Verdict.MATCH);
  // A colon inside the value, or a prefix that is not a label, is left alone.
  assert.equal(runMstAmountForm({ mst: '', amountDigits: '10:30 1.000', amountWords: 'một nghìn' }).checks[1].verdict, Verdict.MISMATCH);
  assert.equal(verdicts(runCccdForm({ ...empty, nameA: 'Ông: Nguyễn Văn Hòa', nameB: 'Nguyễn Văn Hòa' }).checks).V_NAME_COMPARE, Verdict.MISMATCH);
});

test('real-scan batch numbers shown in the workbench match the per-document records', async () => {
  // The audit tab and /api/overview show REAL_SCAN_BATCH_AUDITS, typed in by hand;
  // audits/real_scans/records/b<batch>_v<version>.csv is the per-document record behind them.
  const { readFileSync } = await import('node:fs');
  const { REAL_SCAN_BATCH_AUDITS } = await import('../src/data/auditData');
  for (const row of REAL_SCAN_BATCH_AUDITS) {
    const version = /^v(\d+)/.exec(row.version)?.[1];
    assert.ok(version, `${row.version}: no version number`);
    const csv = readFileSync(`audits/real_scans/records/b${row.batch}_v${version}.csv`, 'utf-8').trim().split('\n');
    const header = csv[0].split(',');
    const at = (name: string) => header.indexOf(name);
    const records = csv.slice(1).map((line) => line.split(','));
    const accepted = records.filter((r) => r[at('accepted')] === 'True');
    const wrong = accepted.filter((r) => r[at('ok_page')] === 'False');
    const label = `batch ${row.batch} ${row.version}`;
    assert.equal(row.docs, records.length, `${label} docs`);
    assert.equal(row.accepted, accepted.length, `${label} accepted`);
    assert.equal(row.wrong, wrong.length, `${label} wrong`);
    assert.equal(row.coveragePct, Number(((100 * accepted.length) / records.length).toFixed(1)), `${label} coverage`);
  }
});

test('an address part absent from both copies is not reported as missing on one side', () => {
  const both = compareAddresses('Phường 5, Quận 3, TP. HCM', 'P5, Q3, Hồ Chí Minh');
  assert.equal(both.verdict, Verdict.UNDETERMINED);
  assert.match(both.detail, /street detail missing on both sides/);
  const one = compareAddresses('12 Lê Lợi, Phường 5, Quận 3, TP. HCM', 'P5, Q3, Hồ Chí Minh');
  assert.match(one.detail, /street detail missing on one side/);
  assert.match(compareAddresses('Quận 3, TP. HCM', 'Q3, Hồ Chí Minh').detail, /commune missing on both sides/);
});

test('an amount copied with its cell label, brackets, a full stop or a note still reads', () => {
  for (const s of [
    '12.450.000.',
    '12.450.000)',
    'Thành tiền 12.450.000',
    'Cộng tiền hàng: 12.450.000 (đã gồm VAT)',
    'Thành tiền VND 12,450,000',
    '12.450.000 (đồng)',
    '"12.450.000 đ",',
  ]) {
    assert.equal(parseAmountDigits(s), 12450000, s);
  }
  // still refused: a bracketed (possibly negative) amount, other currencies, ranges, unknown labels
  for (const s of ['(1.000.000)', 'Số tiền: (1.000.000 đ)', '-1.000.000', '12.450.000 USD', '12.450.000 - 13.000.000', 'abc 12.450.000']) {
    assert.throws(() => parseAmountDigits(s), Error, s);
  }
});

test('an ID or tax number copied with a bracket or a closing full stop or comma still reads', () => {
  for (const s of ['CCCD số 001203012345', '001203012345.', 'Số CCCD: 001203012345,', '(001203012345)', 'No. 001 203 012 345']) {
    assert.equal(parseCccd(s).number, '001203012345', s);
  }
  for (const s of ['MST 0100109106', 'Mã số thuế 0100109106.', '0100109106,', 'Tax code 0100109106-001)']) {
    assert.equal(checkMst(s).check.verdict, Verdict.MATCH, s);
  }
});
