import { parseCccd } from './ids';
import { dropIdLabel, trimNumberEdges } from './text';
import { Check, match, mismatch, undetermined } from './result';

export const MST_WEIGHTS = [31, 29, 23, 19, 17, 13, 7, 5, 3] as const;

const STRIP_MST = /[\s.]/g;
// Word processors and OCR turn the branch hyphen into an en dash, minus sign, etc.
const UNICODE_DASH = /[\u2010-\u2015\u2212\uFE58\uFE63\uFF0D]/g;

function compactMst(text: string): string {
  return trimNumberEdges(dropIdLabel(trimNumberEdges(text))).replace(UNICODE_DASH, '-').replace(STRIP_MST, '');
}
const BASE10 = /^[0-9]{10}$/;
const BRANCH13 = /^([0-9]{10})-?([0-9]{3})$/;
const PERSONAL12 = /^[0-9]{12}$/;

export function mstCheckDigit(first9: string): number | null {
  if (!/^[0-9]{9}$/.test(first9)) {
    throw new Error(`need 9 digits, got "${first9}"`);
  }
  let weightedSum = 0;
  for (let i = 0; i < 9; i++) {
    weightedSum += MST_WEIGHTS[i] * Number(first9[i]);
  }
  const digit = (10 - (weightedSum % 11) + 11) % 11;
  return digit === 10 ? null : digit;
}

function checkBase10(base: string): { expected: number; weightedSum: number } {
  let weightedSum = 0;
  for (let i = 0; i < 9; i++) {
    weightedSum += MST_WEIGHTS[i] * Number(base[i]);
  }
  const expected = mstCheckDigit(base.slice(0, 9));
  if (expected === null) {
    throw new Error('first nine digits admit no valid check digit (mod-11 remainder = 0)');
  }
  if (Number(base[9]) !== expected) {
    throw new Error(`check digit is ${base[9]}, expected ${expected}`);
  }
  return { expected, weightedSum };
}

export interface MstParsed {
  kind: 'base10' | 'branch13' | 'personal12';
  normalized: string;
  checkDigit?: number;
  branchSuffix?: string;
  note: string;
}

export function parseMst(text: string): MstParsed {
  const s = compactMst(text);
  if (BASE10.test(s)) {
    const { expected } = checkBase10(s);
    return {
      kind: 'base10',
      normalized: s,
      checkDigit: expected,
      note: '10-digit organisation tax code (mod-11 checksum verified)',
    };
  }
  const branchMatch = BRANCH13.exec(s);
  if (branchMatch) {
    const { expected } = checkBase10(branchMatch[1]);
    if (branchMatch[2] === '000') {
      throw new Error('branch suffix 000 is not assigned');
    }
    return {
      kind: 'branch13',
      normalized: `${branchMatch[1]}-${branchMatch[2]}`,
      checkDigit: expected,
      branchSuffix: branchMatch[2],
      note: `13-digit dependent branch (${branchMatch[2]}) with valid base-10 checksum`,
    };
  }
  if (PERSONAL12.test(s)) {
    const cccd = parseCccd(s);
    return {
      kind: 'personal12',
      normalized: s,
      note: `12-digit personal tax code (TT 86/2024/TT-BTC CCCD structure: ${cccd.province}, ${cccd.birthYear}; no mod-11 check digit)`,
    };
  }
  throw new Error(`"${text}" is not a 10-, 12- or 13-digit tax code`);
}

export function checkMst(text: string, verifier = 'V_MST'): { parsed: MstParsed | null; check: Check } {
  if (!compactMst(text)) {
    return { parsed: null, check: undetermined(verifier, 'empty') };
  }
  try {
    const parsed = parseMst(text);
    return { parsed, check: match(verifier, `${parsed.kind} — ${parsed.note}`) };
  } catch (err) {
    return {
      parsed: null,
      check: mismatch(verifier, err instanceof Error ? err.message : String(err)),
    };
  }
}
