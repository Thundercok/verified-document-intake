import { Check, match, mismatch, undetermined } from './result';
import { clean, dropNumberLabel, foldDiacritics } from './text';

const hasOwn = (record: object, key: PropertyKey): boolean =>
  Object.prototype.hasOwnProperty.call(record, key);

const DIGIT: Record<string, number> = {
  không: 0,
  một: 1,
  hai: 2,
  ba: 3,
  bốn: 4,
  năm: 5,
  sáu: 6,
  bảy: 7,
  bẩy: 7,
  tám: 8,
  chín: 9,
};

const AFTER_MUOI: Record<string, number> = {
  một: 1,
  hai: 2,
  ba: 3,
  bốn: 4,
  sáu: 6,
  bảy: 7,
  bẩy: 7,
  tám: 8,
  chín: 9,
  tư: 4,
  lăm: 5,
  nhăm: 5,
};

const AFTER_MUOI_TENS: Record<string, number> = {
  ...AFTER_MUOI,
  mốt: 1,
};

const AFTER_LINH: Record<string, number> = {
  một: 1,
  hai: 2,
  ba: 3,
  bốn: 4,
  năm: 5,
  sáu: 6,
  bảy: 7,
  bẩy: 7,
  tám: 8,
  chín: 9,
  tư: 4,
};

const LINH = new Set(['linh', 'lẻ']);
const SCALES: Record<string, number> = {
  nghìn: 1e3,
  ngàn: 1e3,
  triệu: 1e6,
  tỷ: 1e9,
  tỉ: 1e9,
};
const TRAILING = new Set(['đồng', 'chẵn', 'vnđ', 'vnd', 'việt', 'nam']);
const TRAILING_FOLDED = new Set(['dong', 'chan']);

function parseTens(tok: string[]): number {
  if (tok[0] === 'mười') {
    if (tok.length === 1) return 10;
    if (tok.length === 2 && hasOwn(AFTER_MUOI, tok[1])) {
      return 10 + AFTER_MUOI[tok[1]];
    }
  } else if (tok.length >= 2 && tok[1] === 'mươi' && (hasOwn(DIGIT, tok[0]) ? DIGIT[tok[0]] : 0) >= 2) {
    if (tok.length === 2) return DIGIT[tok[0]] * 10;
    if (tok.length === 3 && hasOwn(AFTER_MUOI_TENS, tok[2])) {
      return DIGIT[tok[0]] * 10 + AFTER_MUOI_TENS[tok[2]];
    }
  }
  throw new Error(`ill-formed tens: "${tok.join(' ')}"`);
}

function parseGroup(tok: string[], first: boolean, tail: boolean): number {
  const tramIdx = tok.indexOf('trăm');
  if (tramIdx !== -1) {
    if (tramIdx !== 1 || !(hasOwn(DIGIT, tok[0]))) {
      throw new Error(`ill-formed hundreds: "${tok.join(' ')}"`);
    }
    const hundreds = DIGIT[tok[0]];
    if (hundreds === 0 && first) {
      throw new Error("leading 'không trăm'");
    }
    const rest = tok.slice(2);
    if (rest.length === 0) return hundreds * 100;
    if (LINH.has(rest[0])) {
      if (rest.length === 2 && hasOwn(AFTER_LINH, rest[1])) {
        return hundreds * 100 + AFTER_LINH[rest[1]];
      }
      throw new Error(`ill-formed 'linh': "${rest.join(' ')}"`);
    }
    if (rest.length === 1 && hasOwn(DIGIT, rest[0])) {
      throw new Error(`bare digit after 'trăm' is ambiguous: "${tok.join(' ')}"`);
    }
    return hundreds * 100 + parseTens(rest);
  }
  if (LINH.has(tok[0])) {
    if (first || tok.length !== 2 || !(hasOwn(AFTER_LINH, tok[1]))) {
      throw new Error(`ill-formed 'linh': "${tok.join(' ')}"`);
    }
    return AFTER_LINH[tok[1]];
  }
  if (tok.length === 1 && hasOwn(DIGIT, tok[0])) {
    if (tail) {
      throw new Error(`bare digit after a scale word is ambiguous: "${tok[0]}"`);
    }
    return DIGIT[tok[0]];
  }
  return parseTens(tok);
}

