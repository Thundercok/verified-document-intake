import { parseNumberWords } from './numberWords';
import { Check, match, mismatch, undetermined } from './result';
import { clean } from './text';

// A numeric date may not run on into a document number: "12/2023/QĐ-UBND" (số ký hiệu) is not
// "December 2023". A slash, or the date's own separator with no space, continues the number;
// "15/03/2024 - Hà Nội" or "15.03.2024. Nơi cấp" is a date followed by other text.
const notContinued = (sep: string) => String.raw`(?![0-9]|\s*/\s*[0-9\p{L}]|${sep}[0-9\p{L}])`;
const DMY = new RegExp(String.raw`(?<![0-9])([0-9]{1,2})\s*([/.-])\s*([0-9]{1,2})\s*\2\s*([0-9]{4})` + notContinued(String.raw`\2`), 'u');
const MY = new RegExp(String.raw`(?<![0-9/.-])([0-9]{1,2})\s*([/.-])\s*([0-9]{4})` + notContinued(String.raw`\2`), 'u');
const Y_ONLY = /^\s*([0-9]{4})\s*$/;
const NO_DATE = 'no date found';
const YEAR_FIRST = /(?<![0-9])[0-9]{4}\s*([/.-])\s*[0-9]{1,2}\s*\1\s*[0-9]{1,2}(?![0-9])/;
const TWO_DIGIT_YEAR = /(?<![0-9])[0-9]{1,2}\s*([/.-])\s*[0-9]{1,2}\s*\1\s*[0-9]{2}(?![0-9])/;
const DAY_PREFIX = new Set(['mồng', 'mùng']);

export interface PartialDate {
  year: number | null;
  month: number | null;
  day: number | null;
  formatted: string;
}

function daysInMonth(year: number, month: number): number {
  return new Date(year, month, 0).getDate();
}

export function createPartialDate(
  year: number | null = null,
  month: number | null = null,
  day: number | null = null,
): PartialDate {
  if (year !== null && (year < 1000 || year > 2999)) {
    throw new Error(`year ${year} out of range`);
  }
  if (month !== null && (month < 1 || month > 12)) {
    throw new Error(`month ${month} out of range`);
  }
  if (day !== null) {
    const last = month !== null ? daysInMonth(year ?? 2000, month) : 31;
    if (day < 1 || day > last) {
      throw new Error(`day ${day} out of range`);
    }
  }
  const part = (v: number | null, width: number) =>
    v === null ? '.'.repeat(width) : String(v).padStart(width, '0');
  return {
    year,
    month,
    day,
    formatted: `${part(day, 2)}/${part(month, 2)}/${part(year, 4)}`,
  };
}

function parseTokenValue(tok: string[]): number | null {
  if (tok.length === 0) return null;
  if (tok.every((t) => /^[0-9]+$/.test(t))) {
    return Number(tok.join(''));
  }
  if (tok.length === 1 && tok[0] === 'tư') {
    return 4;
  }
  return parseNumberWords(tok.join(' '));
}

/**
 * The year after 'năm': the leading digit tokens, or the longest leading run of number words that
 * reads as a year. Text after the year ("năm 2026 của Bộ trưởng", "năm 2024 (TT 12/2023)") is not
 * part of it, unless it starts another date.
 */
const DATE_LABELS = new Set(['ngày', 'tháng', 'năm']);

function parseYearValue(tok: string[]): number | null {
  if (tok.length === 0) return null;
  let end = 1;
  if (/^[0-9]+$/.test(tok[0])) {
    // Digits split by OCR ("20 24") join into one year, but never past 4 digits: in
    // "năm 2024 10:30" the time is not part of the year.
    let digits = tok[0].length;
    while (end < tok.length && /^[0-9]+$/.test(tok[end]) && digits + tok[end].length <= 4) {
      digits += tok[end].length;
      end++;
    }
  } else {
    end = 0;
    for (let n = tok.length; n >= 1 && end === 0; n--) {
      try {
        const v = parseTokenValue(tok.slice(0, n));
        if (v !== null && v >= 1000 && v <= 2999) end = n;
      } catch {
        // a shorter run may still read
      }
    }
    // nothing reads as a year: report the whole run's own error ("ill-formed tens"), not "year 2"
    if (end === 0) return parseTokenValue(tok);
  }
  if (tok.slice(end).some((t) => DATE_LABELS.has(t))) {
    throw new Error('more than one date in the field');
  }
  return parseTokenValue(tok.slice(0, end));
}

