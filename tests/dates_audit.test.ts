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