function parseRecursive(tok: string[], first: boolean, tail: boolean): number {
  if (tok.length === 0) throw new Error('empty number');
  for (const scaleVal of [1e9, 1e6, 1e3]) {
    const positions: number[] = [];
    tok.forEach((t, idx) => {
      if (hasOwn(SCALES, t) && SCALES[t] === scaleVal) positions.push(idx);
    });
    if (positions.length === 0) continue;
    const i = positions[positions.length - 1];
    const left = tok.slice(0, i);
    const right = tok.slice(i + 1);
    if (left.length === 0) {
      throw new Error(`scale word "${tok[i]}" without a multiplier`);
    }
    const high = parseRecursive(left, first, false);
    if (high === 0) {
      throw new Error(`zero multiplier before "${tok[i]}"`);
    }
    if (scaleVal < 1e9 && high >= 1000) {
      throw new Error(`multiplier ${high} too large before "${tok[i]}"`);
    }
    const low = right.length > 0 ? parseRecursive(right, false, true) : 0;
    if (low >= scaleVal) {
      throw new Error(`${low} after "${tok[i]}" overflows`);
    }
    return high * scaleVal + low;
  }
  return parseGroup(tok, first, tail);
}

// Invoice label in front of the words: "(Số tiền viết) bằng chữ:", "Tổng cộng tiền thanh toán bằng chữ:".
const LABEL_WORDS = new Set(['tổng', 'cộng', 'số', 'tiền', 'viết', 'thanh', 'toán']);

function dropAmountLabel(tok: string[]): string[] {
  const at = tok.findIndex((t, i) => t === 'bằng' && tok[i + 1] === 'chữ');
  if (at === -1 || !tok.slice(0, at).every((t) => LABEL_WORDS.has(t))) return tok;
  return tok.slice(at + 2);
}

export function parseNumberWords(text: string): number {
  const cleaned = clean(text);
  const tok = dropAmountLabel(cleaned ? cleaned.split(' ') : []);
  while (
    tok.length > 0 &&
    (TRAILING.has(tok[tok.length - 1]) || TRAILING_FOLDED.has(foldDiacritics(tok[tok.length - 1])))
  ) {
    tok.pop();
  }
  const unknown = tok.filter(
    (t) =>
      !hasOwn(DIGIT, t) &&
      !hasOwn(AFTER_MUOI_TENS, t) &&
      !hasOwn(SCALES, t) &&
      !LINH.has(t) &&
      t !== 'mười' &&
      t !== 'mươi' &&
      t !== 'trăm',
  );
  if (unknown.length > 0) {
    throw new Error(`not number words: [${unknown.join(', ')}]`);
  }
  const value = parseRecursive(tok, true, false);
  if (!Number.isSafeInteger(value)) {
    throw new Error(`amount ${value} is too large to compare exactly`);
  }
  return value;
}

const CURRENCY_SUFFIX = /\s*(đồng|vnđ|vnd|đ|₫)\s*$/u;
// A sentence end ("100.000 đồng.", "./.") and the ",-" written after a whole amount ("100.000,- đ").
const END_MARK = /\s*(?:\.\/\.|\.)\s*$/u;
const WHOLE_MARK = /,\s*-\s*(?=(?:đồng|vnđ|vnd|đ|₫)?\s*$)/u;
const CURRENCY_PREFIX = /^\s*(vnđ|vnd|₫)\s*/u;
const PLAIN_DIGITS = /^[0-9]+$/;
const GROUPED_DIGITS = /^[0-9]{1,3}(?:([.,])[0-9]{3})(?:\1[0-9]{3})*$/;

