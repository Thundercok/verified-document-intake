import assert from 'node:assert/strict';
import test from 'node:test';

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
