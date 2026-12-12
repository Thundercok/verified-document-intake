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
