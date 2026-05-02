export interface VbcpGateRecord {
  date?: string | null;
  number?: string | null;
  stage?: number;
  agree?: boolean;
  ok_page?: boolean;
  ok_listing?: boolean;
  [key: string]: unknown;
}

export interface VbcpDocument {
  doc_id: string;
  batch: number;
  doc_type: string;
  pages: number;
  pdf_bytes: number;
  pdf_sha256: string;
  scan: boolean;
  seal_on_last_page: boolean;
  header_red_share: number;
  last_page_red_share: number;
  label: { date: string | null; number: string | null; source: string };
  listing: { date: string | null; number: string | null };
  listing_number_normalized: string | null;
  text_layer: { date: string | null; number: string | null } | null;
  gates: Record<string, VbcpGateRecord>;
  url: string;
}

const hasOwn = (record: object, key: PropertyKey): boolean =>
  Object.prototype.hasOwnProperty.call(record, key);

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function requiredString(record: Record<string, unknown>, key: string): boolean {
  return typeof record[key] === 'string' && (record[key] as string).trim().length > 0;
}

function nullableString(record: Record<string, unknown>, key: string): boolean {
  return record[key] === null || typeof record[key] === 'string';
}

function finiteNumber(record: Record<string, unknown>, key: string): boolean {
  return typeof record[key] === 'number' && Number.isFinite(record[key]);
}

function validateDatePair(value: unknown, field: string, errors: string[]): void {
  if (!isRecord(value)) {
    errors.push(`${field} must be an object`);
    return;
  }
  for (const key of ['date', 'number']) {
    if (!nullableString(value, key)) errors.push(`${field}.${key} must be a string or null`);
  }
}

function validateDocument(value: unknown): string[] {
  if (!isRecord(value)) return ['record must be an object'];
  const errors: string[] = [];

  for (const key of ['doc_id', 'doc_type', 'pdf_sha256', 'url']) {
    if (!requiredString(value, key)) errors.push(`${key} must be a non-empty string`);
  }
  for (const key of ['batch', 'pages', 'pdf_bytes']) {
    if (!Number.isSafeInteger(value[key]) || (value[key] as number) < 1) {
      errors.push(`${key} must be a positive integer`);
    }
  }
  for (const key of ['header_red_share', 'last_page_red_share']) {
    if (!finiteNumber(value, key) || (value[key] as number) < 0 || (value[key] as number) > 1) {
      errors.push(`${key} must be a number from 0 to 1`);
    }
  }
  for (const key of ['scan', 'seal_on_last_page']) {
    if (typeof value[key] !== 'boolean') errors.push(`${key} must be a boolean`);
  }

  if (typeof value.pdf_sha256 === 'string' && !/^[a-f0-9]{64}$/i.test(value.pdf_sha256)) {
    errors.push('pdf_sha256 must be a 64-character hexadecimal SHA-256');
  }
  if (isRecord(value.label)) {
    validateDatePair(value.label, 'label', errors);
    if (!requiredString(value.label, 'source')) errors.push('label.source must be a non-empty string');
  } else {
    errors.push('label must be an object');
  }
  validateDatePair(value.listing, 'listing', errors);

  if (!nullableString(value, 'listing_number_normalized')) {
    errors.push('listing_number_normalized must be a string or null');
  }

  if (value.text_layer !== null) validateDatePair(value.text_layer, 'text_layer', errors);

  if (!isRecord(value.gates)) {
    errors.push('gates must be an object');
  } else {
    for (const [gateName, gate] of Object.entries(value.gates)) {
      if (!gateName.trim() || !isRecord(gate)) {
        errors.push(`gates.${gateName || '<empty>'} must be an object`);
        continue;
      }
      for (const key of ['date', 'number']) {
        if (hasOwn(gate, key) && !nullableString(gate, key)) {
          errors.push(`gates.${gateName}.${key} must be a string or null`);
        }
      }
      if (hasOwn(gate, 'stage') && !finiteNumber(gate, 'stage')) {
        errors.push(`gates.${gateName}.stage must be a finite number`);
      }
      for (const key of ['agree', 'ok_page', 'ok_listing']) {
        if (hasOwn(gate, key) && typeof gate[key] !== 'boolean') {
          errors.push(`gates.${gateName}.${key} must be a boolean`);
        }
      }
    }
  }

  if (!requiredString(value, 'url')) errors.push('url must be a non-empty string');
  else {
    try {
      const parsed = new URL(value.url as string);
      if (parsed.protocol !== 'https:') errors.push('url must use HTTPS');
    } catch {
      errors.push('url must be a valid URL');
    }
  }

  return errors;
}

export function parseVbcpJsonl(raw: string, source = 'documents.jsonl'): VbcpDocument[] {
  const documents: VbcpDocument[] = [];
  const seenIds = new Map<string, number>();

  for (const [index, line] of raw.split(/\r?\n/).entries()) {
    const lineNumber = index + 1;
    if (!line.trim()) continue;

    let parsed: unknown;
    try {
      parsed = JSON.parse(line);
    } catch (error) {
      const detail = error instanceof Error ? error.message : String(error);
      throw new Error(`${source}:${lineNumber}: invalid JSON: ${detail}`);
    }

    const validationErrors = validateDocument(parsed);
    if (validationErrors.length > 0) {
      throw new Error(
        `${source}:${lineNumber}: invalid VBCP-NumDate record: ${validationErrors.join('; ')}`,
      );
    }

    const document = parsed as VbcpDocument;
    const previousLine = seenIds.get(document.doc_id);
    if (previousLine !== undefined) {
      throw new Error(
        `${source}:${lineNumber}: duplicate doc_id "${document.doc_id}" (first seen on line ${previousLine})`,
      );
    }
    seenIds.set(document.doc_id, lineNumber);
    documents.push(document);
  }

  return documents;
}
