export interface OcrCandidateSummary {
  name: string;
  cer: number;
  charAccuracy: number;
  cerNoDiacritics: number;
  wer: number;
  wordAccuracy: number;
  nistF1Exact: number;
  nistF1Tol03: number;
  latencyMedianMs: number;
  latencyP95Ms: number;
  cerCi95: [number, number];
  perDocument: Record<string, number>;
}

export interface OcrMetricsSummary {
  benchmark: string;
  subset: string;
  goldPages: number;
  scoringPolicy: string;
  candidates: OcrCandidateSummary[];
  documents: string[];
}

export interface OcrMetricsParseResult {
  metrics: OcrMetricsSummary | null;
  warnings: string[];
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function finite(value: unknown, field: string): number {
  if (typeof value !== 'number' || !Number.isFinite(value)) {
    throw new Error(`${field} is missing or not a finite number`);
  }
  return value;
}

function candidateSummary(key: string, c: unknown): OcrCandidateSummary {
  if (!isRecord(c)) throw new Error('entry is not an object');
  const nist = isRecord(c.nist_trait_unordered_word) ? c.nist_trait_unordered_word : {};
  const nistF1 = (tol: string) => {
    const entry = nist[tol];
    return finite(isRecord(entry) ? entry.f1 : undefined, `nist_trait_unordered_word.${tol}.f1`);
  };
  const ci = isRecord(c.bootstrap_95_ci) ? c.bootstrap_95_ci.cer95 : undefined;
  if (!Array.isArray(ci) || ci.length !== 2) {
    throw new Error('bootstrap_95_ci.cer95 must be a [low, high] pair');
  }
  const perDocument: Record<string, number> = {};
  if (!isRecord(c.per_document) || Object.keys(c.per_document).length === 0) {
    throw new Error('per_document is missing or empty');
  }
  for (const [docKey, docVal] of Object.entries(c.per_document)) {
    perDocument[docKey] = finite(
      isRecord(docVal) ? docVal.cer_whitespace_normalized : undefined,
      `per_document.${docKey}.cer_whitespace_normalized`,
    );
  }
  return {
    name: typeof c.name === 'string' && c.name ? c.name : key,
    cer: finite(c.cer_whitespace_normalized, 'cer_whitespace_normalized'),
    charAccuracy: finite(c.character_accuracy_1_minus_cer, 'character_accuracy_1_minus_cer'),
    cerNoDiacritics: finite(c.cer_without_diacritics, 'cer_without_diacritics'),
    wer: finite(c.wer, 'wer'),
    wordAccuracy: finite(c.ordered_word_accuracy_1_minus_wer, 'ordered_word_accuracy_1_minus_wer'),
    nistF1Exact: nistF1('0.0'),
    nistF1Tol03: nistF1('0.3'),
    latencyMedianMs: finite(c.latency_ms_median, 'latency_ms_median'),
    latencyP95Ms: finite(c.latency_ms_p95, 'latency_ms_p95'),
    cerCi95: [finite(ci[0], 'bootstrap_95_ci.cer95[0]'), finite(ci[1], 'bootstrap_95_ci.cer95[1]')],
    perDocument,
  };
}

/**
 * Summarise public_ocr_metrics.json for the UI. A candidate with a missing or
 * non-numeric metric is left out with a warning instead of being shown with a
 * made-up 0, which would read as a perfect score and sort first.
 */
export function parseOcrMetrics(parsed: unknown): OcrMetricsParseResult {
  const warnings: string[] = [];
  if (!isRecord(parsed) || !isRecord(parsed.candidates)) {
    return { metrics: null, warnings: ['candidates object is missing'] };
  }
  const candidates: OcrCandidateSummary[] = [];
  for (const [key, value] of Object.entries(parsed.candidates)) {
    try {
      candidates.push(candidateSummary(key, value));
    } catch (err) {
      warnings.push(`candidate ${key} skipped: ${err instanceof Error ? err.message : String(err)}`);
    }
  }
  if (candidates.length === 0) {
    return { metrics: null, warnings: [...warnings, 'no candidate has complete metrics'] };
  }
  candidates.sort((a, b) => a.cer - b.cer);
  const goldPages = parsed.gold_pages;
  return {
    metrics: {
      benchmark: typeof parsed.benchmark === 'string' ? parsed.benchmark : 'unknown benchmark',
      subset: typeof parsed.subset === 'string' ? parsed.subset : 'unknown subset',
      goldPages: typeof goldPages === 'number' && Number.isInteger(goldPages) ? goldPages : Object.keys(candidates[0].perDocument).length,
      scoringPolicy: typeof parsed.scoring_policy === 'string' ? parsed.scoring_policy : '',
      candidates,
      documents: Object.keys(candidates[0].perDocument),
    },
    warnings,
  };
}
