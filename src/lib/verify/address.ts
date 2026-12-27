import { Check, match, mismatch, undetermined } from './result';
import { clean, dropTextLabel, foldDiacritics, sameTextKey, textKey } from './text';
import {
  OLD_TO_NEW,
  PROVINCE_ALIASES,
  PROVINCES_POST_2025,
  PROVINCES_PRE_2025,
} from './vnAdmin';

const PROVINCE_PREFIXES: readonly (readonly string[])[] = [
  ['thành', 'phố'],
  ['thủ', 'đô'],
  ['tỉnh'],
  ['tp'],
  ['t'],
];

const KIND_PREFIXES: readonly [string, readonly (readonly string[])[]][] = [
  ['commune', [['phường'], ['xã'], ['thị', 'trấn'], ['đặc', 'khu'], ['p'], ['x'], ['tt']]],
  ['district', [['quận'], ['huyện'], ['thị', 'xã'], ['q'], ['h'], ['tx']]],
  ['district', [['thành', 'phố'], ['tp']]],
];

const GLUED = /^(p|q)([0-9]+)$/;
const STREET_FILLER = new Set(['số', 'đường', 'đ', 'sn']);
const SPLIT_PARTS = /[,;\n\r]|\s[-–]\s/;
const COUNTRY_NAMES = new Set(['viet nam', 'vietnam', 'vn']);
const TRAILING_POSTCODE = /\s+[0-9]{5,6}\s*$/;
const BRVT = /bà\s*rịa\s*[-–]\s*vũng\s*tàu/g;

export const PRE_ONLY = new Set(
  [...PROVINCES_PRE_2025].filter((p) => !PROVINCES_POST_2025.has(p)),
);
export const POST_ONLY = new Set(
  [...PROVINCES_POST_2025].filter((p) => !PROVINCES_PRE_2025.has(p)),
);

const ALL_NAMES = new Set([...PROVINCES_PRE_2025, ...PROVINCES_POST_2025]);

function keySig(name: string): string {
  return textKey(name)
    .map(([b, t]) => `${b}|${t}`)
    .join(' ');
}

const BY_KEY = new Map<string, string>();
const foldedBuckets = new Map<string, Set<string>>();

for (const name of ALL_NAMES) {
  BY_KEY.set(keySig(name), name);
  const f = foldDiacritics(name);
  if (!foldedBuckets.has(f)) foldedBuckets.set(f, new Set());
  foldedBuckets.get(f)!.add(name);
}

const BY_FOLD = new Map<string, string>();
for (const [k, set] of foldedBuckets.entries()) {
  if (set.size === 1) {
    BY_FOLD.set(k, [...set][0]);
  }
}

function dropPrefix(
  tok: string[],
  prefixes: readonly (readonly string[])[],
  folded = false,
): [boolean, string[]] {
  for (const p of prefixes) {
    if (tok.length <= p.length) continue;
    const head = tok.slice(0, p.length);
    const matches = folded
      ? head.every((w, i) => foldDiacritics(w) === foldDiacritics(p[i]))
      : head.every((w, i) => w === p[i]);
    if (matches) {
      return [true, tok.slice(p.length)];
    }
  }
  return [false, tok];
}

export function resolveProvince(text: string): string | null {
  const tokens = clean(text) ? clean(text).split(' ') : [];
  const [, tok] = dropPrefix(tokens, PROVINCE_PREFIXES, true);
  const name = tok.join(' ');
  if (!name) return null;
  try {
    const found = BY_KEY.get(keySig(name));
    if (found) return found;
  } catch {
    // fall through to folded lookup
  }
  const folded = foldDiacritics(name);
  for (const key of [folded, folded.replace(/\s+/g, '')]) {
    if (Object.hasOwn(PROVINCE_ALIASES, key)) {
      return PROVINCE_ALIASES[key];
    }
  }
  return BY_FOLD.get(folded) ?? null;
}

function normName(tok: string[]): string {
  return tok.map((t) => (/^[0-9]+$/.test(t) ? String(Number(t)) : t)).join(' ');
}

function classifyComponent(component: string): [string | null, string] {
  const cleaned = clean(component);
  let tok = cleaned ? cleaned.split(' ') : [];
  if (tok.length === 1) {
    const m = GLUED.exec(tok[0]);
    if (m) tok = [m[1], m[2]];
  }
  for (const [kind, prefixes] of KIND_PREFIXES) {
    const [found, rest] = dropPrefix(tok, prefixes);
    if (found) {
      return [kind, normName(rest)];
    }
  }
  return [null, normName(tok)];
}

