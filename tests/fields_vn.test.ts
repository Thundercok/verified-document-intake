import assert from 'node:assert/strict';
import test from 'node:test';
import {
  checkAmount,
  checkCccdConsistency,
  checkCccdFormat,
  checkMst,
  parseAmountDigits,
  Verdict,
} from '../src/lib/verify/index';

// Field values as people type or copy them from CCCD cards and invoices.

test('an ID label without a colon is dropped: "MST 0100109106", "CCCD số …"', () => {
  assert.equal(checkMst('MST 0100109106').parsed?.normalized, '0100109106');
  assert.equal(checkMst('Mã số thuế 0100109106-001').parsed?.normalized, '0100109106-001');
  assert.equal(checkCccdFormat('CCCD số 001095012345').verdict, Verdict.MATCH);
  assert.equal(checkCccdFormat('Số CCCD 001 095 012 345').verdict, Verdict.MATCH);
  // the label is only a prefix: letters after the digits still fail
  assert.equal(checkMst('0100109106 chi nhánh').check.verdict, Verdict.MISMATCH);
  assert.equal(checkCccdFormat('CCCD số 00109501234X').verdict, Verdict.MISMATCH);
});

test('sex written as "Nữ giới" or bilingual "Nữ / Female" is read; a contradiction is not', () => {
  const sex = (s: string) => checkCccdConsistency('001195012345', { sex: s }).checks[1];
  for (const s of ['nữ giới', 'Nữ / Female', 'Giới tính / Sex: NỮ', 'Nữ.']) {
    assert.equal(sex(s).verdict, Verdict.MATCH, s);
  }
  assert.equal(sex('Nam giới').verdict, Verdict.MISMATCH);
  assert.equal(sex('Nam/Male').verdict, Verdict.MISMATCH);
  for (const s of ['Nam / Female', 'F', 'giới tính nữ', 'nữ giới tính']) {
    assert.equal(sex(s).verdict, Verdict.UNDETERMINED, s);
  }
});

test('amounts ending a sentence or written "100.000,-" are read', () => {
  assert.equal(parseAmountDigits('100.000 đồng.'), 100000);
  assert.equal(parseAmountDigits('100.000đ./.'), 100000);
  assert.equal(parseAmountDigits('100.000,- đồng'), 100000);
  assert.equal(parseAmountDigits('2.500.000,-'), 2500000);
  assert.equal(checkAmount('1.250.000 đồng.', 'Một triệu hai trăm năm mươi nghìn đồng./.').verdict, Verdict.MATCH);
  // extra text is still refused, not guessed
  assert.throws(() => parseAmountDigits('1.000.000 VNĐ/tháng'), /not an amount/);
  assert.throws(() => parseAmountDigits('100.000,5'), /not an amount/);
  assert.throws(() => parseAmountDigits('100,-5'), /not an amount/);
});