/** The day written right before 'tháng' when there is no 'ngày': digits or number words, or null. */
function dayBefore(before: string[]): number | null {
  for (let n = Math.min(4, before.length); n >= 1; n--) {
    const run = before.slice(before.length - n).filter((t) => !DAY_PREFIX.has(t));
    if (run.length === 0) continue;
    try {
      const v = parseTokenValue(run);
      if (v !== null && v >= 1 && v <= 31) return v;
    } catch {
      // a shorter run may still read
    }
  }
  const last = before[before.length - 1];
  // a number that is no day ("45 tháng 3") is reported by createPartialDate, not dropped
  return /^[0-9]+$/.test(last) ? Number(last) : null;
}

function parseLabelled(tokens: string[]): PartialDate {
  let tok = [...tokens];
  let day: number | null = null;
  const ngayIdx = tok.indexOf('ngày');
  if (ngayIdx !== -1) {
    const thangIdx = tok.indexOf('tháng', ngayIdx + 1);
    if (thangIdx === -1) {
      throw new Error("'ngày' without 'tháng'");
    }
    // The day follows the last 'ngày' before 'tháng': in "Sinh ngày: ngày 05 tháng 03 …" or
    // "Ngày cấp: ngày 05 …" the first 'ngày' belongs to the field label.
    const start = tok.lastIndexOf('ngày', thangIdx) + 1;
    const dayTok = tok.slice(start, thangIdx).filter((t) => !DAY_PREFIX.has(t));
    day = parseTokenValue(dayTok);
    tok = tok.slice(thangIdx);
  } else {
    // "15 tháng 3 năm 2024" or "Hà Nội, 15 tháng 3 năm 2024" with no 'ngày': the day is the number
    // right before 'tháng'. Skipping to 'năm' here used to keep only the year, so two different
    // dates in the same year compared as an exact match.
    const thangIdx = tok.indexOf('tháng');
    if (thangIdx > 0) {
      day = dayBefore(tok.slice(0, thangIdx));
      tok = tok.slice(thangIdx);
    }
  }
  if (tok.length > 0 && tok[0] === 'tháng') {
    const errors: string[] = [];
    for (let j = 1; j < tok.length; j++) {
      if (tok[j] !== 'năm') continue;
      try {
        const month = parseTokenValue(tok.slice(1, j));
        if (day !== null && month === null) {
          // "trong 3 tháng năm 2024" (3 months) is no day 3 of an unknown month
          throw new Error(`day ${day} without a month`);
        }
        return createPartialDate(parseYearValue(tok.slice(j + 1)), month, day);
      } catch (err) {
        errors.push(err instanceof Error ? err.message : String(err));
      }
    }
    if (errors.length === 0) {
      throw new Error("'tháng' without 'năm' (no year stated)");
    }
    throw new Error(`no reading of 'tháng ... năm ...' parses: ${errors.join('; ')}`);
  }
  const namIdx = tok.indexOf('năm');
  if (namIdx !== -1) {
    return createPartialDate(parseYearValue(tok.slice(namIdx + 1)), null, day);
  }
  throw new Error(`${NO_DATE}: write dd/mm/yyyy or 'ngày … tháng … năm …'`);
}

/** Split tokens into one run per labelled date: each starts at its 'ngày' (or at 'tháng' without one). */
function labelledSegments(tokens: string[]): string[][] {
  const starts: number[] = [];
  let from = 0;
  tokens.forEach((t, i) => {
    if (t !== 'tháng') return;
    const ngay = tokens.lastIndexOf('ngày', i);
    starts.push(ngay >= from ? ngay : i);
    from = i + 1;
  });
  if (starts.length < 2) return [tokens];
  return starts.map((start, k) => tokens.slice(k === 0 ? 0 : start, starts[k + 1] ?? tokens.length));
}

// Any d/m/yyyy, also one that the NOT_CONTINUED guard skips because another date follows it.
const ANY_DMY = /(?<![0-9])([0-9]{1,2})\s*([/.-])\s*([0-9]{1,2})\s*\2\s*([0-9]{4})(?![0-9])/g;

function distinctNumericDates(raw: string): string[] {
  const seen = new Set<string>();
  for (const m of raw.matchAll(ANY_DMY)) {
    try {
      seen.add(createPartialDate(Number(m[4]), Number(m[3]), Number(m[1])).formatted);
    } catch {
      // not a date (e.g. 45/13/2024); the strict reading reports it
    }
  }
  return [...seen];
}