export interface ParsedAddress {
  street: string | null;
  commune: string | null;
  district: string | null;
  province: string | null;
  era: 'pre2025' | 'post2025' | null;
  newProvince: string | null;
}

export function parseAddress(text: string): ParsedAddress {
  const raw = dropTextLabel(text).normalize('NFC').toLowerCase().replace(BRVT, 'bà rịa vũng tàu');
  let parts = raw.split(SPLIT_PARTS).filter((p) => clean(p));
  if (parts.length === 0) {
    return {
      street: null,
      commune: null,
      district: null,
      province: null,
      era: null,
      newProvince: null,
    };
  }
  while (parts.length > 1 && COUNTRY_NAMES.has(foldDiacritics(parts[parts.length - 1]))) {
    parts = parts.slice(0, -1);
  }
  const last = parts[parts.length - 1];
  const province = resolveProvince(last) ?? resolveProvince(last.replace(TRAILING_POSTCODE, ''));
  if (province !== null) {
    parts = parts.slice(0, -1);
  }
  let commune: string | null = null;
  let district: string | null = null;
  let streetParts: string[] = [];

  for (let i = parts.length - 1; i >= 0; i--) {
    const [kind, name] = classifyComponent(parts[i]);
    if (commune === null && kind === 'commune') {
      commune = name;
    } else if (commune === null && district === null && kind === 'district') {
      district = name;
    } else {
      streetParts = parts.slice(0, i + 1);
      break;
    }
  }

  const streetRaw = clean(streetParts.join(' '));
  const streetTok = streetRaw ? streetRaw.split(' ').filter((t) => !STREET_FILLER.has(t)) : [];
  const street = normName(streetTok) || null;

  const era: 'pre2025' | 'post2025' | null =
    province === null ? null : district !== null || PRE_ONLY.has(province) ? 'pre2025' : 'post2025';
  const newProvince =
    province === null
      ? null
      : era === 'post2025' || POST_ONLY.has(province)
        ? province
        : (OLD_TO_NEW[province] ?? province);

  return { street, commune, district, province, era, newProvince };
}

const sides = (a: string | null, b: string | null) => (!a && !b ? 'both sides' : 'one side');

export function compareAddresses(
  a: string | ParsedAddress,
  b: string | ParsedAddress,
  verifier = 'V_ADDR',
): Check {
  const pa = typeof a === 'string' ? parseAddress(a) : a;
  const pb = typeof b === 'string' ? parseAddress(b) : b;

  if (pa.province === null || pb.province === null) {
    return undetermined(verifier, 'none: province not recognised');
  }
  if (pa.newProvince !== pb.newProvince) {
    return mismatch(verifier, `none: ${pa.newProvince} vs ${pb.newProvince}`);
  }
  if (pa.era !== pb.era) {
    return undetermined(
      verifier,
      'province: written in different eras, commune needs a gazetteer',
    );
  }
  if (pa.era === 'pre2025' && pa.province !== pb.province) {
    return mismatch(verifier, `none: pre-2025 ${pa.province} vs ${pb.province}`);
  }
  if (pa.district && pb.district && !sameTextKey(pa.district, pb.district)) {
    return mismatch(verifier, `province: district ${pa.district} vs ${pb.district}`);
  }
  if (!pa.commune || !pb.commune) {
    return undetermined(verifier, `province: commune missing on ${sides(pa.commune, pb.commune)}`);
  }
  if (!sameTextKey(pa.commune, pb.commune)) {
    return mismatch(verifier, `province: commune ${pa.commune} vs ${pb.commune}`);
  }
  if (pa.era === 'pre2025' && !(pa.district && pb.district)) {
    return undetermined(verifier, 'province: commune agrees but district missing');
  }
  if (!pa.street || !pb.street) {
    return undetermined(verifier, `commune: street detail missing on ${sides(pa.street, pb.street)}`);
  }
  if (!sameTextKey(pa.street, pb.street)) {
    return mismatch(verifier, `commune: street ${pa.street} vs ${pb.street}`);
  }
  return match(verifier, 'full');
}
