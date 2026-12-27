import { Check, match, mismatch, undetermined } from './result';

export const TONE_MARKS: Record<string, string> = {
  '\u0300': 'huyền',
  '\u0301': 'sắc',
  '\u0303': 'ngã',
  '\u0309': 'hỏi',
  '\u0323': 'nặng',
};

const NON_LETTER = /[^\p{L}\p{N}_\s]/gu;
const SPACE = /\s+/g;
const COMBINING_MARK = /\p{M}/gu;

/**
 * NFC, lower-case, punctuation to spaces, single spaces.
 * Icelandic eth (common OCR substitute for Đ) is mapped to đ.
 */
export function clean(text: string): string {
  const normalized = text.normalize('NFC').toLowerCase().replace(/ð/g, 'đ');
  return normalized.replace(NON_LETTER, ' ').replace(SPACE, ' ').trim();
}

export type SyllableKey = [string, string];

/**
 * Map a syllable to [letters without tone, tone name or ''].
 * Throws Error on two tone marks.
 */
export function syllableKey(syllable: string): SyllableKey {
  const nfd = syllable.toLowerCase().normalize('NFD');
  const tones: string[] = [];
  let baseChars = '';
  for (const ch of nfd) {
    if (ch in TONE_MARKS) {
      tones.push(TONE_MARKS[ch]);
    } else {
      baseChars += ch;
    }
  }
  if (tones.length > 1) {
    throw new Error(`syllable "${syllable}" carries ${tones.length} tone marks`);
  }
  const base = baseChars.normalize('NFC');
  return [base, tones[0] ?? ''];
}

export function textKey(text: string): SyllableKey[] {
  const cleaned = clean(text);
  if (!cleaned) return [];
  return cleaned.split(' ').map(syllableKey);
}

export function syllableKeyString(key: SyllableKey): string {
  return `${key[0]}|${key[1]}`;
}

export function sameTextKey(a: string, b: string): boolean {
  try {
    const ka = textKey(a);
    const kb = textKey(b);
    if (ka.length !== kb.length) return false;
    return ka.every((pair, idx) => pair[0] === kb[idx][0] && pair[1] === kb[idx][1]);
  } catch {
    return false;
  }
}

/**
 * Strip every diacritic, including đ -> d.
 * Lossy: for lookup keys, never for verification.
 */
export function foldDiacritics(text: string): string {
  return clean(text).replace(/đ/g, 'd').normalize('NFD').replace(COMBINING_MARK, '');
}

// Words of the field labels printed on CCCD cards, invoices and forms ("Họ và tên / Full name:",
// "Giới tính:", "Nơi thường trú:", "Địa chỉ:"), folded. A copied label is dropped only when every
// word before the first colon is one of these, so a value is never cut.
const FIELD_LABEL_WORDS = new Set([
  'ho', 'va', 'ten', 'chu', 'dem', 'khai', 'sinh', 'full', 'name', 'gioi', 'tinh', 'sex',
  'noi', 'dang', 'ky', 'thuong', 'tru', 'tam', 'cu', 'o', 'hien', 'tai', 'que', 'quan',
  'dia', 'chi', 'lien', 'he', 'address', 'place', 'of', 'birth', 'origin', 'residence',
]);
const LABEL_COLON = /[:\uFF1A]/;

/** Drop a leading text-field label copied with the value: "Họ và tên: NGUYỄN VĂN A" -> "NGUYỄN VĂN A". */
export function dropTextLabel(text: string): string {
  const colon = LABEL_COLON.exec(text);
  if (!colon) return text;
  const words = foldDiacritics(text.slice(0, colon.index)).split(' ').filter(Boolean);
  if (words.length === 0 || !words.every((w) => FIELD_LABEL_WORDS.has(w))) return text;
  return text.slice(colon.index + 1);
}

/**
 * Trim what is copied around an ID or tax number but is not part of it: brackets and quotes, and a
 * closing full stop or comma ("(0012…)", "MST: 0100109106,"). Labels are dropIdLabel's job.
 */
export function trimNumberEdges(text: string): string {
  return text.trim().replace(/^[(\[“"'‘]+/u, '').replace(/[.,;)\]”"'’]+$/u, '').trim();
}

/** Drop a leading label copied with a number: "Mã số thuế: 0100109106", "Số / No.: 0740…". The label holds no digit. */
export function dropNumberLabel(text: string): string {
  const colon = LABEL_COLON.exec(text);
  if (!colon || /[0-9]/.test(text.slice(0, colon.index))) return text;
  return text.slice(colon.index + 1);
}

/**
 * Drop a label copied in front of an ID number, with or without a colon: "MST 0100109106",
 * "CCCD số 001095012345", "Mã số thuế: 0100109106". Only a prefix of letters (and "/", ".", "#", "№")
 * directly followed by a digit is dropped; an ID itself never starts with a letter.
 */
export function dropIdLabel(text: string): string {
  const s = dropNumberLabel(text);
  const m = /^[\p{L}\p{M}\s./#№]+(?=[0-9])/u.exec(s.trimStart());
  return m && /\p{L}/u.test(m[0]) ? s.trimStart().slice(m[0].length) : s;
}

/**
 * Compare two renderings of a person's name.
 * MATCH only when every syllable has the same letters and the same tone.
 */
export function compareNames(a: string, b: string, verifier = 'V_NAME'): Check {
  a = dropTextLabel(a);
  b = dropTextLabel(b);
  if (!clean(a) || !clean(b)) {
    return undetermined(verifier, 'empty name');
  }
  let ka: SyllableKey[];
  let kb: SyllableKey[];
  try {
    ka = textKey(a);
    kb = textKey(b);
  } catch (err) {
    return mismatch(verifier, err instanceof Error ? err.message : String(err));
  }
  if (ka.length === kb.length && ka.every((pair, i) => pair[0] === kb[i][0] && pair[1] === kb[i][1])) {
    return match(verifier, 'every syllable and tone mark agrees');
  }
  if (foldDiacritics(a) === foldDiacritics(b)) {
    return mismatch(verifier, 'differs only in diacritics');
  }
  if (ka.length !== kb.length) {
    return mismatch(verifier, `${ka.length} vs ${kb.length} syllables`);
  }
  return mismatch(verifier, 'syllables differ');
}

const OPEN_RHYMES = ['oa', 'oe', 'uy'] as const;

function placeSyllable(word: string, style: 'old' | 'new'): string {
  const nfd = word.normalize('NFD');
  const tones: string[] = [];
  let stripped = '';
  for (const ch of nfd) {
    if (ch in TONE_MARKS) {
      tones.push(ch);
    } else {
      stripped += ch;
    }
  }
  if (tones.length !== 1) {
    return word.normalize('NFC');
  }
  const letters = Array.from(stripped.normalize('NFC'));
  const low = letters.join('').toLowerCase();
  if (low.startsWith('qu') || low.startsWith('gi') || !OPEN_RHYMES.some((r) => low.endsWith(r))) {
    return word.normalize('NFC');
  }
  const idx = letters.length - (style === 'old' ? 2 : 1);
  letters[idx] += tones[0];
  return letters.join('').normalize('NFC');
}

export function placeTone(text: string, style: 'old' | 'new' = 'new'): string {
  return text
    .normalize('NFC')
    .split(/(\s+)/)
    .map((part) => {
      if (/^\s+$/.test(part) || !part) return part;
      const m = /^([^\p{L}]*)([\p{L}\p{M}]+)([^\p{L}]*)$/u.exec(part);
      return m ? m[1] + placeSyllable(m[2], style) + m[3] : placeSyllable(part, style);
    })
    .join('');
}
