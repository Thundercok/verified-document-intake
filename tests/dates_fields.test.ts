import assert from 'node:assert/strict';
import test from 'node:test';
import { compareDates, parseDate, Verdict } from '../src/lib/verify/index';

// Real header and field shapes: text after the year, and two dates in one field.

test('a labelled date followed by more text keeps its year', () => {
  for (const text of [
    'ngày 5 tháng 3 năm 2026 của Bộ trưởng Bộ Tài chính',
    'Hà Nội, ngày 05 tháng 03 năm 2026 (bản sao)',
    'ngày 01 tháng 01 năm 2026 (lần 2)',
  ]) {
    const d = parseDate(text);
    assert.deepEqual([d.day, d.month, d.year], [text.includes('01 tháng 01') ? 1 : 5, text.includes('01 tháng 01') ? 1 : 3, 2026], text);
  }
  assert.equal(parseDate('ngày mùng một tháng tư năm hai nghìn không trăm hai mươi sáu, tại Huế').formatted, '01/04/2026');
  assert.equal(parseDate('ngày 1 tháng năm năm 2026 theo lịch').formatted, '01/05/2026');
  assert.equal(compareDates('ngày 5 tháng 3 năm 2026 của Bộ trưởng', '05/03/2026').verdict, Verdict.MATCH);
});

test('two different dates in one field are refused, not resolved to one of them', () => {
  // used to read as 03/01/2026: the first date was skipped because another date followed it
  assert.throws(() => parseDate('1/1/2026 - 3/1/2026'), /two different dates in one field \(01\/01\/2026 and 03\/01\/2026\)/);
  assert.throws(
    () => parseDate('ngày 1 tháng 1 năm 2026, có hiệu lực từ ngày 15 tháng 1 năm 2026'),
    /two different dates in one field \(01\/01\/2026 and 15\/01\/2026\)/,
  );
  assert.throws(() => parseDate('ngày 31 tháng 4 năm 2026 hoặc ngày 1 tháng 5 năm 2026'), /not all of them parse/);
  assert.equal(compareDates('1/1/2026 - 3/1/2026', '03/01/2026').verdict, Verdict.MISMATCH);
});

test('the same date written twice is still one date', () => {
  assert.equal(parseDate('05/03/2026 (05/03/2026)').formatted, '05/03/2026');
  assert.equal(parseDate('ngày 10 tháng 10 năm 2025 (10/10/2025)').formatted, '10/10/2025');
  assert.equal(parseDate('ngày 10 tháng 10 năm 2025, tức ngày 10 tháng 10 năm 2025').formatted, '10/10/2025');
});

test('impossible calendar dates still fail', () => {
  assert.throws(() => parseDate('Ngày 29 tháng 02 năm 2025'), /day 29 out of range/);
  assert.throws(() => parseDate('31/04/2026'), /day 31 out of range/);
  assert.equal(parseDate('29/02/2024').formatted, '29/02/2024');
});

test("a day and month written before 'tháng' without 'ngày' are read, not dropped", () => {
  // used to read as ../../2024 on both sides: two different dates in the same year compared as MATCH
  assert.equal(parseDate('15 tháng 3 năm 2024').formatted, '15/03/2024');
  assert.equal(parseDate('Hà Nội, 15 tháng 3 năm 2024').formatted, '15/03/2024');
  assert.equal(parseDate('mùng 5 tháng 3 năm 2024').formatted, '05/03/2024');
  assert.equal(parseDate('hai mươi mốt tháng năm năm 2024').formatted, '21/05/2024');
  assert.equal(parseDate('Hà Nội tháng 3 năm 2024').formatted, '../03/2024');
  assert.equal(compareDates('15 tháng 3 năm 2024', '20 tháng 5 năm 2024').verdict, Verdict.MISMATCH);
  assert.equal(compareDates('Hà Nội, 15 tháng 3 năm 2024', '15/03/2024').verdict, Verdict.MATCH);
  assert.equal(compareDates('45 tháng 3 năm 2024', '45 tháng 3 năm 2024').verdict, Verdict.MISMATCH);
  // a number of months is no day: refused, not read as day 3 of no month
  assert.throws(() => parseDate('trong 3 tháng năm 2024'), /day 3 without a month/);
});
