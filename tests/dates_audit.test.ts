import assert from 'node:assert/strict';
import test from 'node:test';
import { runDateAddressForm } from '../src/lib/verify/forms';
import { compareDates, parseDate, Verdict } from '../src/lib/verify/index';

// Finding VDI-01: a document number "12/2023/QĐ-UBND" in a date field was read as month 12, year 2023.

test('a document number is not read as a month/year', () => {
  const d = parseDate('Số 12/2023/QĐ-UBND ngày 15 tháng 3 năm 2024');
  assert.deepEqual([d.day, d.month, d.year], [15, 3, 2024]);
});

test('two dates that share only a document number do not match', () => {
  const c = compareDates('Số 12/2023/QĐ-UBND ngày 15 tháng 3 năm 2024', 'Số 12/2023/QĐ-UBND ngày 20 tháng 5 năm 2024');
  assert.notEqual(c.verdict, Verdict.MATCH, c.detail);
});

test('the date/address form does not auto-accept on a shared document number', () => {
  const r = runDateAddressForm({
    dateA: 'Số 12/2023/QĐ-UBND ngày 15 tháng 3 năm 2024',
    dateB: 'Số 12/2023/QĐ-UBND ngày 20 tháng 5 năm 2024',
    addrA: '', addrB: '', toneText: '',
  });
  assert.equal(r.gate.action, 'ABSTAIN', r.gate.reason);
  assert.notEqual(r.checks[0].verdict, Verdict.MATCH);
});

test('a numeric date next to a labelled one that disagrees is refused, not guessed', () => {
  assert.equal(compareDates('ngày 15 tháng 3 năm 2024 (TT 12/2023)', '15/03/2024').verdict, Verdict.MISMATCH);
});

test('existing readings still hold', () => {
  assert.equal(compareDates('Hà Nội, ngày 15/3/2024', 'ngày 15 tháng 3 năm 2024').verdict, Verdict.MATCH);
  assert.equal(compareDates('Số 12/3/45 ngày 5 tháng 3 năm 2024', '05/03/2024').verdict, Verdict.MATCH);
  assert.equal(compareDates('05/2026', '2026').verdict, Verdict.UNDETERMINED);
});

test('a date followed by other text after a dash or a full stop still reads', () => {
  for (const s of ['15/03/2024 - Hà Nội', '15.03.2024. Nơi cấp', '15/03/2024 - 10:30', '15/03/2024-Hà Nội']) {
    assert.equal(parseDate(s).formatted, '15/03/2024', s);
  }
  assert.throws(() => parseDate('1/2024/TT-BTC'));
});

test('words after the year are not read as part of it', () => {
  for (const s of [
    'ngày 15 tháng 3 năm 2024 tại Hà Nội',
    'Ngày 15 tháng 03 năm 2024, Giám đốc',
    'ngày 15 tháng 3 năm 2024 (bản chính)',
    'ngày 15 tháng 3 năm 2024 lúc 10:30',
    'ngày mười lăm tháng ba năm hai nghìn không trăm hai mươi tư tại Hà Nội',
  ]) {
    assert.equal(parseDate(s).formatted, '15/03/2024', s);
  }
  assert.equal(parseDate('năm 2024 tại Hà Nội').formatted, '../../2024');
  assert.equal(parseDate('ngày 5 tháng năm năm 2024').formatted, '05/05/2024');
  assert.throws(() => parseDate('ngày 15 tháng 3 năm 2024 năm 2025'));
  assert.throws(() => parseDate('tháng 3 năm hai không hai bốn'), /ill-formed/);
});

test('an impossible number before a labelled date does not hide the date', () => {
  assert.equal(parseDate('Quyết định 15/2024 ngày 5 tháng 3 năm 2024').formatted, '05/03/2024');
  assert.throws(() => parseDate('15/2024'), /month 15/);
  assert.throws(() => parseDate('ngày 31/02/2024'), /day 31/);
});

test('a field label with ngày, or a time after the year, does not break the date', () => {
  for (const s of [
    'Sinh ngày: ngày 05 tháng 03 năm 2024',
    'Ngày cấp: ngày 05 tháng 03 năm 2024 tại Hà Nội',
    'ngày 05 tháng 03 năm 2024 10:30',
    'Hà Nội, ngày 5 tháng ba năm 2024 10:30',
  ]) {
    assert.equal(parseDate(s).formatted, '05/03/2024', s);
  }
  assert.equal(parseDate('ngày 05 tháng 03 năm 20 24').formatted, '05/03/2024');
});

test('two numeric dates are refused even next to a labelled one', () => {
  assert.throws(() => parseDate('1/1/2026 - 3/1/2026, ngày 5 tháng 3 năm 2024'), /two different dates/);
});
