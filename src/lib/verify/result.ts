export enum Verdict {
  MATCH = 'match',
  MISMATCH = 'mismatch',
  UNDETERMINED = 'undetermined',
}

export interface Check {
  verifier: string;
  verdict: Verdict;
  detail: string;
  ok: boolean;
}

export type GateAction = 'ACCEPT' | 'ABSTAIN';

export interface GateDecision {
  action: GateAction;
  reason: string;
  matchCount: number;
  mismatchCount: number;
  undeterminedCount: number;
}

export function match(verifier: string, detail = ''): Check {
  return { verifier, verdict: Verdict.MATCH, detail, ok: true };
}

export function mismatch(verifier: string, detail = ''): Check {
  return { verifier, verdict: Verdict.MISMATCH, detail, ok: false };
}

export function undetermined(verifier: string, detail = ''): Check {
  return { verifier, verdict: Verdict.UNDETERMINED, detail, ok: false };
}

/**
 * Selective gate policy from verified-document-intake:
 * Auto-accept only when every check yields MATCH; route MISMATCH to human review,
 * and treat UNDETERMINED as no evidence (abstain), never as a pass.
 */
export function evaluateSelectiveGate(checks: Check[]): GateDecision {
  const matchCount = checks.filter((c) => c.verdict === Verdict.MATCH).length;
  const mismatchCount = checks.filter((c) => c.verdict === Verdict.MISMATCH).length;
  const undeterminedCount = checks.filter((c) => c.verdict === Verdict.UNDETERMINED).length;

  if (checks.length === 0) {
    return {
      action: 'ABSTAIN',
      reason: 'No verifier checks executed',
      matchCount: 0,
      mismatchCount: 0,
      undeterminedCount: 0,
    };
  }
  if (mismatchCount > 0) {
    return {
      action: 'ABSTAIN',
      reason: `${mismatchCount} contradiction${mismatchCount > 1 ? 's' : ''} detected — escalate to human reviewer`,
      matchCount,
      mismatchCount,
      undeterminedCount,
    };
  }
  if (undeterminedCount > 0) {
    return {
      action: 'ABSTAIN',
      reason: `${undeterminedCount} check${undeterminedCount > 1 ? 's' : ''} undetermined — insufficient evidence to auto-commit`,
      matchCount,
      mismatchCount,
      undeterminedCount,
    };
  }
  return {
    action: 'ACCEPT',
    reason: `All ${matchCount} deterministic check${matchCount > 1 ? 's' : ''} agreed`,
    matchCount,
    mismatchCount,
    undeterminedCount,
  };
}
