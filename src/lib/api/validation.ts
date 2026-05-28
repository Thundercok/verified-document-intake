export const VERIFIER_PAYLOAD_FIELDS = {
  cccd: ['number', 'secondNumber', 'birthDate', 'sex', 'birthPlace', 'nameA', 'nameB'],
  mst_amount: ['mst', 'amountDigits', 'amountWords'],
  date_address: ['dateA', 'dateB', 'addrA', 'addrB', 'toneText'],
  pdf_text: ['text'],
} as const;

export type VerifierKind = keyof typeof VERIFIER_PAYLOAD_FIELDS;

export interface ValidVerifierRequest {
  kind: VerifierKind;
  payload: Record<string, string>;
}

export type VerifierRequestValidation =
  | { ok: true; value: ValidVerifierRequest }
  | { ok: false; error: string };

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

export function validateVerifierRequest(body: unknown): VerifierRequestValidation {
  if (!isRecord(body)) {
    return { ok: false, error: 'Expected a JSON object with kind and payload' };
  }

  if (typeof body.kind !== 'string' || !Object.hasOwn(VERIFIER_PAYLOAD_FIELDS, body.kind)) {
    const kinds = Object.keys(VERIFIER_PAYLOAD_FIELDS).join(', ');
    return { ok: false, error: `Unknown or missing verifier kind; use one of: ${kinds}` };
  }

  if (!isRecord(body.payload)) {
    return { ok: false, error: 'Expected payload to be a JSON object' };
  }

  const kind = body.kind as VerifierKind;
  const allowedFields: readonly string[] = VERIFIER_PAYLOAD_FIELDS[kind];
  for (const [field, value] of Object.entries(body.payload)) {
    if (!allowedFields.includes(field)) {
      return { ok: false, error: `Unexpected payload field: ${field}; ${kind} takes ${allowedFields.join(', ')}` };
    }
    if (typeof value !== 'string') {
      return { ok: false, error: `Payload field "${field}" must be a string` };
    }
  }

  if (kind === 'pdf_text' && typeof body.payload.text !== 'string') {
    return { ok: false, error: 'Payload field "text" is required and must be a string' };
  }

  return {
    ok: true,
    value: { kind, payload: body.payload as Record<string, string> },
  };
}

export const DATASET_SOURCES = ['all', 'scan', 'digital'] as const;
export const DATASET_GATES = ['all', 'accepted', 'abstained'] as const;

export interface DatasetQuery {
  q: string;
  batch: number | null;
  docType: string;
  source: (typeof DATASET_SOURCES)[number];
  gate: (typeof DATASET_GATES)[number];
  page: number;
  limit: number;
}

export type DatasetQueryValidation =
  | { ok: true; value: DatasetQuery }
  | { ok: false; error: string };

const DATASET_QUERY_FIELDS = ['q', 'batch', 'docType', 'source', 'gate', 'page', 'limit'];
const POSITIVE_INTEGER = /^[0-9]+$/;

/**
 * Parse `/api/dataset` query parameters. Bad values are errors, never silently
 * replaced: `page=abc` used to give `page: null` and no items, `batch=abc`
 * returned every batch, and a repeated `q` matched nothing.
 */
export function parseDatasetQuery(query: Record<string, unknown>): DatasetQueryValidation {
  const strings: Record<string, string | undefined> = {};
  for (const [field, value] of Object.entries(query)) {
    if (!DATASET_QUERY_FIELDS.includes(field)) {
      return { ok: false, error: `Unknown query parameter: ${field}` };
    }
    if (typeof value !== 'string') {
      return { ok: false, error: `Query parameter "${field}" must be given once` };
    }
    strings[field] = value;
  }

  const integer = (field: string, fallback: number): number | string => {
    const raw = strings[field]?.trim();
    if (raw === undefined || raw === '') return fallback;
    if (!POSITIVE_INTEGER.test(raw) || !Number.isSafeInteger(Number(raw))) {
      return `Query parameter "${field}" must be a non-negative integer, got "${strings[field]}"`;
    }
    return Number(raw);
  };

  const page = integer('page', 1);
  if (typeof page === 'string') return { ok: false, error: page };
  if (page < 1) return { ok: false, error: 'Query parameter "page" must be at least 1' };
  const limit = integer('limit', 25);
  if (typeof limit === 'string') return { ok: false, error: limit };
  const batch = integer('batch', -1);
  if (typeof batch === 'string') return { ok: false, error: batch };

  const source = (strings.source ?? 'all').trim();
  if (!(DATASET_SOURCES as readonly string[]).includes(source)) {
    return { ok: false, error: `Query parameter "source" must be one of ${DATASET_SOURCES.join(', ')}` };
  }
  const gate = (strings.gate ?? 'all').trim();
  if (!(DATASET_GATES as readonly string[]).includes(gate)) {
    return { ok: false, error: `Query parameter "gate" must be one of ${DATASET_GATES.join(', ')}` };
  }

  return {
    ok: true,
    value: {
      q: (strings.q ?? '').trim().toLowerCase(),
      batch: batch === -1 ? null : batch,
      docType: (strings.docType ?? '').trim(),
      source: source as DatasetQuery['source'],
      gate: gate as DatasetQuery['gate'],
      page,
      limit: Math.min(100, Math.max(10, limit)),
    },
  };
}
