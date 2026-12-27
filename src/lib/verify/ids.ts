import { parseAddress } from './address';
import { parseDate } from './dates';
import { Check, match, mismatch, undetermined } from './result';
import { dropIdLabel, dropTextLabel, foldDiacritics, trimNumberEdges } from './text';
import { CCCD_PROVINCE_CODES, OLD_TO_NEW, PROVINCES_POST_2025 } from './vnAdmin';

const STRIP_ID = /[\s.\-\u2010-\u2015\u2212\uFE58\uFE63\uFF0D]/g;

/** Digits of an ID number as typed or copied: separators and a leading "Số CCCD:" / "CCCD số" label dropped. */
const compactId = (text: string) => trimNumberEdges(dropIdLabel(trimNumberEdges(text))).replace(STRIP_ID, '');

export interface CccdInfo {
  number: string;
  provinceCode: string;
  province: string;
  post2025Province: string;
  sex: 'nam' | 'nữ';
  birthYear: number;
  centuryCode: string;
  randomSuffix: string;
}

export function parseCccd(text: string, referenceYear = new Date().getFullYear()): CccdInfo {
  const s = compactId(text);
  if (/^[0-9]{9}$/.test(s)) {
    throw new Error('9 digits is an old CMND number, which encodes no province, sex or year: a CCCD has 12 digits');
  }
  if (!/^[0-9]{12}$/.test(s)) {
    throw new Error(`CCCD must be 12 digits, got ${s.length} characters`);
  }
  const provinceCode = s.slice(0, 3);
  const province = CCCD_PROVINCE_CODES[provinceCode];
  if (!province) {
    throw new Error(`unassigned province code ${provinceCode}`);
  }
  const d = Number(s[3]);
  const birthYear = 1900 + Math.floor(d / 2) * 100 + Number(s.slice(4, 6));
  if (birthYear > referenceYear) {
    throw new Error(`birth year ${birthYear} is in the future`);
  }
  return {
    number: s,
    provinceCode,
    province,
    post2025Province: OLD_TO_NEW[province] ?? province,
    sex: d % 2 === 0 ? 'nam' : 'nữ',
    birthYear,
    centuryCode: s[3],
    randomSuffix: s.slice(6),
  };
}

export function checkCccdFormat(text: string, verifier = 'V_CCCD_FORMAT'): Check {
  if (!compactId(text)) {
    return undetermined(verifier, 'empty');
  }
  try {
    const info = parseCccd(text);
    return match(verifier, `${info.province} · ${info.sex} · ${info.birthYear}`);
  } catch (err) {
    return mismatch(verifier, err instanceof Error ? err.message : String(err));
  }
}

// Values as printed or typed: "Nam", "Nữ giới", bilingual "Nữ / Female" (the card's own label is "Giới tính / Sex").
const SEX_WORDS: Record<string, 'nam' | 'nữ'> = { nam: 'nam', male: 'nam', nu: 'nữ', female: 'nữ' };

function normaliseSex(text: string): 'nam' | 'nữ' | null {
  const words = foldDiacritics(dropTextLabel(text)).split(' ').filter(Boolean);
  if (words.length === 0 || words.length > 3) return null;
  if (words.length === 2 && words[1] === 'gioi' && (words[0] === 'nam' || words[0] === 'nu')) {
    return SEX_WORDS[words[0]];
  }
  if (words.includes('gioi')) return null;
  const read = new Set(words.map((w) => (Object.hasOwn(SEX_WORDS, w) ? SEX_WORDS[w] : null)));
  // "Nam / Male" is one reading; "Nam / Female" or any other word is not read
  if (read.size !== 1 || read.has(null)) return null;
  return [...read][0];
}

export function checkCccdConsistency(
  number: string,
  fields: {
    birthDate?: string | null;
    sex?: string | null;
    birthRegistrationPlace?: string | null;
  },
): { card: CccdInfo | null; checks: Check[] } {
  if (!compactId(number)) {
    return { card: null, checks: [undetermined('V_CCCD_FORMAT', 'empty')] };
  }
  let card: CccdInfo;
  try {
    card = parseCccd(number);
  } catch (err) {
    return {
      card: null,
      checks: [mismatch('V_CCCD_FORMAT', err instanceof Error ? err.message : String(err))],
    };
  }

  const checks: Check[] = [
    match('V_CCCD_FORMAT', `valid 12-digit prefix (${card.provinceCode} · ${card.birthYear})`),
  ];

  if (fields.birthDate !== undefined && fields.birthDate !== null && fields.birthDate.trim()) {
    try {
      const parsed = parseDate(fields.birthDate);
      if (parsed.year === null) {
        checks.push(undetermined('V_CCCD_YEAR', 'no year in birth date'));
      } else if (parsed.year === card.birthYear) {
        checks.push(match('V_CCCD_YEAR', `both state ${card.birthYear}`));
      } else {
        checks.push(
          mismatch('V_CCCD_YEAR', `CCCD says ${card.birthYear}, date says ${parsed.year}`),
        );
      }
    } catch (err) {
      checks.push(
        mismatch(
          'V_CCCD_YEAR',
          `birth date unparsable: ${err instanceof Error ? err.message : String(err)}`,
        ),
      );
    }
  }

  if (fields.sex !== undefined && fields.sex !== null && fields.sex.trim()) {
    const stated = normaliseSex(fields.sex);
    if (stated === null) {
      checks.push(undetermined('V_CCCD_SEX', `unrecognised sex "${fields.sex}"`));
    } else if (stated === card.sex) {
      checks.push(match('V_CCCD_SEX', `both state ${card.sex}`));
    } else {
      checks.push(mismatch('V_CCCD_SEX', `CCCD says ${card.sex}, field says ${stated}`));
    }
  }

  if (
    fields.birthRegistrationPlace !== undefined &&
    fields.birthRegistrationPlace !== null &&
    fields.birthRegistrationPlace.trim()
  ) {
    const place = parseAddress(fields.birthRegistrationPlace).province;
    if (place === null) {
      checks.push(undetermined('V_CCCD_PROVINCE', 'province not recognised'));
    } else if (place === card.province) {
      checks.push(match('V_CCCD_PROVINCE', `matches pre-2025 province "${card.province}"`));
    } else if (PROVINCES_POST_2025.has(place) && OLD_TO_NEW[card.province] === place) {
      checks.push(
        match('V_CCCD_PROVINCE', `${card.province} is part of ${place} since 2025 reform`),
      );
    } else {
      checks.push(
        mismatch('V_CCCD_PROVINCE', `CCCD says ${card.province}, field says ${place}`),
      );
    }
  }

  return { card, checks };
}

export function compareIdentifiers(a: string, b: string, verifier = 'V_ID'): Check {
  const da = a.replace(/[^0-9]/g, '');
  const db = b.replace(/[^0-9]/g, '');
  if (!da || !db) {
    return undetermined(verifier, 'empty identifier');
  }
  if (da !== db) {
    return mismatch(
      verifier,
      da.length !== db.length ? `${da.length} vs ${db.length} digits` : 'digits differ',
    );
  }
  return match(verifier, `identical ${da.length}-digit sequence`);
}