// What a copied amount cell carries around the number: a label without a colon
// ("Thành tiền 12.450.000"), brackets, a closing full stop or comma, a note in brackets.
const DIGIT_LABEL_WORDS = new Set([...LABEL_WORDS, 'thành', 'hàng', 'giá', 'trị', 'phải', 'trả', 'cần', 'vnd', 'vnđ']);
const TRAILING_NOTE = /\s*\([^0-9()]*\)[\s.,;]*$/u;
const EDGE_PUNCT_END = /[\s.,;()\]”"'’-]+$/u;
const EDGE_PUNCT_START = /^[\s(\[“"'‘]+/u;

function dropDigitLabel(text: string): string {
  const m = /^([\p{L}\s]+?)\s*(?=[0-9₫])/u.exec(text);
  if (!m) return text;
  const words = clean(m[1]).split(' ').filter(Boolean);
  return words.length > 0 && words.every((w) => DIGIT_LABEL_WORDS.has(w)) ? text.slice(m[0].length) : text;
}

// "(1.000.000)" is a negative amount in accounts; brackets around the whole number are not stripped.
const BRACKETED_AMOUNT = /^\s*\(\s*[0-9][0-9.,\s]*(?:đồng|vnđ|vnd|đ|₫)?\s*\)[\s.,;]*$/u;

export function parseAmountDigits(text: string): number {
  let t = dropNumberLabel(text).normalize('NFC').trim().toLowerCase();
  if (BRACKETED_AMOUNT.test(t)) {
    throw new Error(`amount in brackets "${text}" may be negative (accounting style): write it without brackets`);
  }
  for (let pass = 0; pass < 4; pass++) {
    const before = t;
    t = dropDigitLabel(
      t
        .replace(TRAILING_NOTE, '')
        .replace(END_MARK, '')
        .replace(WHOLE_MARK, '')
        .replace(EDGE_PUNCT_END, '')
        .replace(EDGE_PUNCT_START, '')
        .replace(CURRENCY_SUFFIX, '')
        .replace(CURRENCY_PREFIX, ''),
    );
    if (t === before) break;
  }
  const s = t.replace(/\s+/g, '');

  const exact = (digits: string): number => {
    const value = Number(digits);
    if (!Number.isSafeInteger(value)) {
      throw new Error(`amount "${text}" is too large to compare exactly`);
    }
    return value;
  };
  if (PLAIN_DIGITS.test(s)) {
    return exact(s);
  }
  for (const [sep, dec] of [
    ['.', ','],
    [',', '.'],
  ] as const) {
    const decIdx = s.indexOf(dec);
    const head = decIdx === -1 ? s : s.slice(0, decIdx);
    const frac = decIdx === -1 ? '' : s.slice(decIdx + 1);
    if (frac && !/^0{1,2}$/.test(frac)) continue;
    const groupedMatch = GROUPED_DIGITS.exec(head);
    if (PLAIN_DIGITS.test(head) || (groupedMatch && groupedMatch[1] === sep)) {
      return exact(head.split(sep).join(''));
    }
  }
  throw new Error(`not an amount: "${text}"`);
}

export function checkAmount(digits: string, words: string, verifier = 'V_MONEY_WORDS'): Check {
  const wordTokens = clean(words) ? clean(words).split(' ') : [];
  if (!dropNumberLabel(digits).trim() || dropAmountLabel(wordTokens).length === 0) {
    return undetermined(verifier, 'missing digits or words');
  }
  let a: number;
  let b: number;
  try {
    a = parseAmountDigits(digits);
  } catch (err) {
    return mismatch(verifier, `digits: ${err instanceof Error ? err.message : String(err)}`);
  }
  try {
    b = parseNumberWords(words);
  } catch (err) {
    return mismatch(verifier, `words: ${err instanceof Error ? err.message : String(err)}`);
  }
  if (a !== b) {
    return mismatch(verifier, `digits ${a.toLocaleString('en-US')} != words ${b.toLocaleString('en-US')}`);
  }
  return match(verifier, `both equal ${a.toLocaleString('en-US')} VND`);
}

const UNITS = ['không', 'một', 'hai', 'ba', 'bốn', 'năm', 'sáu', 'bảy', 'tám', 'chín'];

export function numberToWords(
  n: number,
  options?: {
    thousand?: string;
    linh?: string;
    oneAfterTens?: string;
    fourAfterTens?: string;
    five?: string;
  },
): string {
  if (!Number.isSafeInteger(n) || n < 0) {
    throw new Error('amount must be a non-negative safe integer');
  }
  if (n === 0) return 'không';

  const thousand = options?.thousand ?? 'nghìn';
  const linh = options?.linh ?? 'linh';
  const oneAfterTens = options?.oneAfterTens ?? 'mốt';
  const fourAfterTens = options?.fourAfterTens ?? 'tư';
  const five = options?.five ?? 'lăm';

  const scales: readonly [number, string][] = [
    [1e9, 'tỷ'],
    [1e6, 'triệu'],
    [1e3, thousand],
  ];

  const tensUnits = (v: number, afterHundreds: boolean): string[] => {
    const t = Math.floor(v / 10);
    const u = v % 10;
    if (t === 0) {
      if (u === 0) return [];
      return afterHundreds ? [linh, UNITS[u]] : [UNITS[u]];
    }
    const out = t === 1 ? ['mười'] : [UNITS[t], 'mươi'];
    if (u === 5) out.push(five);
    else if (u === 1 && t > 1) out.push(oneAfterTens);
    else if (u === 4 && t > 1) out.push(fourAfterTens);
    else if (u > 0) out.push(UNITS[u]);
    return out;
  };

  const group = (v: number, first: boolean): string[] => {
    const h = Math.floor(v / 100);
    const rest = v % 100;
    if (first && h === 0) return tensUnits(rest, false);
    return [UNITS[h], 'trăm', ...tensUnits(rest, true)];
  };

  const words = (v: number, first: boolean): string[] => {
    for (const [value, name] of scales) {
      if (v >= value) {
        const high = Math.floor(v / value);
        const low = v % value;
        const out = [...words(high, first), name];
        if (low > 0) out.push(...words(low, false));
        return out;
      }
    }
    return group(v, first);
  };

  return words(n, true).join(' ');
}
