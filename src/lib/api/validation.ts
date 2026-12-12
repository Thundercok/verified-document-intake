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
    return { ok: false, error: 'Unknown or missing verifier kind' };
  }

  if (!isRecord(body.payload)) {
    return { ok: false, error: 'Expected payload to be a JSON object' };
  }

  const kind = body.kind as VerifierKind;
  const allowedFields: readonly string[] = VERIFIER_PAYLOAD_FIELDS[kind];
  for (const [field, value] of Object.entries(body.payload)) {
    if (!allowedFields.includes(field)) {
      return { ok: false, error: `Unexpected payload field: ${field}` };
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