function numericReading(raw: string): PartialDate | null {
  const dates = distinctNumericDates(raw);
  if (dates.length > 1) {
    // "1/1/2026 - 3/1/2026" used to read as 03/01/2026: a range or two dates is not one date
    throw new Error(`two different dates in one field (${dates.join(' and ')})`);
  }
  const dmy = DMY.exec(raw);
  if (dmy) {
    return createPartialDate(Number(dmy[4]), Number(dmy[3]), Number(dmy[1]));
  }
  const my = MY.exec(raw);
  if (my) {
    return createPartialDate(Number(my[3]), Number(my[1]), null);
  }
  return null;
}

export function parseDate(text: string): PartialDate {
  const raw = text.normalize('NFC').toLowerCase();
  const cleaned = clean(raw);
  const tokens = cleaned ? cleaned.split(' ') : [];
  // An impossible numeric reading ("Quyết định 15/2024" is no month 15) must not hide a
  // labelled date in the same field; it is reported only when nothing else reads.
  let numeric: PartialDate | null = null;
  let numericError: unknown = null;
  try {
    numeric = numericReading(raw);
  } catch (err) {
    // two numeric dates stay a refusal whatever else the field says
    if (err instanceof Error && err.message.startsWith('two different dates')) throw err;
    numericError = err;
  }
  if (tokens.includes('tháng') || tokens.includes('năm')) {
    let labelled: PartialDate | null = null;
    const readings = labelledSegments(tokens).map((segment) => {
      try {
        return parseLabelled(segment);
      } catch {
        return null;
      }
    });
    const distinct = [...new Set(readings.filter((r): r is PartialDate => r !== null).map((r) => r.formatted))];
    if (distinct.length > 1) {
      throw new Error(`two different dates in one field (${distinct.join(' and ')})`);
    }
    if (readings.length > 1 && readings.includes(null)) {
      throw new Error(`${readings.length} 'tháng … năm …' dates in one field and not all of them parse`);
    }
    labelled = readings.find((r) => r !== null) ?? null;
    if (numeric && labelled && numeric.formatted !== labelled.formatted) {
      throw new Error(`two different dates in one field (${numeric.formatted} and ${labelled.formatted})`);
    }
    if (labelled) return labelled;
  }
  if (numericError) throw numericError;
  if (numeric) return numeric;
  const y = Y_ONLY.exec(raw);
  if (y) {
    return createPartialDate(Number(y[1]), null, null);
  }
  try {
    return parseLabelled(tokens);
  } catch (err) {
    if (err instanceof Error && err.message.startsWith(NO_DATE)) {
      if (YEAR_FIRST.test(raw)) {
        throw new Error('year-first dates (yyyy-mm-dd) are not read, to avoid a day/month guess: write dd/mm/yyyy');
      }
      if (TWO_DIGIT_YEAR.test(raw)) {
        throw new Error('two-digit year is ambiguous: write the full year (dd/mm/yyyy)');
      }
    }
    throw err;
  }
}

export function compareDates(
  a: string | PartialDate,
  b: string | PartialDate,
  verifier = 'V_DATE',
): Check {
  const blank = (v: string | PartialDate) => typeof v === 'string' && !v.trim();
  if (blank(a) || blank(b)) {
    return undetermined(verifier, 'missing date on one or both sides');
  }
  let da: PartialDate;
  let db: PartialDate;
  try {
    da = typeof a === 'string' ? parseDate(a) : a;
    db = typeof b === 'string' ? parseDate(b) : b;
  } catch (err) {
    return mismatch(verifier, `unparsable: ${err instanceof Error ? err.message : String(err)}`);
  }

  const keys = ['year', 'month', 'day'] as const;
  const ca = keys.filter((k) => da[k] !== null);
  const cb = keys.filter((k) => db[k] !== null);
  const shared = ca.filter((k) => cb.includes(k));

  if (shared.length === 0) {
    return undetermined(verifier, 'no component stated on both sides');
  }
  const differing = shared.filter((k) => da[k] !== db[k]).sort();
  if (differing.length > 0) {
    const swapped =
      shared.includes('day') &&
      shared.includes('month') &&
      da.day === db.month &&
      da.month === db.day;
    return mismatch(verifier, swapped ? 'day/month swapped' : `differs in ${differing.join(', ')}`);
  }
  if (ca.length !== cb.length || ca.some((k) => !cb.includes(k))) {
    return undetermined(verifier, `agree on ${[...shared].sort().join(', ')} only`);
  }
  return match(verifier, `exact date match (${da.formatted})`);
}
